# scent module map

The process edge in `src/scent.lu` turns argv into `opts.Options`, reads
pattern sources without decoding file bytes, compiles one matcher, then
feeds each operand through `reader.scan` to the byte writer in `out`.

`argv → options → pattern list → matcher → reader → output`

- `src/opts/`: getopt_long-shaped parsing, permutation, diagnostics and
  the sole `program()` prefix seam, fixed to `grep` until
  wolf-lang#899/#904 provides argv[0]. No `os_exe` substitution.
- `src/walk/`: depth-first raw `std.fs.entries` order (never sorted),
  command-line versus walked symlink policy, ancestor dev+ino loop checks,
  directory/device filtering and per-file descriptor identity checks.
- `src/glob/`: C-locale byte glob matcher, including POSIX classes,
  one-byte collating/equivalence atoms and command-line suffix matching.
  Include/exclude rules retain order; the first rule determines fallback.
- `src/colors/`: terminal policy and validated GREP_COLORS/GREP_COLOR
  capabilities. `out` emits exact SGR/reset/erase bytes around fields,
  selected/context lines, matcher spans and group separators. `ne` omits
  erase commands and `rv` swaps selected/context backgrounds under -v.
- `src/fixed/`: immutable literal bytes with KMP failure links. Search
  is linear in the line length per pattern, not a naive quadratic retry.
  ASCII folding and word/whole-line constraints are C-locale byte tests.
  Workspace caches each pattern's next candidate with monotonic KMP
  cursors, so a missing alternative is not rescanned for every -o span.
  Begin each span sequence at from == lo, or call line_matches first.
- `src/matcher/`: joined F/G/E dispatch. `Matcher` is immutable;
  `Workspace` owns scratch allocated by `workspace_new` once per run; each read
  begins with `workspace_next_read`, which keeps only the automaton's states. Both entry
  points accept a half-open `(buf: List[byte], lo, hi)` line window:
  `line_matches(re, mut ws, buf, lo, hi) -> bool` and
  `next_span(re, mut ws, buf, lo, hi, from) -> Span ! {none}`. Spans
  are leftmost-longest, in buffer coordinates. Empty patterns are tested by `line_matches`; `next_span` returns
  nonempty spans only, avoiding quadratic rescans with empty alternatives. `compile(patterns: List[List[byte]], syntax,
  flags, utf8, mut diagnostics) -> Matcher ! {invalid}` compiles F through KMP
  and G/E through `re`. Diagnostics retain pattern-file line provenance;
  duplicate pattern bytes compile once. ASCII text in a UTF-8 search is read without
  decoding or fold lookups, and a search anchored at the line start stops at a dead state.
- `src/re/`: the independent C/UTF-8 BRE/ERE engine for the default syntax (#6)
  dispatch. [RE.md](RE.md) specifies immutable compilation, a separate
  workspace, selection before nonempty span stepping, and the reviewed
  compatibility differences. Context span output establishes selection
  again for each historical buffer before asking for spans.
- `src/reader/`: files and descriptor 0; 96 KiB reads (GNU's measured
  regular-file read boundary), an unfinished-line byte buffer, and a
  lazy ring of the requested number of preceding lines. No whole-file
  input string and no bound `.bytes()` call on input. The delimiter is
  LF, or NUL under `-z`; default binary mode also treats observed NULs
  as delimiters. CR bytes are preserved on POSIX, including with `-U`.
  A literal every selected line must hold (`matcher.search_literal`) is looked for
  across the whole read, and only the lines it lands in reach the matcher. The lines
  passed over are counted, printed as trailing context (`trail`) or kept as leading
  context (`keep`). Where the literal alone decides a line (`matcher.exact_mode`: a
  plain literal, `-x`, or `-w` in the C locale), matching lines are found or counted in
  the chunk search however common they are, and `-v -c` counts the rest. Several `-F`
  patterns that fold within ASCII are looked for together (`bytefind.MultiPlan`), and an
  unlimited `-o` for a plain literal prints spans from the chunk search. A line longer
  than a read is passed through, not gathered, where only a count or a name is wanted.
  A regular file of up to 4 KiB may be answered before the streaming state is set up, but
  only after a second read has returned end of file. `-v` otherwise and a read with a NUL
  go line by line, and so does the rest of a read where a literal that does not decide
  the line turns out to be common. Every read is tried again after `EINTR`. The plan for a
  search (`reader.plan_new`) is made once a run.
  Each read/format/output turn has a temporary region. Carried bytes,
  context buffers live in a separate explicit region. The matcher
  workspace and the stdout buffer live outside it, for the whole run: every write
  to them from inside a read is a scalar store or push, which the region rules
  allow. Only scalar
  reader state is copied out of the temporary region.
- `src/out/`: one 4,096-byte stdout staging buffer per run, written in
  blocks across files, before each message and at the end (a terminal or
  `--line-buffered` line by line), byte windows copied in runs and GNU prefix ordering. Context has `-` fields; selected lines have `:` fields.
  Writes use descriptor 1 directly and report `os_error_text` failures.

GNU 3.12, configured `--disable-perl-regexp`, is the oracle. The source
is built unseen in the pinned Ubuntu container; no implementation from
that tree is a design input. `tools/oracle` invokes both binaries through
PATH as the bare word `grep`; stdout, stderr, status and (where requested)
remaining stdin bytes must agree. Help/version prose belongs to scent;
those two cases compare stream shape and status instead of FSF prose.

A correction to the initial contract: different explicit matcher
syntaxes conflict; the same syntax may be repeated. Other-name/path
invocations and non-UTF-8 arguments are exact upstream-blocked reviews
under #899/#406/#904, not not-yet. Since wolf 0.2.36 the two byte-argument
rows record the runtime's `argument-utf8` trap (status 134) byte for byte; the
0.2.35 abort typed only its PID. M2's walk, filters and colour are joined. M3 selects a scalar or measured extended-multibyte view without changing byte offsets. Help/diagnostics still use fixed `grep`:
the pinned toolchain exposes argv[0] since 0.2.36 (`env_arg0`), and scent does
not read it yet.

## Terminator-bearing patterns

Never cross records (this replaces an earlier, narrower rule): no pattern
containing the active terminator matches any record, for F/G/E alike. The ordinary bounded reader is
unchanged. GNU G/E consistently reject such matches; GNU F sometimes
crosses records within a read, but loses the same match across reads or
under -w. The 216 cross-* cases now count as 164 agreement and 52 exact
published divergences; the two original NUL cases add one agreement
and one exact reviewed difference. The README gives
the consistency decisions and separately tracked runtime gaps.

`tests/divergences.json` pins complete case identities and both answers;
reviewed rows that become agreement also fail until reviewed explicitly.
`tools/m1-ci-test` protects the generated5072-case floor, review counts and
CI wiring. `tools/gate` is the whole local acceptance, and
`tools/pax-posture` repeats the static suite without LANG or locale data.
`ci/oracle-image` restores the oracle image from CI's cache, keyed by its recipe,
its inputs lock and itself, or builds and saves it; a restored image is still
verified by the staging step. A build first has `ci/oracle-inputs` fetch every
`.deb` `ci/oracle-inputs.lock` names, each by its size and SHA512, from the
cache, the archive's pool, Launchpad's librarian or the snapshot archive, then
runs with no network; a file no source gives is `FETCH-FAILURE` (exit 75),
never a gate verdict. `ci/oracle-inputs-test.py` and `ci/oracle-image-test.py`
hold them, and the image step's budget to the fetch's. The measurement image's
strace and the posture's python3 still come from the archive, each fetch through
`ci/apt-retry`: bounded attempts with growing pauses, and a last failure named
`FETCH-FAILURE` (exit 75). `ci/apt-retry-test.py` holds it.

## Recursive byte paths

`fs.entries` lists names as bytes in raw order, verified against GNU on
three 400-file trees with varied creation orders. The pin's open/stat
interfaces still require UTF-8 paths. The exact FF-name witness is an
upstream-blocked row (#687/#912), not M3 and not a blanket tree waiver.
The explicitly named socket's skip under `-Dskip` is likewise one exact published
comparison family; walked sockets and FIFOs still agree with GNU.

`tools/m2-ci-test` guards the generated 3,392-case floor, shared-fixture
order posture, terminal rows and exact reviews. The M1 floor remains
5,072; neither generation step silently shrinks the other's cases.

## Locale

Selection uses the first nonempty `LC_ALL`, `LC_CTYPE`, then `LANG`.
A nonempty invalid `LC_ALL` does not fall through. With no value, use C.
`src/locale/` recognizes a dot-delimited `UTF-8` or `utf8` codeset,
case-insensitively, before an optional `@modifier`. The remaining name
is not looked up: scent carries its own tables and needs no locale files.
A bare `UTF-8` is not a dot-delimited codeset and uses C.

The pinned image lists `C`, `C.utf8`, `POSIX` (`locale -a`). The oracle's
`-a -o '^.$'` on bytes `c3 a9 0a` prints those bytes/status 0 in UTF-8
mode, or nothing/status 1 in C mode; stderr is empty in both. Measured
with `tools/locale-probe`; the initial full tuples (including scent's
initial M3 refusal) are kept in the history at commit 277c212 (`locale-before.json`);
`locale-after.json` contains the completed scent results, including the
measured environment differences.

| Selected value | GNU mode in pinned image | scent mode decision |
| --- | --- | --- |
| `C.UTF-8`, `C.utf8` | UTF-8 | UTF-8 |
| `c.utf8`, `en_US.UTF-8`, `en_US.utf8` | C (name absent) | UTF-8 |
| `.UTF-8@euro` | C (name absent) | UTF-8 |
| `UTF-8`, `C`, `POSIX` | C | C |
| empty or unset (all three variables) | C | C |

`LC_CTYPE=C.UTF-8` and `LANG=C.UTF-8` each work when the higher-precedence
variables are unset or empty. `LC_ALL=C` overrides a UTF-8 `LANG`.
`LANG=en_US.UTF-8` falls back to C in this image. That is classified
as an environment difference (installed-locales): the oracle image installs only C,
C.UTF-8 and POSIX. The normal matrices use explicit `LC_ALL=C` and
`LC_ALL=C.UTF-8`, never an installation-dependent locale name.

## UTF-8 matcher view

`src/re/utf8.lu` provides a strict scalar decoder and a separate measured
C.UTF-8 compatibility view for non-overlong legacy multibyte values above
U+10FFFF. Only the UTF-8 path decodes; `byte_vm.lu` retains the original C search/closure
and backreference loops behind one outer dispatch. The C path retains byte instructions
and its 256-entry class bitmaps. Regex positions and capture boundaries
remain byte offsets. State-set simulation advances one decoded character
at a time without per-record scalar allocation. Backreferences compare
characters when case folding, allowing equal characters of different byte
lengths. Byte literals retain rejected-byte identity. UTF-8 fixed patterns
compile to escaped literal Thompson programs; C fixed patterns keep KMP.

Unicode bracket classes store explicit members and named-property bits;
non-ASCII range/collation endpoints are rejected exactly as measured.
`ctype_tables.lu` stores compact sorted scalar ranges and fold pairs in
7-bit byte strings. `tools/gen-ctype-tables` derives UCD records and applies
the committed override lists, then computes the UTF-8 consistency rule's
consistent fold closure. Every class member and directed measurement remains separately
checked; no library's locale table is imported. Dot excludes every nonscalar.

The reader validates only emitted line/span windows for encoding-error
binary suppression; matching, `-c`, `-q` and file lists do not incorrectly
inherit whole-file invalidity. Such a line or span is withheld and the file goes
on, as in GNU: it counts for `-m` and as an earlier group, but not as a printed line when
separators are placed. A withheld line ends the trailing context still owed, and one message a file follows the file's output.
After a withheld `-o` span the owed context is counted from the last line passed, which
only moves separators. The README lists what beside it still differs from GNU's. NUL's existing chunk-based binary behavior
is unchanged. `src/locale/` isolates environment precedence/codeset parsing;
`opts.parse_locale` receives that choice before locale-dependent quoting.

`tools/m3-ci-test` protects 38,706 UTF-8 rows and exact review identities.
`tools/check-ctype-regen` checks all scalar classes and every measured fold
edge against committed fixtures after regeneration. `tests/m3-divergences.json`
keeps 550 `gnu-inconsistent` rows separate from 120 inherited reviews and
one `environment` row. The C review manifest and 5,072-case M1 floor do not
change. PAX posture replays a hash-bound reference capture from a green
live static matrix because GNU loses C.UTF-8 when locale files are removed.

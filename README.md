# scent

A byte-oriented `grep` in [wolf](https://github.com/wolffe-lang/wolf-lang),
compared with GNU grep 3.12 configured `--disable-perl-regexp`.

| Platform | Coverage |
| --- | --- |
| Linux x86-64 | Ubuntu 24.04 oracle; native, release and deterministic static builds |
| macOS arm64 | Builds and units; non-gating Homebrew grep field comparison |
| PAX | Static builder and locale-free acceptance; OS pinning is separate from the locale-free binary acceptance |

## Status

C-locale basic regular expressions (the default, `-G`), extended regular
expressions (`-E`) and fixed strings (`-F`) are connected to the full M1
selection/output interface. This includes backreferences, classes, GNU
assertions, intervals, case folding, word/whole-line matching, context,
prefixes, spans, counts, file lists, binary policies and bounded streaming.
`-r`/`-R` walk directory entries in host order without sorting, with
command-line versus walked symlink rules, directory/device policies and
ordered include/exclude globs. `--color=always|never|auto`, `GREP_COLORS`
and the deprecated `GREP_COLOR` warning are supported. `-P` gives the
configured GNU build's refusal. C and UTF-8 matching are supported, including
multibyte patterns, classes, word boundaries, backreferences and byte-exact
spans. C-locale `-i` folds ASCII only; UTF-8 uses generated, measured tables.
An empty pattern set (an empty `-f` file) without `-v` or `-L` selects
nothing and reads no file: `-c` prints no counts and a missing operand draws
no message, as the pinned GNU build does.
Output reaches its descriptor when the pinned GNU build's does: a regular file
or a pipe receives it in blocks of 4,096 bytes across files, pending output is
written before each message, and a terminal or `--line-buffered` receives each
line at once. A write that fails mid-run ends the run with one message, and a
write that fails before a message is reported when the run ends.

The generated CLI matrix has **5,072 cases**: 40 option rows × three
syntaxes × seven pattern families × six input forms, plus 32 source and
diagnostic cases. Separate CLI rows cover the original 958-case corpus,
150 reviewed-family cases, 18 wrapper cases, nine context/span joins,
sixteen rows that carry output state across files and 47 rows on when output
reaches its descriptor (a regular file, a pipe, a full device, merged stdout
and stderr, an operand that is also the output).
The engine also gates 20,000 generated pattern–line pairs per syntax,
exhaustive short malformed patterns, and bounded regular/backreference costs.

The M2 generator adds **3,392 cases**: 2,000 shared-tree walk/filter rows,
18 edge and five self-output rows, 1,152 original colour/environment rows,
120 glob-syntax rows, and 97 additional byte-pattern, tty, colour-edge,
reviewed-gap and UTF-8 locale rows. Before the focused ignore-case search cases,
the C-locale matrix reported
**9,707 C-locale agreements + 111 published differences + 9 upstream-blocked**.
The former explicit UTF-8 refusal is now an agreement. A further **39,176
UTF-8 cases** include every inherited case and generated scalar, encoding-error
and consistency witnesses. The earlier run covered **48,763 cases**:
**47,972 agree, 772 published differences, 18 upstream-blocked, one environment
difference, zero unapproved differences and zero not-yet rows**. Of the published
differences, 550 cover the two UTF-8 consistency rules below: 480 case-fold
rows and 70 dot-span rows. Eleven focused ignore-case search cases cover mixed
case, chunk boundaries, word and whole-line checks, binary data and UTF-8.
The UTF-8 generator runs a copy of each focused case in that locale. Sixteen
additional fixed-string cases cover multilingual prefixes, folds that change
width, sparse and dense input, split records and binary suppression.
Sixty-four UTF-8 cases put a line or span that is not valid UTF-8 among valid matches,
under line numbers, context, `-o`, `-v`, `-m`, `-I` and several files. Eleven more cover
what stands beside one; five of them are [reviewed differences](#beside-a-line-that-is-not-valid-utf-8).
Thirty-five replay recorded GNU answers, each naming the rules it supports.
Ten cases carry a class, an anchor, `-w`, `-x`, `-v` and a full state cache from one
read or file to the next, with matches cut by the edge of a read; two of them have
lines that are not valid UTF-8 in several reads.
Six cases put long lines across the edges of the output block: on a file, a full
device, an appended operand and in line mode.
Twenty-six cases print line numbers, offsets, spans and context around matches at
every place in a read, and seven more in UTF-8 look for spellings of another width
or a character cut by the edge.
Eight cases put lines that are not valid UTF-8, rejected hits, a dense stretch, a
message and a limit on standard input next to that context.
The reviewed cases are not counted as agreement. Input and pattern-file
bytes remain arbitrary bytes; non-UTF-8 filesystem names have the exact
upstream-blocked witness below, not a locale exception.


## Locale and Unicode

The first nonempty `LC_ALL`, `LC_CTYPE`, then `LANG` selects the locale.
A dot-delimited `UTF-8` or `utf8` codeset (case-insensitive, optionally followed
by `@modifier`) selects UTF-8 mode; everything else selects C. No locale files
are consulted. Thus `en_US.UTF-8` works even when that name is not installed.
The oracle image installs only C, C.UTF-8 and POSIX: its fallback to C for
`en_US.UTF-8` is one separately counted **environment** difference, not a
matching exception. The normal matrices explicitly select C or C.UTF-8.
[The measured alias and precedence table](docs/MAP.md#locale) gives details.

Unicode 15.1.0 is the closest of 15.0.0, 15.1.0 and 16.0.0 to the pinned
oracle. The wolf generator derives classes from checked-in UCD files and
applies 2,732 explicitly listed class-membership overrides across 707 code
points. Every scalar was measured for all twelve POSIX classes and `\w`.
The original per-class counts, version comparisons, overrides and 3,668
case-fold queries are retained in [`tests/fixtures/ctype/`](tests/fixtures/ctype/).
`tools/check-ctype-regen` regenerates the tables and checks the fixtures;
CI never silently substitutes its host's Unicode version.

Under `-i`, `[[:upper:]]` and `[[:lower:]]` each become `[[:alpha:]]`,
including uncased letters and the oracle's non-ASCII digit members. Numeric
`[[:digit:]]` remains ASCII. Ordinary multibyte bracket members work; the
pinned build rejects valid non-ASCII character range endpoints and
collating/equivalence atoms with `Invalid collation character`, and scent does too. Rejected single bytes remain byte-valued range
endpoints; 4,680 additional malformed-bracket comparisons check every
byte from0x80 through0xff under both syntaxes and case modes.

### Case matching stays consistent

The pinned GNU build's case relation is not symmetric for nine historic
Cyrillic letters: `ᲀ` matches `В` and `в`, but `В` does not select an isolated
`ᲀ`. Adding `В` elsewhere on the same line makes GNU `-o` print both letters.
Scent uses the symmetric, transitive closure of the measured relation for
selection and spans alike, so all three match in either direction. Twenty
additional directed edges are covered by exact, published consistency rows.
The generator starts from UCD simple upper/lower compositions, applies 42
source-pattern overrides (49 membership edits), then computes that closure.
Nine connected components (24 code points) differ from UCD15.1 simple case
folding: dotless I, Kelvin, Angstrom, sharp S, theta/Ohm symbols, the two
Greek dialytika/tonos–oxia pairs, and the two ST ligatures. Dotted I remains
separate; Greek sigmas, Cherokee and Georgian follow the measured simple
classes. [Exact component sets](tests/fixtures/ctype/fold-simple-comparison.json)
are retained. No full case expansion or normalization is performed.

### Encoding errors stay bytes

Offsets, `-o`, colour and output always use original byte boundaries. Dot
never matches a surrogate encoding, an overlong form or a value above
U+10FFFF. GNU sometimes emits such a dot span only beside another valid
match; scent rejects it consistently. These 70 exact differences are
published, not silently counted as agreement. Where GNU is consistent,
scent follows it: non-overlong legacy four-, five- and six-byte values up
to 0x7fffffff can match a negated class or a literal and are not binary-output
errors, but they are not Unicode scalars and never match dot. Other rejected
bytes remain available to literal byte patterns. Binary suppression follows
the bytes actually being printed, so `-o` can print valid spans from an
otherwise invalid record. A draft bug report with the minimal examples is
kept in the repository's history at commit 277c212; it has not been sent.

## Install and build

Releases are source tags, `v0.2.0` the first. `packaging/scent.rb` and
`packaging/PKGBUILD` build a tag's source archive; that archive's digest is
filled where a package is published, since it cannot live in the tagged tree.
They build with the pinned compiler, not a moving wolf package, check that the
binary prints its own version, and do not replace the system grep. Optional
compatibility names are installed in a separate directory.

```sh
tools/fetch-toolchain
tools/build --all
tools/check-test
```

The pin is wolf **0.2.44**, paired lupin **0.1.63**, and bundled wolf-std
`20e8daba49745fa56d92bfd3d6a3c76de0457f4d`. Archives are checked by digest;
complete runtime/compiler pairs stay together. Build on a compatible host,
not with an arbitrary compiler from PATH.

`wrappers/egrep` and `wrappers/fgrep` are shell scripts requiring `/bin/sh`.
Place them beside a `grep` link to scent. They emit GNU 3.12's measured
obsolescence warning on stderr, even with `--help`, and prepend `-E`/`-F`.
A later conflicting syntax flag is an error, not an override.

## Acceptance

```sh
tools/in-container tools/gate
tools/pax-posture
```

The oracle is a signature-verified release-tarball build in pinned Ubuntu
24.04/glibc 2.39, never the host's distribution grep. The image installs
every package from one dated Ubuntu snapshot, so its libc stays at the
pinned `2.39-0ubuntu8.9`. The image is built with no network: every package
it installs is a file of `ci/oracle-inputs.lock`, named by its size and
SHA512 from Ubuntu's signed package indexes, which `ci/oracle-inputs` fetches
first from the first source that gives exactly those bytes (the Actions cache,
the archive's pool, Launchpad's librarian, the snapshot archive; the pool goes
first because it stayed fast and whole through the snapshot archive's outage of
December 2026). A file no source gives ends with `FETCH-FAILURE`, exit 75.
`tools/in-container` makes a missing image the same way. `tools/oracle --only
NAME` selects exactly one witness; explicit glob selectors are supported.
`--field` reports distribution differences without gating. It probes raw-name
support once on the corpus filesystem; APFS's rejected byte-FF name is
`field-unavailable` with a recorded reason, not a harness crash. Two exact
Darwin argv-decoding rows are [reviewed](tests/field-divergences.json) as
`upstream-blocked`, with their
full witnesses retained. Their GNU column is Darwin CI's; since wolf 0.2.36
their scent column is the runtime's `argument-utf8` trap, platform-free text
measured on Linux (`scent_source`) and checked by the macOS field leg. Stale
reviews remain fatal. The runtime issue draft (0.2.35's abort) is kept in the history at commit 277c212.
`cmp` compares
stdout, stderr, exit status and remaining stdin. Help/version are scent's
own prose; those two actions compare stream shape and status, with exact
stderr (including wrapper warnings).

Every reviewed difference in [`tests/divergences.json`](tests/divergences.json) and
[`tests/m3-divergences.json`](tests/m3-divergences.json) locks the complete case identity and both result tuples. A new input,
changed output, or vanished difference fails the gate. The only dynamic
field is the numeric runtime PID in the two byte-argument witnesses, repeated in each
locale.
`tools/oracle-review-test` rejects nondigits there and changes to every
other byte. No other output is normalized.

`tools/mkscent OUTDIR` builds the static ELF twice and prints equal digests,
size and stripped size. `tools/pax-posture` runs the whole suite in a plain Ubuntu container without
locale data or `LANG`; Python is only the test coordinator. Removing locale
files also makes GNU fall back to C, so this leg replays the exact GNU tuples
captured by a green live static matrix, rather than calling a C-locale oracle
under a UTF-8 name. Captures bind the full oracle pin and every case hash;
stale or missing captures fail. The static live run regenerates the capture
at the same pin before each posture run. The locale work's (#10) reference capture
SHA256 is `d635cc1dde428cdb7437e7680d1d8c457901ad2a85de801684daac25062daeae`;
the retained capture and its run/source manifest, which record its
provenance, are kept in the history at commit 277c212. The Linux PR gate includes both compiler tiers, units,
all CLI cases, engine costs, deterministic static builds, locale-free
acceptance and the 2 GiB streaming-memory gate (below 32 MiB peak RSS).
`tools/measure` records three-run medians on 256 MiB for `-F`, `-G` and `-E`;
the same measurement includes `-r -F -c` over 10,000 files. The added `tools/speed-ci` gate compares all CLI cases through the original
VM as well, runs named cache-overflow/literal/prefix witnesses, and checks
sixteen workloads against explicit regression ceilings. Each workload uses
one warmup and eleven interleaved GNU/scent pairs on four CPUs, with output
drained through a pipe. Every row also reports the separate 2× GNU target:
rows above 2× are misses, even when the regression ceiling passes. The
measurements and before/after tables, from #14, #15, #19 and #25, are kept
in the history at commit 277c212.
The latest controlled capture proof closes the backreference workload; twelve
of sixteen measured workloads still miss 2× GNU. M4 remains unmet; passing a
regression ceiling is not a waiver of the separate 2× target.
The existing reader gate also checks 271 additional record/capture tuples,
including the binary-context separator between files and unterminated records.
The recorder uses `GITHUB_SHA` when supplied, otherwise resolves `HEAD` from
its own checkout, independently of the caller's working directory. Missing or
malformed provenance stops the measurement before any workloads run. The
container launcher forwards the CI identity without changing Git's safety
configuration; tests cover non-repository callers and unavailable metadata.
Physical CPU IDs are recorded and must be four contiguous cores. Optional
`--before-bin` measurements interleave the control binary with scent and GNU,
checking all three result tuples. Each engine's exact status, stdout digest and
length, empty stderr and twelve checked runs are retained with the row.
`tools/speed-check --retained-target NAME` additionally requires a target median
improvement and rejects any other candidate range wholly slower than its before
range. Source and binary hashes bind each new run. `SCENT_CPUS` selects the
four-core block for `tools/speed-ci` (default `0-3`); no taskset shim is needed.
Full CI adds the macOS field leg, under its own 35-minute limit inside the
job's 40. Its length never fails the job; `tools/field-report`, the step
after it, is its verdict: red on a stale review, an early end without the
oracle's summary, or a leg that never started, and a report, not red, when
the runner cuts it at the limit.

`tools/ratio` adds ratio rows against the pinned GNU build in the same
run: `-c` over 5,000 small files, a literal and a regular expression over
100 MiB, and eight more over 100 MiB for the literal search described under
Design and sources: the literal absent (`absent`), ending every line (`dense`),
in short runs among long stretches without it (`bursts`), in runs of fifteen
lines broken by one line without it (`gap15`), on each line independently
with probability 1/4, 1/2 and 3/4 (`density25`, `density50`, `density75`), and
in runs of four among twelve lines without it (`runs4`). Each row runs GNU,
scent and GNU again (the run's own A/A floor) in rotating order on two cores,
31 counted runs each from a small static parent,
and compares only ratios of medians: CPU (user plus system), peak resident
size and minor faults. `tests/ratio-bounds.json` bounds CPU on every row
and resident size on the many-files row; its margins come from the A/A spread
of a calibration take (CPU 3 %, resident size 8.5 %), and a take whose own A/A
lies outside twice its margin is INVALID (exit 75), not a verdict. Each
ceiling is the worst reading of the change's own code across takes on at
least two different days on the held block, times one plus its metric's
margin: the margin covers the spread inside one run, and the second day
covers the drift between takes on the same block, which that spread does not
(up to 2 % on the many-files row). The bounds file lists the readings beside
each ceiling, and a ceiling is not raised while the code under it still fits.
The rows
gate a record on a whole held block and are reported, not gated, on hosted
runners: a hosted runner is a different machine on each run, and two hosted
runs of near-identical code differ by 25 to 35 % on the same workloads, so a
ceiling measured on one machine holds nothing on another.
`tools/ratio-hosted-test` proves the switch through the container itself. With one stdout buffer per run, scent's many-files CPU fell from
12.3 to 2.5 times GNU's, the literal row from 3.1 to 2.8 and the regular
expression from 2.5 to 2.3. Scanning for line ends sixteen bytes at a time
took them to 2.1, 2.2 and 1.9. Searching each read for the pattern's one
required literal took the literal row to 1.10 times GNU's CPU, the regular
expression to 0.98 and the many-files row to 1.75 (worst calibration readings
1.105, 0.979 and 1.756), on the one held block, in the C locale, and only
where nothing but the selected lines is counted or printed. Where most
lines hold the literal, searching for it first costs more than visiting every
line, so a read falls back to the ordinary path; the rows that do read 2.4 to
3.6 % over the code before the search. Their ceilings, like every other, are
this code's own worst reading on two days times 1.03, which puts dense's about
5.7 % over the code before the search: a ceiling at 3 % over it would leave
0.3 % for noise.

The UTF-8 `-Fi` ratio is a separate regular-file workload, not a pipe-output
measurement. `tools/speed-ci` also runs `tools/ratio --rows ratio-icase-utf8-100M
--output target/ratio-utf8-icase.json --bounds tests/utf8-icase-ratio-bounds.json`.
It checks the original bytes of 2,482 selected lines in a 104,882,494-byte
file against GNU and against the fixture generator. The 2.5× CPU limit is a
regression guard for this row, not a two-day calibration or a new bound on
any other workload. `tools/check-test` separately counts trie visits, decodes
and folds on a smaller input, without timing or changing the shipped binary.

System calls per file are held exactly, not by a ratio.
`tools/ratio-syscalls` counts every call of each ratio row with strace in the
measurement image (`ci/measure.Containerfile`: the oracle image plus strace),
and with `--expect tests/syscall-counts.json` it fails unless scent's calls
per file on the many-files row are exactly the numbers named there: statx 2
and lseek 0, and as many writes as GNU makes on the same row (`"gnu"`: 19,
GNU's blocks of 4,096 bytes for the row's 75,000 bytes). An empty trace fails,
and so does a call wanted above zero with no line in the trace, or a GNU run
missing from the report. The row gates records on the held block and
does not run on hosted runners. Asking the descriptor's offset only for
standard input, and calling stat on each file once, took scent from 9.0 to 7.0 calls
per file on that row (GNU makes 5.0); writing output in GNU's blocks takes it to
6.0. That last change is for GNU's output timing, not for speed: measured with
GNU's own writes (the same binary with `--line-buffered` writes once per line),
a write costs 0.2 to 0.4 µs on the held block, about 0.08 of GNU's time on the
many-files row and 0.05 on the recursive workload.

## Published differences

These deliberate differences keep matching and file-selection rules consistent.
The witness bytes use `\0` for NUL; ordinary output ends in newline.
The complete individual cases and exact answers are in the two manifests above.
Each reviewed row carries its rule's key, in the review files and in the oracle's
`REVIEWED` lines: `whole-word-leftmost-longest`, `double-star-means-star`,
`never-cross-records` and `named-socket-obeys-Dskip` for the four rules in this table,
`utf8-consistency` for the two UTF-8 consistency rules, `withheld-line-neighbours` for
[what stands beside a withheld line](#beside-a-line-that-is-not-valid-utf-8), `upstream-invocation-name`,
`upstream-byte-argv` and `upstream-byte-path` for the upstream-blocked rows, and
`installed-locales` for the one environment difference.

| Rule | Minimal witness | GNU 3.12 | scent | Why |
| --- | --- | --- | --- | --- |
| Whole-word, leftmost-longest | `-E -a -o -b -w '.{1,2}'`, four spaces then `ab` | `0:  \n4:ab\n` | `0:  \n2: \n4:ab\n` | Keep the valid shorter whole-word span GNU's retry omits. BRE is equivalent. |
| `**` means `*` | `-E` with the double-star pattern below, on `a` | No output, status 1 | `a\n`, status 0 | Replacing either `**` with `*` restores GNU's empty-capture path; POSIX leaves adjacent duplication undefined. |
| Never cross records | Pattern-file bytes `x\0y\n`, `-F -z`, input `x\0y\0` | `x\0y\0`, status 0 when in one read | No output, status 1 | GNU `-G`/`-E`, `-F -w` and cross-read `-F` already reject it. Input record boundaries must not depend on read placement. |
| Explicitly named sockets obey `-Dskip` | Create a Unix-domain socket named `socket`; `grep -Dskip x socket` | stderr `grep: socket: No such device or address\n`, status 2 | Empty streams, status 1 | Follow the documented silent skip, as GNU already does for a walked socket and an explicit FIFO. Exact cases: `m2-socket-skip`, `m2-edges-11`; witness (kept in the history at commit 277c212). |

The double-star command is literal (the alternation bar is not escaped):

```sh
printf 'a\n' | grep -E '(A**|.)(a)\1**'
```

The CLI family rows are **94 agree + 56 reviewed** (22 word-span and
34 double-star differences). The 216 NUL-pattern rows are **164 agree +
52 reviewed**; the original two additional NUL witnesses add one agreement and one
reviewed difference under the same rule. The
98,304-byte read-boundary witness is checked as agreement, not waived.
A short double-star bug report and the socket report are drafted, not
sent; both are kept in the history at commit 277c212.

### Beside a line that is not valid UTF-8

In a UTF-8 locale both programs leave out a line or `-o` span that is not valid
UTF-8, print one message for the file and go on. scent prints every selected
line GNU prints, with the same message and status. Some context lines beside the
withheld line differ, and in a file with no final newline so can a separator or a
line number. In the commands, `patterns` is made by
`printf '\377\nneedle\n' > patterns`.

| Input, for `printf` | `LC_ALL=C.UTF-8 grep` with | GNU 3.12 | scent |
| --- | --- | --- | --- |
| `q\nneedle \377\n` | `-nA1 needle` | `1-q\n` | Nothing |
| `needle a\nq\nq\nneedle \377\n` | `-nA1 needle` | `1:needle a\n2-q\n--\n3-q\n` | `1:needle a\n2-q\n--\n` |
| `q\nneedle \377 needle\n` | `-nvoA2 -f patterns` | `2-needle\n2-needle\n` | `2-needle\n` |
| `q \377\nq`, no final newline | `-nvB2 needle` | `--\n2:q\n` | `2:q\n` |
| `needle \377\nneedle \377`, no final newline | `-noB1 -f patterns` | `1:needle\n--\n3:needle\n` | `1:needle\n--\n2:needle\n` |

1. When a match is withheld, GNU's `-A` prints lines from before it: they start
   after the last line it printed, or at the first line of a small file, and
   often end just before the match. scent prints only lines after a match.
2. The same happens after an earlier printed line.
3. GNU repeats part of a context line whose later span is withheld.
4. An unterminated last line gets a separator of its own from GNU with `-v`.
5. GNU gives the second of two lines the number 3 when it is unterminated and a
   span before it was withheld.

The cases are the reviewed ones among `m3-withheld-*`; if either program's answer
changes, the gate fails. In larger input the lines of the first kind start
somewhere past the first line: measured in a regular file of 107 KB, not in one
of 83 KB, and through a pipe already at 35 KB. Through a pipe GNU's own answer
can change between two runs of one command, so no case holds these.

### Blocked upstream: invocation names, byte argv and byte paths

These nine C-locale witnesses, also repeated under UTF-8, are scent/runtime
gaps, not GNU quirks. Each row is executed
and checked as an exact expected difference. Let `D(name)` be
`name: unrecognized option '--bad'\n`, and `U(name)` be
`Usage: name [OPTION]... PATTERNS [FILE]...\nTry 'name --help' for more information.\n`.
The invocation rows all use `--bad`, empty stdin, no stdout and status 2.

| Exact case name | GNU stderr | scent stderr | Upstream |
| --- | --- | --- | --- |
| `not-yet-argv0-diagnostic-0` | `D(/abs/path/grep) + U(grep)` | `D(grep) + U(grep)` | wolf-lang#899, #904 |
| `not-yet-argv0-diagnostic-1` | `D(./grep) + U(grep)` | `D(grep) + U(grep)` | wolf-lang#899, #904 |
| `not-yet-argv0-diagnostic-2` | `D(hound) + U(hound)` | `D(grep) + U(grep)` | wolf-lang#899, #904 |
| `not-yet-argv0-usage-0` | `D(/abs/path/grep) + U(grep)` | `D(grep) + U(grep)` | wolf-lang#899, #904 |
| `not-yet-argv0-usage-1` | `D(./grep) + U(grep)` | `D(grep) + U(grep)` | wolf-lang#899, #904 |
| `not-yet-argv0-usage-2` | `D(hound) + U(hound)` | `D(grep) + U(grep)` | wolf-lang#899, #904 |
| `not-yet-argv-bytes-0`: `-F`, byte FF pattern, empty stdin | No output/status 1 | Runtime trap below (argument 2), status 134 | wolf-lang#406, #904 |
| `not-yet-argv-bytes-1`: `-F x`, byte FF filename | `grep: <FF>: No such file or directory\n`, status 2 | Runtime trap below (argument 3), status 134 | wolf-lang#406, #904 |
| `m2-upstream-byte-name`: ASCII argv `-r x tree`, file `tree/<FF>` contains `x\n` | stdout hex `747265652fff3a780a`, empty stderr, status 0 | Empty stdout; stderr `grep: directory entry is not UTF-8\n`, status 2 | wolf-lang#687, #912: listing exposes byte names, but open/stat paths require UTF-8. Exact witness kept in the history at commit 277c212. |

The two byte-argument rows have no stdout. Their full stderr is fixed in
the manifest, byte for byte; status is 134. Since wolf 0.2.36 the runtime's
text argv reader traps by argument index where 0.2.35 panicked and aborted
(`-6`, with a process id typed in the manifest):

```text
wolf-trap: argument-utf8
  argument N is not UTF-8; read it with env_args_bytes()
```

`N` is 2 for the pattern row and 3 for the filename row. wolf 0.2.36 ships
the builtins these rows wait on (`env_arg0`, `env_args_bytes`); until scent
reads its arguments through them, diagnostics and `--help`'s usage line
use the fixed invocation name `grep`; full-path invalid-option
prefixes and alternate invocation names differ. No `os_exe` basename is
substituted: it would be wrong under symlinks. `/bin/grep` can be a symlink
to scent without a private name-override option. Raw invalid-UTF-8 argv traps; use pattern files
for arbitrary pattern bytes. Retirement requires replaying these witnesses
at the new pin, not deleting them without a check. The byte-filename gap
requires filesystem byte-path APIs (#687/#912), not merely byte argv or
UTF-8 locale support. `--exclude-from` itself accepts arbitrary byte
patterns, trims trailing C-locale whitespace and preserves rule order.

## Design and sources

[docs/MAP.md](docs/MAP.md) describes the matcher seam and bounded buffers;
[docs/RE.md](docs/RE.md) describes the immutable regex and reusable workspace.
Input is never a whole-file string. Per-chunk regions release temporary
reads/output; only unfinished lines and requested context survive, in a
region block freed when the operand ends, so memory does not grow with the
number of files.

Regular line selection uses a lazy deterministic cache, with the original
state-set VM on cache exhaustion and for unproved backreferences. Straight-line,
case-sensitive byte captures can extend an exact literal proof at a reference;
conditional, repeated, folded, scalar or unfinished captures retain the VM.
Bounds are 128
states, 4,096 transitions and 65,536 stored program counters per chunk;
programs over 2,048 instructions stay on the VM. Exact decoded units and
word/anchor context distinguish transitions. Exact byte spans use independent
span-parser proofs and a skip search; other spans retain the original
leftmost-longest engine. Mandatory-literal proofs reject impossible records.
A fully exact top-level union can retain up to 32 separate literal branches;
an unproved branch or exhausted bound falls back as a whole. Fixed-string
selection shares prefixes and suffix links, with byte-indexed roots and
scalar-aware UTF-8 folding. Line ends are found with the runtime's vector byte
search, sixteen bytes at a time; binary default mode's scan for a line end or
NUL stays a scalar loop over two bytes. Where nothing but the selected lines
is counted or printed (no -v, no context of any width, no -n, -b, -o, colour
or --line-buffered), in the C locale, with the accelerated engine and no NUL in
the read under binary default mode, each read is searched once for the one
literal every selected line must contain, and only the lines it lands in go
to the matcher. For `-i`, the literal must be at least two bytes long; each
ASCII letter gives both cases the same skip distance, without folding the
read buffer.

Under the same output restrictions, UTF-8 `-Fi` without `-w` or `-x` can
skip complete records even with multiple patterns. A four-byte filter marks
every possible byte at each position across the measured case classes. It
tracks all possible offsets when a fold changes the encoded width. If any
spelling is too short or a prefix cannot be proved, matching stays on the
ordinary path. A prefix hit only identifies a candidate: the scalar matcher
still checks the complete record, and output still uses the original bytes.
Both searches preserve line numbers, offsets, the `-m` stop and the resume
offset. Once 16 lines of a read contain candidates
and they make up seven sixteenths of the bytes searched in it, the rest of the
read takes the ordinary path. Inactive
context history does not enter its storage region. EOF with no unfinished record
skips matcher/output workspace allocation; unterminated records still take the
normal matching path. Optional or unproved
literals never reject a record. No optimization changes the published differences.

The current std pin still allocates each read chunk. The newer `read_into`
wrapper is measured separately rather than silently changing the dependency:
it also allocates a chunk and copies it into the retained buffer. A genuinely
allocation-free read remains separate work.


Sources are POSIX.1-2024, GNU grep documentation and black-box runs, plus
cited design references from the project's own ferp and yew engines.
GNU grep, gnulib, glibc regex, busybox and PCRE2 implementation sources are
never read. GNU is the behavioral oracle except for the explicit,
individually checked consistency decisions above.

Rules of behaviour are derived from recorded outputs of the reference tool, GNU
grep 3.12, kept with this repository's tests. The reference's source is never
opened: a script fetches the archive and compiles it, only to make the program
that is run. Each rule can be rechecked against its recordings. They are in
`tests/recordings/`, where every recorded case names the rules it supports, and
the oracle fails if GNU no longer gives a recorded answer. The rules for lines that are
not valid UTF-8 are the first kept in this form; earlier ones rest on the oracle
cases, which run GNU again each time.

## Licence

GPL-3.0-or-later (`LICENSE`), with the wolf Training Data Permission
(`LICENSE-TRAINING-DATA`).

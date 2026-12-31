# Changelog

## Unreleased — 0.2.2

- In a UTF-8 locale, a line that is not valid UTF-8 no longer hides the matches after it. scent printed `binary file matches` and stopped reading the file, with exit status 0; it now leaves out that line alone and goes on, and prints the message once, after the file's output, as GNU grep 3.12 does. Some context lines beside such a line, and what surrounds an unterminated last line, still differ from GNU's; the README lists them.

- Write output when the pinned GNU build does: a regular file or a pipe in blocks of 4,096 bytes across files, pending output before each message, a terminal or --line-buffered line by line; a write that fails mid-run ends the run with one message, and one that fails before a message is reported, bare, when the run ends. scent's writes on the many-files row are held to GNU's exactly; add 47 oracle rows (and their UTF-8 clones) on when output reaches its descriptor. The cost gain is small: a write costs 0.2 to 0.4 µs on the held block, so this saves about 0.08 of GNU's time on the many-files row and 0.05 on the recursive workload.

- Patterns that need the automaton, such as character classes, anchors and `-w`, step through one flat table, and what it has learnt is kept for the whole run instead of being rebuilt for every read and every file. Output is unchanged.

- A search for a pattern that must hold one literal passes over the lines without it a whole read at a time with `-n`, `-b`, `-o`, context, colour and `--line-buffered` too, and in UTF-8 locales with and without `-i`. Before, it did so only in the C locale with none of those options, and with `-F -i` in UTF-8. Output is unchanged.

- A read that a signal interrupts is tried again, for searched files, standard input, `-f` pattern files and `--exclude-from` files, as GNU grep does. scent said `Interrupted system call` and exited 2.

- With standard output closed, a search that selects a line now reports `write error: Bad file descriptor`, as GNU grep does. It could say that the input file is also the output.

- `-F` with several patterns that fold within ASCII no longer hands matching lines to the matcher one by one: on counted inputs where over 9,500 lines went, 2 do. `-o` with one plain literal and no `-m` asks for no further spans line by line: 2 such requests where there were 11,568. Output is unchanged.

- `-c`, `-q`, `-l` and `-L` for one plain literal pass through a line longer than a read without gathering it: 0 matcher calls on counted long lines. A recursive search asks about each listed file once less: 1 `lstat` where there were 106 on a counted tree. Small files under `-c`, and plain printed matches in them, set up no streaming storage. Output is unchanged.

- A search for one literal that decides a line by itself (a plain pattern, `-x`, or `-w` in the C locale) no longer hands the lines that hold it to the matcher one by one, however many they are: on counted inputs where 6,347 to 10,000 lines did, 2 do. Output is unchanged.

- In a UTF-8 locale, ASCII text is no longer decoded byte by byte: three counted searches go from over 9,000 decodes to 12, and three from over 5,000 case-folding lookups to none. Output is unchanged.

- A pattern that can only match from the start of a line stops reading a line once no match is possible: 120 table reads where there were 8,160 on 120 rejected lines. Output is unchanged.

- With leading context, a line already printed is no longer saved for it: two counted searches go from 2,000 saves to none. Output is unchanged.

- Lines are copied into the output block in runs instead of byte by byte. What is written, and when, is unchanged.

## 0.2.1 — 2026-12-15

- In the C locale, `-i` uses a case-folded literal to skip chunks that cannot match. On a sparse 100 MiB count benchmark, median CPU time went from 2.03 to 0.94 times that of GNU grep 3.12.

- For UTF-8 fixed-string searches with `-i`, scent skips records whose bytes cannot begin a match and verifies candidates with the usual matcher. On a sparse multilingual 100 MiB benchmark, median CPU time went from 23.6 to 1.12 times that of GNU grep 3.12.

- The Arch recipe's check compares the first line of `scent --version` with `scent $pkgver`; it compared the whole output, which has a second line (the licence), so the check could not pass. `ci/tiers-test.py` T14 runs that line against what `src/scent.lu` prints.

- Ask the descriptor's offset only for standard input and stat each file once: two system calls fewer per file. scent's system calls per file on the many-files row are held exactly; add oracle rows for operand offsets and widths.

- Find line ends with the runtime's vector byte search, sixteen bytes at a time; add oracle rows for line ends at vector and chunk edges.

- Pin wolf 0.2.44 / lupin 0.1.63, with the std tree 0.2.44 bundles; scent's behaviour, its reviews and both recipes' checks are unchanged.

- Hold each operand's unfinished line and context in a region block freed when the operand ends: resident memory no longer grows with the number of files.

- Fetch every image package through a bounded retry ladder and install only what was fetched; cache the oracle image by its recipe, with a step budget that outlasts the ladder; a package mirror that does not answer is a named fetch failure (exit 75), not a cancelled job. Shape and code from howl#2.

- Search each read once for the pattern's one required literal where nothing but the selected lines is counted or printed, in the C locale, and send only the lines it lands in to the matcher; a read falls back to visiting every line once seven sixteenths of its bytes hold the literal. On the held block the literal row reads 1.10 times GNU's CPU (from 2.2), the regular expression 0.98 (from 1.87) and the many-files row 1.75 (from 2.0). Where reads fall back, the rows read up to 3.6 % over the code before the search: dense and gap15 within 3 % of it, density50 and density75 within 4 % (they measured 3.1 to 3.6 % and 3.3 % over it). Under a UTF-8 locale the search never runs, and each line costs about 35 more instructions than before, 0.5 % (counted on one Mac, not timed). Add ratio rows by how much of the input holds the literal, and oracle rows on both sides of the search and across its fallback.

- Accept GNU's keyring by the signer's fingerprint, not by the file's digest: GNU replaced the file three times in 26 days with the tarball, its signer and the oracle binary unchanged. The tarball digest, the signer's fingerprint and the binary digest stay pinned; the keyring's digest is recorded as observed. Add an offline test of the source check.

## 0.2.0 — 2026-11-24

- Release as the v0.2.0 source tag: the binary, this file and both packaging recipes are checked to name one version.

- Name each reviewed difference by its rule in words, never by a number or a tag.

- Make one stdout buffer per run; add CPU and resident-size ratio rows against the pinned GNU build, bounded from a calibrated take.

- Select nothing and read no file for an empty pattern set without -v or -L; read colour settings after the pattern files.

- Pin wolf 0.2.36 / lupin 0.1.58; replay the byte-FF argv reviews at its argument-utf8 trap.

- Add raw-order recursive walking, directory/device policies and ordered glob filters.
- Add terminal colour, GREP_COLORS capabilities and deprecated GREP_COLOR warnings.
- Gate M2 against the pinned GNU build; publish socket-skip and byte-path differences.
- Keep UTF-8 locale semantics explicitly refused until M3.

- Establish the pinned toolchain and GNU grep 3.12 clean-room oracle.

- Join default BRE and ERE to the C-locale CLI and pin wolf 0.2.35.
- Add exact published differences, obsolete-name wrappers and the M1 matrix.
- Check output identity by descriptor; draft source packaging and PAX handoff.

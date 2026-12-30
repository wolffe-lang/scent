#!/usr/bin/env python3
"""Count the bytes that go to the output buffer one at a time, in a throwaway build; the shipped binary has no counter.

Bytes taken from the input are copied in runs. Only what scent adds may go one at a time: names, numbers, separators,
colours and line ends. So the count must equal the bytes printed less the bytes of the lines or spans among them, which
each row works out from its own input. In line mode every byte still goes one at a time, because any may be a line end.
The writes are counted too: one for each full block and one for the rest, or in line mode one for each line.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
BLOCK = 4096


def instrument(src):
    def insert(old, new):
        path = src / 'out/out.lu'
        text = path.read_text(encoding='utf-8')
        if text.count(old) != 1:
            raise ValueError(f'output-work: need one probe site for {old!r}')
        path.write_text(text.replace(old, new), encoding='utf-8')

    insert('pub struct Output {\n', 'pub struct Output {\n    puts: int,\n    writes: int,\n')
    insert('    Output { buf: b,', '    Output { puts: 0, writes: 0, buf: b,')
    insert('pub fn byte_put(mut o: Output, b: byte) {\n', 'pub fn byte_put(mut o: Output, b: byte) {\n    o.puts += 1\n')
    insert('    if o.used == 0 || o.failed { return }\n    fs_write_chunk(1, o.buf[0..o.used]) else |_| {\n',
           '    if o.used == 0 || o.failed { return }\n    o.writes += 1\n    fs_write_chunk(1, o.buf[0..o.used]) else |_| {\n')
    insert('pub fn finish(mut o: Output) -> bool {\n', 'pub fn finish(mut o: Output) -> bool {\n    flush(mut o)\n    eprint("puts {o.puts} writes {o.writes}")\n')


def main():
    (ROOT / 'target').mkdir(exist_ok=True)
    failed = 0
    with tempfile.TemporaryDirectory(dir=ROOT / 'target') as directory:
        tmp = Path(directory)
        built = {}
        for name in ('plain', 'probe'):
            shutil.copytree(ROOT / 'src', tmp / name / 'src')
            if name == 'probe':
                instrument(tmp / name / 'src')
            built[name] = tmp / name / 'scent'
            subprocess.run([os.environ['WOLF'], 'build', '--deny-warnings', 'src/scent.lu', '-o', built[name]],
                           cwd=tmp / name, check=True)

        def puts(args, data):
            """(bytes put one at a time, writes, output); the counter build must print what the plain one prints."""
            (tmp / 'data').write_bytes(data)
            runs = {}
            for name, exe in built.items():
                runs[name] = subprocess.run([exe, *args, 'data'], cwd=tmp, env=dict(os.environ, LC_ALL='C'),
                                            stdin=subprocess.DEVNULL, capture_output=True)
                if runs[name].returncode != 0:
                    raise ValueError((args, name, runs[name].returncode, runs[name].stderr[-300:]))
            if runs['plain'].stdout != runs['probe'].stdout or runs['plain'].stderr:
                raise ValueError(f'output-work: the counter changes the output of {args}')
            words = runs['probe'].stderr.split()
            if len(words) != 4 or words[::2] != [b'puts', b'writes']:
                raise ValueError(f'output-work: unexpected count {runs["probe"].stderr[-100:]!r}')
            return int(words[1]), int(words[3]), runs['plain'].stdout

        def verdict(name, count, want, printed):
            nonlocal failed
            failed += count != want
            print(f'{"PASS" if count == want else "FAIL"} {name} one-at-a-time={count} added-by-scent={want} printed={printed}', flush=True)

        def blocks(name, writes, want, printed):
            nonlocal failed
            failed += writes != want
            print(f'{"PASS" if writes == want else "FAIL"} {name}-writes writes={writes} want={want} printed={printed}', flush=True)

        # Several reads of lines of many lengths, every fifth one with the word.
        lines = [b'%05d ' % i + b'abcdefghij klmnop '[:1 + i % 17] * (1 + i % 9) + (b'needle' if i % 5 == 0 else b'') for i in range(6000)]
        data = b''.join(line + b'\n' for line in lines)
        text = sum(map(len, lines))
        hits = [line for line in lines if b'needle' in line]
        near = [line for i, line in enumerate(lines) if any(b'needle' in x for x in lines[max(0, i - 1):i + 2])]
        long = b'x' * (3 * BLOCK + 7)

        for name, args, body, content in [
                ('output-runs-all', ['-v', 'absent'], data, text),
                ('output-runs-number', ['-nv', 'absent'], data, text),
                ('output-runs-filename', ['-Hv', 'absent'], data, text),
                ('output-runs-context', ['-C1', 'needle'], data, sum(map(len, near))),
                ('output-runs-only', ['-o', 'needle'], data, len(hits) * len(b'needle')),
                ('output-runs-colour', ['--color=always', 'needle'], data, sum(map(len, hits))),
                ('output-runs-long-line', ['x'], long + b'\n', len(long))]:
            count, writes, out = puts(args, body)
            verdict(name, count, len(out) - content, len(out))
            blocks(name, writes, -(-len(out) // BLOCK), len(out))
        count, writes, out = puts(['--line-buffered', '-v', 'absent'], data)
        verdict('output-line-mode', count, len(out), len(out))
        blocks('output-line-mode', writes, len(lines), len(out))

        # Dense context (-C2 on all-matching lines, -C1 on alternating lines): every line is
        # already printed on selection or as trailing context, so reader.save must not copy
        # already-printed lines into the leading-context history ring.
        save_src = tmp / 'save-probe' / 'src'
        shutil.copytree(ROOT / 'src', save_src)
        rpath = save_src / 'reader/reader.lu'
        rtext = rpath.read_text(encoding='utf-8')
        site = '    if h.rows.len < flags.before {\n'
        if rtext.count(site) != 1:
            raise ValueError('output-work: need one reader.save probe site')
        rpath.write_text(rtext.replace(site, '    eprint("save")\n' + site), encoding='utf-8')
        save_exe = tmp / 'save-probe' / 'scent'
        subprocess.run([os.environ['WOLF'], 'build', '--deny-warnings', 'src/scent.lu', '-o', save_exe],
                       cwd=tmp / 'save-probe', check=True)
        for name, args, body in [
                ('context-save-dense', ['-C2', 'needle'], b'alpha beta gamma needle\n' * 2000),
                ('context-save-alt', ['-C1', 'needle'], (b'alpha needle\nquiet line\n') * 1000)]:
            (tmp / 'ctx-data').write_bytes(body)
            plain_r = subprocess.run([built['plain'], *args, 'ctx-data'], cwd=tmp, env=dict(os.environ, LC_ALL='C'),
                                     stdin=subprocess.DEVNULL, capture_output=True, check=True)
            probe_r = subprocess.run([save_exe, *args, 'ctx-data'], cwd=tmp, env=dict(os.environ, LC_ALL='C'),
                                     stdin=subprocess.DEVNULL, capture_output=True, check=True)
            if plain_r.stdout != probe_r.stdout:
                raise ValueError(f'output-work: save probe changed stdout for {name}')
            saves = probe_r.stderr.count(b'save\n')
            ok = saves == 0
            failed += not ok
            print(f'{"PASS" if ok else "FAIL"} {name} saves={saves} want=0', flush=True)
    return int(failed != 0)


if __name__ == '__main__':
    sys.exit(main())

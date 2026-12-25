#!/usr/bin/env python3
"""Count the lines handed to the matcher in a throwaway build; the shipped binary has no counters.

A pattern with one required literal can be looked for across a whole read, so that only the lines
it lands in reach the matcher. The probe prints one line on stderr for each line that does. The
input is three reads with eight lines that hold the literal, so at most those eight and the lines
cut by a read's edge, one an edge and one at the end, may be matched, whatever is printed.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
READ = 98304
READS = 3
AT = (1, 700, 701, 705, 3500, 5200, 6000, 8000)


def text(hit):
    """About 9,000 lines over three reads, eight of them `hit`."""
    lines, size, i = [], 0, 0
    while size < READ * READS - 100:
        line = hit if i in AT else 'some quiet words, line %05d' % i
        lines.append(line)
        size += len(line.encode()) + 1
        i += 1
    data = ('\n'.join(lines) + '\n').encode()
    assert READ * (READS - 1) < len(data) <= READ * READS and data.count((hit + '\n').encode()) == len(AT)
    return data


def instrument(src):
    path = src / 'matcher/matcher.lu'
    old = '    if compiled.syntax == "F" {\n        return fixed.line_matches('
    body = path.read_text(encoding='utf-8')
    if body.count(old) != 1:
        raise ValueError('search-work: need one probe site in matcher.lu')
    path.write_text(body.replace(old, '    eprint("line")\n' + old), encoding='utf-8')


def main():
    (ROOT / 'target').mkdir(exist_ok=True)
    failed = 0
    with tempfile.TemporaryDirectory(dir=ROOT / 'target') as directory:
        tmp = Path(directory)
        shutil.copytree(ROOT / 'src', tmp / 'src')
        instrument(tmp / 'src')
        exe = tmp / 'probe'
        subprocess.run([os.environ['WOLF'], 'build', '--deny-warnings', 'src/scent.lu', '-o', exe], cwd=tmp, check=True)
        plain, wide = 'here is a needle to find', 'ici une aiguille d’été, été'
        for name, locale, args, hit in [
                ('plain', 'C', ['needle'], plain),
                ('number', 'C', ['-n', 'needle'], plain),
                ('offset', 'C', ['-b', 'needle'], plain),
                ('only', 'C', ['-o', '-E', 'need[a-z]+'], plain),
                ('after', 'C', ['-A', '1', 'needle'], plain),
                ('before', 'C', ['-B', '3', 'needle'], plain),
                ('context', 'C', ['-n', '-C', '2', 'needle'], plain),
                ('utf8', 'C.UTF-8', ['needle'], plain),
                ('utf8-wide', 'C.UTF-8', ['-E', 'd’été'], wide),
                ('utf8-icase', 'C.UTF-8', ['-i', 'nEEdle'], plain),
                ('utf8-number', 'C.UTF-8', ['-n', 'needle'], plain),
                ('utf8-context', 'C.UTF-8', ['-C', '2', 'needle'], plain)]:
            path = tmp / name
            path.write_bytes(text(hit))
            runs = {}
            for engine in ('auto', 'vm'):
                env = dict(os.environ, LC_ALL=locale, SCENT_MATCH_ENGINE=engine)
                runs[engine] = subprocess.run([exe, *args, path], env=env, stdin=subprocess.DEVNULL, capture_output=True)
                if runs[engine].returncode != 0 or set(runs[engine].stderr.splitlines()) != {b'line'}:
                    raise ValueError((name, engine, runs[engine].returncode, runs[engine].stderr[:200]))
            if runs['auto'].stdout != runs['vm'].stdout:
                raise ValueError(f'search-work: the engines print different bytes for {args}')
            lines, limit = runs['auto'].stderr.count(b'line\n'), len(AT) + READS
            ok = lines <= limit
            failed += not ok
            print(f'{"PASS" if ok else "FAIL"} search-skips-lines-{name} matched-lines={lines} at-most={limit}', flush=True)
    return int(failed != 0)


if __name__ == '__main__':
    sys.exit(main())

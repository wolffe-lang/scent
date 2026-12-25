#!/usr/bin/env python3
"""Count automaton work in a throwaway build; the shipped binary has no counters.

The probe prints one line on stderr each time a transition is computed (`step`), each
time a line is handed to the state-set engine because the automaton gave up (`vm`), and one
each time a transition is looked up in the hash map (`map`) instead of the table.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
READ = 98304
CLASS = '[[:upper:]][[:lower:]]+[0-9]{2}'
WORDS = ['Alder12 grows', 'birch and Cedar', 'Elm7 fir', 'Gorse345', 'no trees here', 'x Hazel99 y', 'IVY 10', 'Juniper1']
WIDE = ['Érable12 pousse', 'береза и Клен34', 'Ωμέγα7', 'no trees here', 'x Hazel99 y']


def block(lines):
    """Whole lines, exactly one read long: the last one is padded to end on the read's edge."""
    out, i = bytearray(), 0
    while True:
        line = (lines[i % len(lines)] + '\n').encode()
        if len(out) + len(line) > READ - 80:
            break
        out += line
        i += 1
    out += b' ' * (READ - len(out) - 1) + b'\n'
    assert len(out) == READ
    return bytes(out)


def instrument(src):
    def insert(file, old, new):
        path = src / file
        text = path.read_text(encoding='utf-8')
        if text.count(old) != 1:
            raise ValueError(f'automaton-work: need one probe site for {old!r} in {file}')
        path.write_text(text.replace(old, new), encoding='utf-8')

    insert('re/dfa.lu', '    new_generation(mut ws)\n', '    eprint("step")\n    new_generation(mut ws)\n')
    insert('re/dfa.lu', '            next = ws.dfa.edges[key] else -1\n',
           '            eprint("map")\n            next = ws.dfa.edges[key] else -1\n')
    insert('re/backref.lu', '    dfa_matches(re, mut ws, bytes, lo, hi) else {\n',
           '    dfa_matches(re, mut ws, bytes, lo, hi) else {\n        eprint("vm")\n')


def count(exe, args, paths, locale):
    """(steps, vm lines, map lookups) of one run whose selected bytes equal the state-set engine's."""
    runs = {}
    for engine in ('auto', 'vm'):
        env = dict(os.environ, LC_ALL=locale, SCENT_MATCH_ENGINE=engine)
        runs[engine] = subprocess.run([exe, *args, *paths], env=env, stdin=subprocess.DEVNULL, capture_output=True)
        if runs[engine].returncode not in (0, 1):
            raise ValueError((args, engine, runs[engine].returncode, runs[engine].stderr[-300:]))
    if (runs['auto'].returncode, runs['auto'].stdout) != (runs['vm'].returncode, runs['vm'].stdout):
        raise ValueError(f'automaton-work: the engines select different bytes for {args}')
    lines = runs['auto'].stderr.splitlines()
    if set(lines) - {b'step', b'vm', b'map'}:
        raise ValueError(f'automaton-work: unexpected message {sorted(set(lines) - {b"step", b"vm", b"map"})[:3]}')
    return lines.count(b'step'), lines.count(b'vm'), lines.count(b'map')


def main():
    (ROOT / 'target').mkdir(exist_ok=True)
    failed = 0
    with tempfile.TemporaryDirectory(dir=ROOT / 'target') as directory:
        tmp = Path(directory)
        shutil.copytree(ROOT / 'src', tmp / 'src')
        instrument(tmp / 'src')
        exe = tmp / 'probe'
        subprocess.run([os.environ['WOLF'], 'build', '--deny-warnings', 'src/scent.lu', '-o', exe], cwd=tmp, check=True)

        def verdict(name, ok, text):
            nonlocal failed
            failed += not ok
            print(f'{"PASS" if ok else "FAIL"} {name} {text}', flush=True)

        def files(name, data):
            (tmp / name).write_bytes(data)
            return [tmp / name]

        for name, args, lines, locale in [
                ('class', ['-E', CLASS], WORDS, 'C'),
                ('anchor', ['-E', '^[A-Z][a-z]+[0-9]'], WORDS, 'C'),
                ('word', ['-w', '-E', '[A-Za-z]+[0-9]{2}'], WORDS, 'C'),
                ('utf8', ['-E', CLASS], WIDE, 'C.UTF-8')]:
            data = block(lines)
            one, vm, maps = count(exe, args, files(name, data), locale)
            if one == 0 or vm:
                raise ValueError(f'automaton-work: {name} does not run on the automaton: steps={one} vm={vm}')
            # A byte's next state is one table read; only characters outside ASCII may take the map.
            wide = sum(c > '\x7f' for c in data.decode())
            verdict(f'automaton-table-{name}', maps <= wide, f'map-lookups={maps} wide-characters={wide} bytes={READ}')
    return int(failed != 0)


if __name__ == '__main__':
    sys.exit(main())

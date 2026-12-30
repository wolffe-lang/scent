#!/usr/bin/env python3
"""Count automaton work in a throwaway build; the shipped binary has no counters.

The probe prints one line on stderr each time a transition is computed (`step`) and each
time a line is handed to the state-set engine because the automaton gave up (`vm`), and one
each time a transition is looked up in the hash map (`map`) instead of the table. Every
read of these inputs holds the same bytes, so an automaton that is kept has nothing left to
learn after the first: the counts are compared with one read's, never with a chosen number.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
READ = 98304
READS = 12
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


def scrambled(count):
    """Lines of a and b in an order with no short period, from a fixed linear recurrence."""
    state, lines = 1, []
    for _ in range(count):
        line = ''
        for _ in range(40):
            state = (state * 1103515245 + 12345) % 2 ** 31
            line += 'ab'[state >> 20 & 1]
        lines.append(line)
    return lines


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

        def files(name, data, copies):
            paths = []
            for i in range(copies):
                paths.append(tmp / f'{name}{i}')
                paths[-1].write_bytes(data)
            return paths

        for name, args, lines, locale in [
                ('class', ['-E', CLASS], WORDS, 'C'),
                ('anchor', ['-E', '^[A-Z][a-z]+[0-9]'], WORDS, 'C'),
                ('word', ['-w', '-E', '[A-Za-z]+[0-9]{2}'], WORDS, 'C'),
                ('utf8', ['-E', CLASS], WIDE, 'C.UTF-8')]:
            data = block(lines)
            one, vm, maps = count(exe, args, files(name + '-one', data, 1), locale)
            if one == 0 or vm:
                raise ValueError(f'automaton-work: {name} does not run on the automaton: steps={one} vm={vm}')
            # A byte's next state is one table read; only characters outside ASCII may take the map.
            wide = sum(c > '\x7f' for c in data.decode())
            verdict(f'automaton-table-{name}', maps <= wide, f'map-lookups={maps} wide-characters={wide} bytes={READ}')
            many, vm, _ = count(exe, args, files(name + '-many', data * READS, 1), locale)
            verdict(f'automaton-kept-across-reads-{name}', many == one and vm == 0, f'reads={READS} steps={many} one-read={one}')
        # Files share the run's automaton as reads do.
        data = block(WORDS)
        one, _, _ = count(exe, ['-h', '-E', CLASS], files('file-one', data, 1), 'C')
        many, vm, _ = count(exe, ['-h', '-E', CLASS], files('file-many', data, READS), 'C')
        verdict('automaton-kept-across-files', many == one and vm == 0, f'files={READS} steps={many} one-file={one}')

        # A read that needs more states than the cache holds ends on the state-set engine.
        # That must cost that read only: the plain reads after it fit, and stay on the automaton.
        args = ['-E', '[ab]*[ad][ab]{8}']
        hard, plain = block(scrambled(3000)), block(['ccc ab', 'dd', 'b c a'])
        _, alone, _ = count(exe, args, files('hard', hard, 1), 'C')
        _, easy, _ = count(exe, args, files('plain', plain, 1), 'C')
        if alone == 0 or easy:
            raise ValueError(f'automaton-work: overflow inputs do not separate: hard={alone} plain={easy}')
        _, both, _ = count(exe, args, files('both', hard + plain * READS, 1), 'C')
        verdict('automaton-recovers-after-overflow', both <= alone, f'vm-lines={both} hard-read-alone={alone}')

        # Two kinds of read that each fit the cache alone and do not fit it together: what earlier
        # reads left behind must make room, never send a line to the state-set engine.
        args = ['-E', '[ab]*[ad][ab]{5}|[ef]*[eg][ef]{5}']
        first = block(scrambled(3000))
        second = first.translate(bytes.maketrans(b'ab', b'ef'))
        for name, data in [('first', first), ('second', second)]:
            if count(exe, args, files(name, data, 1), 'C')[1]:
                raise ValueError(f'automaton-work: the {name} read does not fit the cache alone')
        _, vm, _ = count(exe, args, files('turns', (first + second) * READS, 1), 'C')
        verdict('automaton-makes-room-for-a-new-read', vm == 0, f'reads={2 * READS} vm-lines={vm}')

        # An anchored pattern whose line start immediately reaches the empty state must stop
        # without reading the rest of the line.
        dead_src = tmp / 'dead-src'
        shutil.copytree(ROOT / 'src', dead_src)
        dfa_path = dead_src / 're/dfa.lu'
        dfa_text = dfa_path.read_text(encoding='utf-8')
        old_table = '            next = ws.dfa.table[row + unit]\n'
        if dfa_text.count(old_table) != 1:
            raise ValueError('automaton-work: need one dfa table lookup probe site')
        dfa_path.write_text(
            dfa_text.replace(old_table, '            eprint("byte")\n' + old_table),
            encoding='utf-8',
        )
        dead_exe = tmp / 'dead-probe'
        subprocess.run([os.environ['WOLF'], 'build', '--deny-warnings', 'dead-src/scent.lu', '-o', dead_exe],
                       cwd=tmp, check=True)
        dead_file = tmp / 'dead-lines'
        dead_file.write_bytes((b'z' + b'a' * 60 + b' needle\n') * 120)
        dead_run = subprocess.run([dead_exe, '-E', '-c', '^[a-m]+ .*needle$', dead_file],
                                  env=dict(os.environ, LC_ALL='C', SCENT_MATCH_ENGINE='auto'),
                                  stdin=subprocess.DEVNULL, capture_output=True)
        if dead_run.returncode != 1 or dead_run.stdout != b'0\n':
            raise ValueError(f'automaton-work: unexpected anchored result rc={dead_run.returncode} out={dead_run.stdout!r}')
        reads = dead_run.stderr.count(b'byte\n')
        verdict('automaton-dead-state-anchor', reads <= 240, f'table-reads={reads} lines=120 max=240')
    return int(failed != 0)


if __name__ == '__main__':
    sys.exit(main())

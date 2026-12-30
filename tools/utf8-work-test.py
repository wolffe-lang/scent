#!/usr/bin/env python3
"""Count work in a throwaway build; keep probes out of measured binaries."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_SHA256 = 'a54d2b9ecda37a98172205e8c429551e59921bbab4bdc146eb7377f9adc65f03'
ARGS = ['-Fi', '-e', 'ÉTÉ', '-e', 'ΔΊΚΗ', '-e', 'ЁЖ', '-e', 'ÅNGER']
MISSES = ('une planète et une étoile dans le ciel\nήλιος φῶς και βουνό\n'
          'ветер и снег за окном\nsølv, sjø og snø nordpå\n一二三 角と葉\n').encode()
HITS = [s.encode() for s in ('été 009 été\n', 'δίκη θεός\n', 'ёж и кошка\n', 'ånger Øresund\n')]


def instrument(src):
    # Workspaces last one chunk. Report once there, not once per character.
    def insert(file, old, new):
        path = src / file
        text = path.read_text(encoding='utf-8')
        if text.count(old) != 1:
            raise ValueError(f'utf8-work: need one probe site for {old} in {file}')
        path.write_text(text.replace(old, new), encoding='utf-8')

    fixed = 'fixed/fixed.lu'
    trie = 'fixed/trie.lu'
    insert(fixed, 'pub struct Workspace {', 'pub struct Workspace {\n    visits: int, decodes: int, folds: int,')
    insert(fixed, 'searches: List[Search](),', 'searches: List[Search](), visits: 0, decodes: 0, folds: 0,')
    insert(fixed, 'trie_matches(re, buf', 'trie_matches(re, mut ws, buf')
    insert('matcher/matcher.lu', 'scalar_selection(compiled.literal, ws.literal,',
           'scalar_selection(compiled.literal, mut ws.literal,')
    insert(trie, '    ws: Workspace,', '    mut ws: Workspace,')
    insert(trie, 'trie_matches(compiled, buf', 'trie_matches(compiled, mut ws, buf')
    insert(trie, 'trie_matches(compiled: Matcher, buf', 'trie_matches(compiled: Matcher, mut ws: Workspace, buf')
    insert(trie, 'if compiled.trie.nodes[0].terminal', 'ws.visits += 1\n    if compiled.trie.nodes[0].terminal')
    insert(trie, 're.locale_next(buf, at, hi)', 'ws.decodes += 1\n            re.locale_next(buf, at, hi)')
    insert(trie, 'let unit = trie_unit(cp, compiled.', 'if compiled.flags.ignore_case { ws.folds += 1 }\n'
           '        let unit = trie_unit(cp, compiled.')
    insert('reader/reader.lu', 'grouped = writer.any_group', 'grouped = writer.any_group\n'
           '                eprint("work {ws.literal.visits} {ws.literal.decodes} {ws.literal.folds}")')


def fixture(path, full):
    # Four sparse hits in one complete read, or the original 100 MiB workload.
    unit = MISSES * (256 if full else 64)
    expected = bytearray()
    with path.open('wb') as out:
        i = 0
        while i < (2482 if full else 4):
            hit = HITS[i % len(HITS)]
            out.write(unit)
            out.write(hit)
            expected.extend(hit)
            i += 1
    if full:
        h = hashlib.sha256()
        with path.open('rb') as inp:
            for chunk in iter(lambda: inp.read(1 << 20), b''):
                h.update(chunk)
        digest = h.hexdigest()
        assert digest == FIXTURE_SHA256, digest
        print(f'INPUT fold-utf8.txt matches={i} sha256={digest}')
    return expected, i


def run(tmp, full):
    src = tmp / 'src'
    shutil.copytree(ROOT / 'src', src)
    instrument(src)
    exe = tmp / 'probe'
    subprocess.run([os.environ['WOLF'], 'build', '--deny-warnings', 'src/scent.lu', '-o', exe], cwd=tmp, check=True)
    path = tmp / 'fold-utf8.txt'
    expected, hits = fixture(path, full)
    env = dict(os.environ, LC_ALL='C.UTF-8', SCENT_MATCH_ENGINE='auto')
    # A published asymmetric GNU edge: scent uses its measured closure in
    # both directions. The first scalar's width can be two or three bytes.
    special = 'ᲀв\nвᲀ\nᲀᲀ\n'.encode()
    for engine in ('auto', 'vm'):
        check = subprocess.run([exe, '-Fi', 'ВВ'], input=special, capture_output=True,
                               env=dict(env, SCENT_MATCH_ENGINE=engine), check=True)
        if check.stdout != special:
            raise ValueError('utf8-work: inconsistent cross-width fold in ' + engine)
    result = subprocess.run([exe, *ARGS, path], env=env, capture_output=True, check=True)
    if result.stdout != expected:
        raise ValueError('utf8-work: selected bytes differ')
    visits = decodes = folds = 0
    for line in result.stderr.splitlines():
        if not re.fullmatch(rb'work [0-9]+ [0-9]+ [0-9]+', line):
            raise ValueError(line)
        v, d, f = map(int, line.split()[1:])
        visits += v
        decodes += d
        folds += f
    print(f'WORK bytes={path.stat().st_size} hits={hits} visits={visits} decodes={decodes} folds={folds}')
    # Every hit is verified. Large inputs also verify records split across reads.
    budget = hits + (path.stat().st_size // 98304 if full else 0)
    ok = hits <= visits <= budget and hits <= folds == decodes <= budget * 40
    print(('PASS' if ok else 'FAIL') + ' utf8-icase-work')
    return int(not ok)


def dense_work(tmp):
    """Count FOLD_DATA searches and locale_next decodes on dense ASCII UTF-8 workloads."""
    src = tmp / 'dense-src'
    shutil.copytree(ROOT / 'src', src)

    def insert(file, old, new):
        path = src / file
        text = path.read_text(encoding='utf-8')
        if text.count(old) != 1:
            raise ValueError(f'utf8-work: need one probe site for {old!r} in {file}')
        path.write_text(text.replace(old, new), encoding='utf-8')

    insert('re/prefilter.lu', '    var at = fold_start(cp)\n', '    eprint("fold")\n    var at = fold_start(cp)\n')
    insert('re/utf8.lu', 'pub fn locale_next(bytes: List[byte], at: int, end: int) -> (int, int) {\n',
           'pub fn locale_next(bytes: List[byte], at: int, end: int) -> (int, int) {\n    eprint("decode")\n')
    exe = tmp / 'dense-probe'
    subprocess.run([os.environ['WOLF'], 'build', '--deny-warnings', 'dense-src/scent.lu', '-o', exe], cwd=tmp, check=True)

    dense = tmp / 'dense-ascii.txt'
    line = b'alpha beta gamma delta epsilon zeta needle\n'
    dense.write_bytes(line * 120)
    env = dict(os.environ, LC_ALL='C.UTF-8')
    failed = 0
    for name, args, max_folds, max_decodes in [
            ('dense-utf8-icase', ['-c', '-i', 'needle'], 0, 16),
            ('dense-utf8', ['-c', 'needle'], 0, 16),
            ('dense-utf8-icase-print', ['-i', 'needle'], 0, 16),
            ('dense-utf8-multi-icase', ['-Fi', '-c', '-e', 'needle', '-e', 'zebra'], 0, 6000)]:
        auto = subprocess.run([exe, *args, dense], env=dict(env, SCENT_MATCH_ENGINE='auto'), capture_output=True, check=True)
        vm = subprocess.run([exe, *args, dense], env=dict(env, SCENT_MATCH_ENGINE='vm'), capture_output=True, check=True)
        if auto.stdout != vm.stdout:
            raise ValueError(f'utf8-work: {name} auto vs vm stdout differ')
        lines = auto.stderr.splitlines()
        folds = lines.count(b'fold')
        decodes = lines.count(b'decode')
        ok = folds <= max_folds and decodes <= max_decodes
        failed += not ok
        print(f'{"PASS" if ok else "FAIL"} utf8-{name}-work folds={folds} (max {max_folds}) decodes={decodes} (max {max_decodes})',
              flush=True)
    return int(failed != 0)


if __name__ == '__main__':
    (ROOT / 'target').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / 'target') as directory:
        rc = run(Path(directory), '--full' in sys.argv)
        rc |= dense_work(Path(directory))
        sys.exit(rc)

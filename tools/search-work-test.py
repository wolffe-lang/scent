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

        # Dense inputs (~6,000 matching lines over 3 reads): an exact literal search must
        # handle every whole line in the read without falling back to matcher.line_matches
        # on every line (only lines cut across read edges may reach matcher.line_matches).
        dense_lines = []
        dense_size = 0
        idx = 0
        while dense_size < READ * READS - 100:
            line = 'some words on line %05d needle' % idx if idx % 2 == 0 or idx < 2000 else 'some quiet words, line %05d' % idx
            dense_lines.append(line)
            dense_size += len(line.encode()) + 1
            idx += 1
        dense_data = ('\n'.join(dense_lines) + '\n').encode()
        dense_path = tmp / 'dense-work'
        dense_path.write_bytes(dense_data)
        for name, locale, args in [
                ('dense-count', 'C', ['-c', 'needle']),
                ('dense-plain', 'C', ['needle']),
                ('dense-number', 'C', ['-n', 'needle']),
                ('dense-context', 'C', ['-C', '2', 'needle']),
                ('dense-c-icase', 'C', ['-c', '-i', 'nEEdle']),
                ('dense-utf8', 'C.UTF-8', ['-c', 'needle']),
                ('dense-utf8-icase', 'C.UTF-8', ['-c', '-i', 'nEEdle']),
                ('dense-invert-count', 'C', ['-v', '-c', 'needle']),
                ('dense-whole', 'C', ['-x', '-c', 'needle']),
                ('dense-whole-utf8', 'C.UTF-8', ['-x', '-c', 'needle']),
                ('dense-whole-utf8-icase', 'C.UTF-8', ['-x', '-i', '-c', 'nEEdle']),
                ('dense-word', 'C', ['-w', '-c', 'needle'])]:
            runs = {}
            for engine in ('auto', 'vm'):
                env = dict(os.environ, LC_ALL=locale, SCENT_MATCH_ENGINE=engine)
                runs[engine] = subprocess.run([exe, *args, dense_path], env=env, stdin=subprocess.DEVNULL, capture_output=True)
                if runs[engine].returncode not in (0, 1):
                    raise ValueError((name, engine, runs[engine].returncode, runs[engine].stderr[:200]))
            if runs['auto'].returncode != runs['vm'].returncode or runs['auto'].stdout != runs['vm'].stdout:
                raise ValueError(f'search-work: dense {name} engines print different bytes for {args}')
            lines, limit = runs['auto'].stderr.count(b'line\n'), READS + 2
            ok = lines <= limit
            failed += not ok
            print(f'{"PASS" if ok else "FAIL"} search-dense-{name} matched-lines={lines} at-most={limit}', flush=True)

        # Also verify exact -x with actual whole-line matches mixed into dense input.
        whole_lines = [b'needle\n' if i % 10 == 0 else (b'prefix needle suffix %05d\n' % i) for i in range(10000)]
        whole_path = tmp / 'whole-work'
        whole_path.write_bytes(b''.join(whole_lines))
        for name, locale, args in [
                ('whole-hits-count', 'C', ['-x', '-c', 'needle']),
                ('whole-hits-plain', 'C', ['-x', 'needle']),
                ('whole-hits-utf8-icase', 'C.UTF-8', ['-x', '-i', '-c', 'nEEdle'])]:
            runs = {}
            for engine in ('auto', 'vm'):
                env = dict(os.environ, LC_ALL=locale, SCENT_MATCH_ENGINE=engine)
                runs[engine] = subprocess.run([exe, *args, whole_path], env=env, stdin=subprocess.DEVNULL, capture_output=True)
                if runs[engine].returncode != 0:
                    raise ValueError((name, engine, runs[engine].returncode, runs[engine].stderr[:200]))
            if runs['auto'].stdout != runs['vm'].stdout:
                raise ValueError(f'search-work: {name} engines print different bytes for {args}')
            lines, limit = runs['auto'].stderr.count(b'line\n'), READS + 2
            ok = lines <= limit
            failed += not ok
            print(f'{"PASS" if ok else "FAIL"} search-dense-{name} matched-lines={lines} at-most={limit}', flush=True)

        # Multi-pattern ASCII-exact fixed searches must also scan chunks without
        # invoking matcher.line_matches on every whole line in the read.
        pats1000_path = tmp / 'patterns1000'
        pats1000_path.write_text('needle\n' + ''.join(f'absentword{i:04d}\n' for i in range(999)), encoding='ascii')
        for name, locale, args in [
                ('fixed-multi-count', 'C', ['-F', '-c', '-e', 'needle', '-e', 'zebra']),
                ('fixed-multi-plain', 'C', ['-F', '-e', 'needle', '-e', 'zebra']),
                ('fixed-multi-utf8-icase', 'C.UTF-8', ['-Fi', '-c', '-e', 'needle', '-e', 'zebra']),
                ('fixed-1000-count', 'C', ['-F', '-c', '-f', str(pats1000_path)])]:
            runs = {}
            for engine in ('auto', 'vm'):
                env = dict(os.environ, LC_ALL=locale, SCENT_MATCH_ENGINE=engine)
                runs[engine] = subprocess.run([exe, *args, dense_path], env=env, stdin=subprocess.DEVNULL, capture_output=True)
                if runs[engine].returncode not in (0, 1):
                    raise ValueError((name, engine, runs[engine].returncode, runs[engine].stderr[:200]))
            if runs['auto'].returncode != runs['vm'].returncode or runs['auto'].stdout != runs['vm'].stdout:
                raise ValueError(f'search-work: multi {name} engines print different bytes for {args}')
            lines, limit = runs['auto'].stderr.count(b'line\n'), READS + 2
            ok = lines <= limit
            failed += not ok
            print(f'{"PASS" if ok else "FAIL"} search-dense-{name} matched-lines={lines} at-most={limit}', flush=True)

        # Long lines (> 96 KiB read chunk): exact substring counting must stream across
        # chunk boundaries without handing every spanning line to matcher.line_matches,
        # including matches split right across the 98,304-byte read boundary.
        body = (b'abcdefghij klmnopqrst uvwxyz0123 ' * 4000)[:131000]
        seam = b'a' * (READ - 3) + b'needle' + b'b' * 30000 + b'\n'
        long_data = (
            seam
            + body + b' needle\n'
            + body + b' quiet!\n'
            + body + b' needle\n'
            + body + b' quiet!\n'
            + b'x' * (READ + 500) + b' needle'
        )
        long_path = tmp / 'long-lines'
        long_path.write_bytes(long_data)
        for name, locale, args in [
                ('long-lines-count', 'C', ['-c', 'needle']),
                ('long-lines-icase', 'C.UTF-8', ['-c', '-i', 'nEEdle']),
                ('long-lines-quiet', 'C', ['-q', 'needle'])]:
            runs = {}
            for engine in ('auto', 'vm'):
                env = dict(os.environ, LC_ALL=locale, SCENT_MATCH_ENGINE=engine)
                runs[engine] = subprocess.run([exe, *args, long_path], env=env, stdin=subprocess.DEVNULL, capture_output=True)
                if runs[engine].returncode != 0:
                    raise ValueError((name, engine, runs[engine].returncode, runs[engine].stderr[:200]))
            if runs['auto'].returncode != runs['vm'].returncode or runs['auto'].stdout != runs['vm'].stdout:
                raise ValueError(f'search-work: {name} engines print different bytes for {args}')
            lines, limit = runs['auto'].stderr.count(b'line\n'), 0
            ok = lines <= limit
            failed += not ok
            print(f'{"PASS" if ok else "FAIL"} search-{name} matched-lines={lines} at-most={limit}', flush=True)

        # Recursive walk over regular files and non-dereferenced symlinks: known
        # regular entries must avoid per-file lstat, stdout fstat must be hoisted
        # once per run, and LineSpans storage must be reused across files.
        walk_src = tmp / 'walk-probe' / 'src'
        shutil.copytree(ROOT / 'src', walk_src)
        wpath = walk_src / 'walk/walk.lu'
        wtext = wpath.read_text(encoding='utf-8')
        lstat_old = '    let link = fs.lstat(path) else |_| {\n'
        if wtext.count(lstat_old) != 1:
            lstat_old = '    let link = fs_lstat(path) else |_| {\n'
        if wtext.count(lstat_old) != 1:
            raise ValueError('search-work: need one lstat probe site in walk.lu')
        wtext = wtext.replace(lstat_old, '    eprint("lstat")\n' + lstat_old, 1)
        fstat_old = 'fs_fstat_record(1) else List[int]()'
        if wtext.count(fstat_old) != 1:
            raise ValueError('search-work: need one stdout fstat probe site in walk.lu')
        wtext = wtext.replace(fstat_old, '{ eprint("out_fstat"); ' + fstat_old + ' }', 1)
        run_pos = wtext.index('pub fn run(')
        visit_part = wtext[:run_pos]
        for vreg_old in ('region child {\n', 'region batch {\n'):
            visit_part = visit_part.replace(vreg_old, 'eprint("visit_region")\n                    ' + vreg_old)
        run_part = wtext[run_pos:]
        for reg_old in ('region operand {\n', 'region batch {\n'):
            run_part = run_part.replace(reg_old, 'eprint("run_region")\n        ' + reg_old)
        wtext = visit_part + run_part
        wpath.write_text(wtext, encoding='utf-8')
        bpath = walk_src / 'bytefind/bytefind.lu'
        btext = bpath.read_text(encoding='utf-8')
        ls_old = 'pub fn line_spans_new() -> LineSpans {\n'
        if btext.count(ls_old) != 1:
            raise ValueError('search-work: need one line_spans_new probe site in bytefind.lu')
        bpath.write_text(btext.replace(ls_old, ls_old + '    eprint("spans_new")\n', 1), encoding='utf-8')
        walk_exe = tmp / 'walk-probe' / 'probe'
        subprocess.run([os.environ['WOLF'], 'build', '--deny-warnings', 'src/scent.lu', '-o', walk_exe],
                       cwd=tmp / 'walk-probe', check=True)
        tree = tmp / 'walk-tree'
        tree.mkdir()
        for i in range(100):
            (tree / f'f{i:03d}').write_bytes(b'needle line\n' if i % 4 == 0 else b'quiet line\n')
        for i in range(5):
            os.symlink(str(tree / f'f{i:03d}'), tree / f'link{i}')
        out_file = tmp / 'walk-out'
        with out_file.open('wb') as out_fh:
            wrun = subprocess.run([walk_exe, '-rn', 'needle', str(tree)],
                                  env=dict(os.environ, LC_ALL='C'),
                                  stdin=subprocess.DEVNULL, stdout=out_fh, stderr=subprocess.PIPE)
        if wrun.returncode != 0:
            raise ValueError(('walk-recursive-syscalls', wrun.returncode, wrun.stderr[:200]))
        lstats = wrun.stderr.count(b'lstat\n')
        out_fstats = wrun.stderr.count(b'out_fstat\n')
        spans_new = wrun.stderr.count(b'spans_new\n')
        visit_regions = wrun.stderr.count(b'visit_region\n')
        ok = lstats <= 1 and out_fstats <= 1 and spans_new <= 1
        failed += not ok
        print(f'{"PASS" if ok else "FAIL"} walk-recursive-syscalls lstats={lstats} (max 1) '
              f'out_fstats={out_fstats} (max 1) spans_new={spans_new} (max 1)', flush=True)
        ok = visit_regions <= 20
        failed += not ok
        print(f'{"PASS" if ok else "FAIL"} walk-visit-batch visit_regions={visit_regions} (max 20)', flush=True)

        # Many root regular file operands under -c must batch regions (32 files/batch)
        # and route regular files directly via fs_is_file instead of per-file visit/lstat.
        root_files = [str(tree / f'f{i:03d}') for i in range(100)]
        rb_run = subprocess.run([walk_exe, '-c', 'needle', *root_files],
                                env=dict(os.environ, LC_ALL='C'),
                                stdin=subprocess.DEVNULL, capture_output=True)
        if rb_run.returncode != 0:
            raise ValueError(('walk-root-files-batch', rb_run.returncode, rb_run.stderr[:200]))
        rb_lstats = rb_run.stderr.count(b'lstat\n')
        rb_regions = rb_run.stderr.count(b'run_region\n')
        ok = rb_lstats == 0 and rb_regions <= 4
        failed += not ok
        print(f'{"PASS" if ok else "FAIL"} walk-root-files-batch lstats={rb_lstats} (max 0) '
              f'regions={rb_regions} (max 4)', flush=True)

        # Regex prefilter -c ('ne+dle [0-9]{3} in') and 512..2047 B count scans with
        # common rare-byte literals must use 3-way 2-byte shifts2 instead of looping
        # through find_plan per hit.
        pf_src = tmp / 'pf-probe' / 'src'
        shutil.copytree(ROOT / 'src', pf_src)
        pf_bpath = pf_src / 'bytefind/bytefind.lu'
        pf_btext = pf_bpath.read_text(encoding='utf-8')
        fp_old = 'pub fn find_plan(\n'
        if pf_btext.count(fp_old) != 1:
            raise ValueError('search-work: need one find_plan probe site in bytefind.lu')
        idx_brace = pf_btext.index(') -> int {\n', pf_btext.index(fp_old)) + len(') -> int {\n')
        pf_bpath.write_text(pf_btext[:idx_brace] + '    eprint("find_plan")\n' + pf_btext[idx_brace:], encoding='utf-8')
        pf_exe = tmp / 'pf-probe' / 'probe'
        subprocess.run([os.environ['WOLF'], 'build', '--deny-warnings', 'src/scent.lu', '-o', pf_exe],
                       cwd=tmp / 'pf-probe', check=True)
        regex_path = tmp / 'regex-pf'
        regex_path.write_bytes(text('here is a needle 123 in a quiet haystack'))
        small_path = tmp / 'small-1k'
        small_path.write_bytes(b'alpha beta delta gamma line\n' * 40)
        for name, args, target in [
                ('regex-prefilter-3way', ['-c', '-E', 'ne+dle [0-9]{3} in'], regex_path),
                ('small-count-shifts2', ['-c', 'needle'], small_path)]:
            runs = {}
            for engine in ('auto', 'vm'):
                env = dict(os.environ, LC_ALL='C', SCENT_MATCH_ENGINE=engine)
                runs[engine] = subprocess.run([pf_exe, *args, target], env=env,
                                              stdin=subprocess.DEVNULL, capture_output=True)
                if runs[engine].returncode not in (0, 1):
                    raise ValueError((name, engine, runs[engine].returncode, runs[engine].stderr[:200]))
            if runs['auto'].returncode != runs['vm'].returncode or runs['auto'].stdout != runs['vm'].stdout:
                raise ValueError(f'search-work: {name} auto vs vm stdout differ')
            fp_calls = runs['auto'].stderr.count(b'find_plan\n')
            ok = fp_calls == 0
            failed += not ok
            print(f'{"PASS" if ok else "FAIL"} {name} find_plan={fp_calls} (max 0)', flush=True)

        # Exact-literal -o must emit matched spans directly from the chunk search
        # instead of re-searching every whole line a second time via matcher.next_span.
        span_src = tmp / 'span-probe' / 'src'
        shutil.copytree(ROOT / 'src', span_src)
        mpath = span_src / 'matcher/matcher.lu'
        mtext = mpath.read_text(encoding='utf-8')
        span_site = '    if compiled.syntax == "F" {\n        let s = fixed.next_span('
        if mtext.count(span_site) != 1:
            raise ValueError('search-work: need one next_span probe site in matcher.lu')
        mpath.write_text(mtext.replace(span_site, '    eprint("span")\n' + span_site), encoding='utf-8')
        span_exe = tmp / 'span-probe' / 'probe'
        subprocess.run([os.environ['WOLF'], 'build', '--deny-warnings', 'src/scent.lu', '-o', span_exe],
                       cwd=tmp / 'span-probe', check=True)
        for name, locale, args in [
                ('dense-only-exact', 'C', ['-o', 'needle']),
                ('dense-only-utf8-icase', 'C.UTF-8', ['-i', '-o', 'nEEdle'])]:
            runs = {}
            for engine in ('auto', 'vm'):
                env = dict(os.environ, LC_ALL=locale, SCENT_MATCH_ENGINE=engine)
                runs[engine] = subprocess.run([span_exe, *args, dense_path], env=env, stdin=subprocess.DEVNULL, capture_output=True)
                if runs[engine].returncode != 0:
                    raise ValueError((name, engine, runs[engine].returncode, runs[engine].stderr[:200]))
            if runs['auto'].stdout != runs['vm'].stdout:
                raise ValueError(f'search-work: {name} engines print different bytes for {args}')
            spans, limit = runs['auto'].stderr.count(b'span\n'), (READS + 2) * 2
            ok = spans <= limit
            failed += not ok
            print(f'{"PASS" if ok else "FAIL"} search-{name} next-spans={spans} at-most={limit}', flush=True)

        # 4 KiB bijective 2-byte shift table: non-letter bigrams like ",%" must not
        # hash-collide with letter bigram "le" in "needle" and trigger match_at checks.
        col_src = tmp / 'col-probe' / 'src'
        shutil.copytree(ROOT / 'src', col_src)
        col_bpath = col_src / 'bytefind/bytefind.lu'
        col_btext = col_bpath.read_text(encoding='utf-8')
        ma_old = 'pub fn match_at(buf: List[byte], at: int, plan: LiteralPlan) -> bool {\n'
        if col_btext.count(ma_old) != 1:
            raise ValueError('search-work: need one match_at probe site in bytefind.lu')
        col_btext = col_btext.replace(ma_old, ma_old + '    eprint("match_at")\n', 1)
        aa_old = '    while i + 8 <= n {\n'
        if col_btext.count(aa_old) != 1:
            raise ValueError('search-work: need one all_ascii tail probe site in bytefind.lu')
        col_btext = col_btext.replace(aa_old, aa_old + '        eprint("ascii_tail")\n', 1)
        col_bpath.write_text(col_btext, encoding='utf-8')
        col_fpath = col_src / 'fixed/fixed.lu'
        col_ftext = col_fpath.read_text(encoding='utf-8')
        kmp_old = 'var fail = List[int]()\n'
        if col_ftext.count(kmp_old) != 1:
            raise ValueError('search-work: need one KMP fail probe site in fixed.lu')
        col_fpath.write_text(col_ftext.replace(kmp_old, 'eprint("kmp_fail")\n        ' + kmp_old, 1), encoding='utf-8')
        col_rpath = col_src / 'reader/reader.lu'
        col_rtext = col_rpath.read_text(encoding='utf-8')
        st_old = '    region storage {\n'
        if col_rtext.count(st_old) != 1:
            raise ValueError('search-work: need one storage region probe site in reader.lu')
        col_rpath.write_text(col_rtext.replace(st_old, '    eprint("storage_region")\n' + st_old, 1), encoding='utf-8')
        col_exe = tmp / 'col-probe' / 'probe'
        subprocess.run([os.environ['WOLF'], 'build', '--deny-warnings', 'src/scent.lu', '-o', col_exe],
                       cwd=tmp / 'col-probe', check=True)
        col_path = tmp / 'bigram-collision'
        col_path.write_bytes(b'dd,%,%,%,%,%,%,%,%,%,%,%,%,%,%,%\n' * 3000)
        for name, args in [
                ('shifts2-bigram-exact', ['-c', 'needle']),
                ('shifts2-bigram-icase', ['-c', '-i', 'needle'])]:
            runs = {}
            for engine in ('auto', 'vm'):
                env = dict(os.environ, LC_ALL='C', SCENT_MATCH_ENGINE=engine)
                runs[engine] = subprocess.run([col_exe, *args, col_path], env=env,
                                              stdin=subprocess.DEVNULL, capture_output=True)
                if runs[engine].returncode not in (0, 1):
                    raise ValueError((name, engine, runs[engine].returncode, runs[engine].stderr[:200]))
            if runs['auto'].returncode != runs['vm'].returncode or runs['auto'].stdout != runs['vm'].stdout:
                raise ValueError(f'search-work: {name} auto vs vm stdout differ')
            ma_calls = runs['auto'].stderr.count(b'match_at\n')
            ok = ma_calls == 0
            failed += not ok
            print(f'{"PASS" if ok else "FAIL"} {name} match_at={ma_calls} (max 0)', flush=True)

        # Lazy KMP failure tables: -F -c -f patterns1000 handled by chunk scan must not
        # eagerly allocate 1,000 KMP failure tables at compile time.
        kmp_run = subprocess.run([col_exe, '-F', '-c', '-f', str(pats1000_path), dense_path],
                                 env=dict(os.environ, LC_ALL='C', SCENT_MATCH_ENGINE='auto'),
                                 stdin=subprocess.DEVNULL, capture_output=True)
        if kmp_run.returncode != 0:
            raise ValueError(('lazy-kmp-tables', kmp_run.returncode, kmp_run.stderr[:200]))
        kmp_fails = kmp_run.stderr.count(b'kmp_fail\n')
        ok = kmp_fails == 0
        failed += not ok
        print(f'{"PASS" if ok else "FAIL"} lazy-kmp-tables kmp_fails={kmp_fails} (max 0)', flush=True)

        # Small-file -c path: <=4 KiB non-binary regular files whose follow-up read
        # observes EOF must finish without entering the full streaming storage region.
        small_dir = tmp / 'small-c-files'
        small_dir.mkdir()
        small_files = []
        for i in range(100):
            p = small_dir / f's{i:03d}'
            p.write_bytes((b'alpha beta gamma delta\n' * 40) + (b'needle here\n' if i % 3 == 0 else b''))
            small_files.append(str(p))
        sc_run = subprocess.run([col_exe, '-c', 'needle', *small_files],
                                env=dict(os.environ, LC_ALL='C', SCENT_MATCH_ENGINE='auto'),
                                stdin=subprocess.DEVNULL, capture_output=True)
        sc_vm = subprocess.run([col_exe, '-c', 'needle', *small_files],
                               env=dict(os.environ, LC_ALL='C', SCENT_MATCH_ENGINE='vm'),
                               stdin=subprocess.DEVNULL, capture_output=True)
        if sc_run.returncode != 0 or sc_run.stdout != sc_vm.stdout:
            raise ValueError(('small-file-count-fast', sc_run.returncode, sc_run.stderr[:200]))
        st_regs = sc_run.stderr.count(b'storage_region\n')
        ok = st_regs == 0
        failed += not ok
        print(f'{"PASS" if ok else "FAIL"} small-file-count-fast storage_regions={st_regs} (max 0)', flush=True)

        # Small-file print path + 512..2560 B ASCII slabs: <=4 KiB UTF-8 regular files
        # under -rn with an exact literal must observe EOF and emit lines without
        # entering the streaming storage region or falling back to scalar all_ascii.
        small_print_dir = tmp / 'small-print-files'
        small_print_dir.mkdir()
        for i in range(100):
            p = small_print_dir / f'p{i:03d}'
            p.write_bytes((b'alpha beta gamma delta\n' * 100) + (b'needle here\n' if i % 3 == 0 else b''))
        sp_run = subprocess.run([col_exe, '-rn', 'needle', str(small_print_dir)],
                                env=dict(os.environ, LC_ALL='C.UTF-8', SCENT_MATCH_ENGINE='auto'),
                                stdin=subprocess.DEVNULL, capture_output=True)
        sp_vm = subprocess.run([col_exe, '-rn', 'needle', str(small_print_dir)],
                               env=dict(os.environ, LC_ALL='C.UTF-8', SCENT_MATCH_ENGINE='vm'),
                               stdin=subprocess.DEVNULL, capture_output=True)
        if sp_run.returncode != 0 or sp_run.stdout != sp_vm.stdout:
            raise ValueError(('small-file-print-fast', sp_run.returncode, sp_run.stderr[:200]))
        sp_regs = sp_run.stderr.count(b'storage_region\n')
        sp_tail = sp_run.stderr.count(b'ascii_tail\n')
        ok = sp_regs == 0 and sp_tail <= 100
        failed += not ok
        print(f'{"PASS" if ok else "FAIL"} small-file-print-fast storage_regions={sp_regs} (max 0) '
              f'ascii_tail={sp_tail} (max 100)', flush=True)
    return int(failed != 0)


if __name__ == '__main__':
    sys.exit(main())

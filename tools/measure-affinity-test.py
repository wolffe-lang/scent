#!/usr/bin/env python3
"""The joined gate and hosted measurement wrapper both pin the memory leaf."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent


def main():
    with tempfile.TemporaryDirectory(prefix='measure-gate-') as scratch:
        base = Path(scratch)
        tools = base / 'tools'
        bin_dir = base / 'bin'
        tools.mkdir()
        bin_dir.mkdir()
        for name in ('gate', 'measure'):
            shutil.copy2(ROOT / 'tools' / name, tools / name)
        # Unrelated gate leaves exit successfully without running anything. Only
        # the memory call records the taskset arguments that actually reach it.
        for name in ('in-container', 'check-ctype-regen', 'check-fmt', 'build', 'check-test',
                     'oracle-select-test', 'oracle-replay-test', 'oracle', 're-ci', 'mkscent', 'speed-ci'):
            path = tools / name
            path.write_text('#!/bin/sh\nexit 0\n')
            path.chmod(0o755)
        taskset = bin_dir / 'taskset'
        taskset.write_text('#!/bin/sh\n[ "$1" = -c ] || exit 2\nexport PINNED_CPUS="$2"\nshift 2\nexec "$@"\n')
        taskset.chmod(0o755)
        python = bin_dir / 'python3'
        python.write_text(f'#!{sys.executable}\n' + '''import json,os,sys
if sys.argv[1:3] in (['-I','tools/measure.py'], ['-I',os.getcwd()+'/tools/measure.py']):
    print(json.dumps([os.environ.get('PINNED_CPUS'), *sys.argv[3:]]))
''')
        python.chmod(0o755)
        env = dict(os.environ, PATH=str(bin_dir) + ':' + os.defpath, SCENT_IN_CONTAINER='1',
                   HOME=str(base), SHELL='/bin/sh')
        env.pop('PINNED_CPUS', None)
        env.pop('SCENT_CPUS', None)
        bad = []
        for cpus in ('0-3', '6-9'):
            run_env = env if cpus == '0-3' else dict(env, SCENT_CPUS=cpus)
            for name, args in [('gate', []), ('measure', ['--memory-only', '--output', 'sample.json'])]:
                r = subprocess.run([str(tools / name), *args], env=run_env, capture_output=True, text=True)
                trace = [json.loads(line) for line in r.stdout.splitlines() if line.startswith('[')]
                if r.returncode or r.stderr or trace != [[cpus, *(args or ['--memory-only'])]]:
                    bad.append((name, cpus, r.returncode, trace, r.stderr))
        for failure in bad:
            print('FAIL measure-memory-affinity:', *failure)
        if not bad:
            print('PASS measure-memory-affinity: joined and hosted leaves use the assigned four cores')
        return int(bool(bad))


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""ph work prints the first 30, with 200 pieces, 8 repositories and a long log, and nothing that makes it slow is there: how often git begins is counted, and whether a python3 that
is only a script of a manager of versions is waited for. Whether it got slower is judged by make slower, which plays this with two commits on the same Mac. Here it is red only
if its best of 7 takes longer than 2 s."""
import json, os, shutil, subprocess, sys, time
import hand
OF = os.environ.get('FLOOR_OF') or hand.ROOT   # slower.py plays this with the program of another commit
D = hand.TMP / 'soon'; shutil.rmtree(D, ignore_errors=True); P = D / 'ph'; W = P / 'phantom/work'; (W / 'shop').mkdir(parents=True); (P / 'phantom/board').mkdir(); bad = []; now = time.time()
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
def script(name, text): f = D / name; f.parent.mkdir(parents=True, exist_ok=True); f.write_text('#!/bin/sh\n' + text + '\n'); f.chmod(0o755); return f
real = shutil.which('git'); git = lambda r, *a: subprocess.run([real, '-C', str(r), '-c', 'user.name=a', '-c', 'user.email=a@b.c', *a], check=True, capture_output=True)
repos = [D / f'repo{n}' for n in range(8)]
for r in repos:
    r.mkdir(); git(r, 'init', '-q', '-b', 'main'); git(r, 'commit', '-q', '--allow-empty', '-m', f'one of {r.name}'); git(r, 'checkout', '-q', '-b', 'merged'); git(r, 'commit', '-q', '--allow-empty', '-m', 'two'); git(r, 'checkout', '-q', 'main')
    git(r, 'merge', '-q', '--no-ff', '-m', 'three', 'merged'); git(r, 'branch', 'nothing'); git(r, 'checkout', '-q', '-b', 'ahead'); git(r, 'commit', '-q', '--allow-empty', '-m', 'four'); git(r, 'checkout', '-q', 'main')
signs = 'abcdefghjkmnpqrstuvwxyz'; ids = [f'{signs[n // 23]}{signs[n % 23]}{n % 8 + 2}' for n in range(200)]; names = ('ahead', 'merged', 'nothing')
for n, i in enumerate(ids): (W / 'shop' / f'{i}.md').write_text(f"id: {i}\ntitle: Lamp {n}\nsession: s{n % 20}\nbranch: {repos[n % 8]} {names[n % 3]}\nsteps: V\nends: it hangs\nyes: yes\nyes at: 2026-12-28 09:00\nsource: card a2b\nstarted: 2026-12-28 09:00\n\n## Pieces, each with its check\n\n## Reports\n\n- 2026-12-28 09:00 given: to s{n % 20}\n")
(W / 'priority.md').write_text(''.join(f'{n}. {i} Lamp {n - 1} #shop\n' for n, i in enumerate(ids, 1)))
(P / 'log.jsonl').write_text(''.join(json.dumps({'pane': f's{n % 20}', 'state': 'done' if n % 2 else 'working', 't': int((now - 7200 - (100000 - n) / 10) * 1000), 'kind': 'a made-up line of the length that a line has'}) + '\n' for n in range(100000)))
ls = D / 'ls.json'; ls.write_text(json.dumps([{'pane': f's{n}', 'state': 'done', 'about': ''} for n in range(20)])); ph = script('ph-stand-in', f'[ "$1" = ls ] && cat {ls}')
(P / 'phantom/board/.shown.txt').write_text(f"program 7 at {subprocess.run([real, '-C', str(repos[0]), 'rev-parse', 'main~1'], capture_output=True, text=True).stdout.strip()} of 0.1.0\n")   # what runs here is a commit behind
counted = D / 'git-began'; script('bin/git', f'echo x >> {counted}\nexec {real} "$@"'); waited = D / 'waited'; script('shims/python3', f'echo x >> {waited}\nsleep 1\nexec {sys.executable} "$@"')
e = {**{k: v for k, v in os.environ.items() if not k.startswith(('PH_', 'WORK_', 'BOARD_'))}, 'PH_DIR': str(P), 'PH_BIN': str(ph), 'WORK_BOARD': str(P / 'phantom/board'), 'PH_PANE': 'phantom'}
def run(*first):
    s = time.time(); r = subprocess.run([f'{OF}/bin/work'], capture_output=True, text=True, env={**e, 'PATH': ':'.join([*map(str, first), e['PATH']])}); return time.time() - s, r
_, r = run(D / 'bin'); lines = r.stdout.splitlines(); began = len(counted.read_text().split()) if counted.exists() else 0
ok('it prints the first 30, and how many there are', len(lines) == 31 and '30 of 200' in lines[-1], r.stdout[-300:] + r.stderr[-300:])
ok('each has what git says: not merged, merged, and a branch without work of its own', ' aa2 ' in lines[0] and all(any(x in l for l in lines) for x in ('Waits for a merge, ahead of repo0', 'Running s1, its proof is still to come', 'Stopped, s2 rests for 2 h')), lines[:3])
ok('git begins 4 times for each repository, once more where something of it runs here and once for each of its 2 branches in main, and twice to ask which pages it keeps', began == 37, began)
if any(os.access(p, os.X_OK) for p in ('/opt/homebrew/bin/python3', '/usr/local/bin/python3', '/usr/bin/python3')): _, r = run(D / 'shims'); ok('a script in front of python3 is not waited for', r.returncode == 0 and not waited.exists(), r.stderr[-300:])
took = sorted(run()[0] for _ in range(7)); print('      ' + ' '.join(f'{t * 1000:.0f}' for t in took) + ' ms'); ok('and it does not hang', took[0] < 2, took[0])
if hand.TIMES: print(f'ok   ph work prints the list: {took[0] * 1000:.0f} ms')
print('failed:', ', '.join(bad) if bad else 'none'); sys.exit(bool(bad))

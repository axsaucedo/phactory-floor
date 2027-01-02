#!/usr/bin/env python3
"""The folder of the cards gets the name floor at a start of the Floor: no file of it is changed, the old name leads there, and who writes at that moment loses nothing.
The program of the Floor is a stand-in that says which folder it was given. With a folder as its argument a copy of that one is moved, and only counts are said."""
import json, fcntl, hashlib, os, shutil, subprocess, sys, time
import hand
D = hand.TMP / 'moved'; shutil.rmtree(D, ignore_errors=True); D.mkdir(parents=True); bad = []
says = D / 'program'; says.write_text('#!/bin/sh\necho "$BOARD_DIR"\n'); says.chmod(0o755)
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
def home(name, folder=None):
    p = D / name / 'phantom'; p.mkdir(parents=True)
    if folder: subprocess.run(['cp', '-cRp', str(folder), str(p / 'board')], check=True)
    else: subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(p / 'board')], check=True)
    return p
def env(p): e = hand.env(p, {'PH_DIR': str(p.parent), 'BOARD_BIN': str(says)}); e.pop('BOARD_DIR'); e.pop('WORK_BOARD', None); return e
def board(p, *a, **k): return subprocess.run([str(hand.BOARD), *a], env=env(p), capture_output=True, text=True, stdin=subprocess.DEVNULL, **k)
def all_of(d):
    """Each file as it is: its place, number, time, rights and bytes. The lock is empty and opened anew by each command."""
    return {str(f.relative_to(d)): (s.st_ino, s.st_mtime_ns, s.st_mode, hashlib.sha256(f.read_bytes()).hexdigest()) for f in d.rglob('*') if f.is_file() and f.name != '.lock' for s in [f.stat()]}

p = home('one', sys.argv[1] if len(sys.argv) > 1 else None); old, new = p / 'board', p / 'floor'; shop = len(sys.argv) < 2
if shop: (old / 'asks').mkdir(exist_ok=True); (old / 'asks/shop.md').write_text('The lamp goes out.\n')
ls = board(p, 'ls'); ok('before that start a command goes on in the old folder', ls.returncode == 0 and old.is_dir() and not old.is_symlink() and not new.exists(), ls.stderr if shop else '')
was = all_of(old); r = board(p); ok('the Floor starts with the new folder', r.stdout.strip() == str(new), r.stderr); now = all_of(new)
ok(f'all {len(was)} files are there as they were, and none more', was and was == now, sorted(set(was) ^ set(now))[:5] if shop else len(set(was) ^ set(now)))
ok('the old name is a link to the new one', old.is_symlink() and os.readlink(old) == 'floor' and sorted(x.name for x in p.iterdir()) == ['board', 'floor'], sorted(x.name for x in p.iterdir()))
ok('the order and all cards read the same', board(p, 'ls').stdout == ls.stdout and ls.stdout.strip() != ''); r = board(p); ok('a second start changes nothing', r.stdout.strip() == str(new) and all_of(new).keys() == was.keys() and old.is_symlink(), r.stderr)
(old / 'asks').mkdir(exist_ok=True); (old / 'asks/by-the-old-path.md').write_text('x'); ok('what is written by the old path is in the new folder', (new / 'asks/by-the-old-path.md').read_text() == 'x')
if shop:
    (p / 'work').mkdir(); (p / 'work/a9a.md').write_text('id: a9a\ntitle: The lamp\n\n## Pieces, each with its check\n\n## Reports\n'); (new / 'lamp.json').write_text(json.dumps({'id': 'lamp', 'short': 'c9c', 'title': 'A lamp?', 'state': 'open', 'holds': False, 'work': 'a9a'})); old.rename(p / 'away')
    w = subprocess.run([*hand.WORK, 'ls', '--json'], env=env(p), capture_output=True, text=True); ok('ph work reads the new folder, and its pages stay where they were', w.returncode == 0 and [(r['id'], r['by']) for r in json.loads(w.stdout)] == [('a9a', 'card c9c')], w.stdout + w.stderr); (p / 'away').rename(old); (new / 'lamp.json').unlink()
old.unlink(); board(p); ok('after a power cut between the two steps the next start makes the link', old.is_symlink() and all_of(new).keys() >= was.keys())
p = home('shut'); (p / 'board/.lock').unlink(missing_ok=True); (p / 'board/.lock').mkdir()
try: r = board(p, timeout=10); ok('where the lock cannot be opened it says so and ends', r.returncode != 0 and '.lock' in r.stderr, r.stdout + r.stderr)
except subprocess.TimeoutExpired: ok('where the lock cannot be opened it says so and ends', False, 'it ran in a circle')
if shop:
    # Somebody writes while the Floor starts, and somebody else waits behind them with the old path in hand.
    p = home('busy'); old, new = p / 'board', p / 'floor'; lock = open(old / '.lock', 'w'); fcntl.flock(lock, fcntl.LOCK_EX)
    add = subprocess.Popen([str(hand.BOARD), 'add', 'late', '--project', 'shop', '--title', 'May the late lamp stay?', '--kind', 'decision', '--guess', '0', '--place', '1', '--summary', 'It is late. A yes costs nothing, a no costs an hour.', '--yes', 'It stays.', '--no', 'It goes.'], env=env(p), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    time.sleep(1); starts = [subprocess.Popen([str(hand.BOARD)], env=env(p), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for _ in range(3)]; time.sleep(1)
    ok('while somebody writes the folder is not moved', old.is_dir() and not old.is_symlink() and all(s.poll() is None for s in starts)); (old / 'half.txt').write_text('whole'); lock.close()
    said = [s.communicate(timeout=30)[0].strip() for s in starts]; ok('then it is, and each of 3 Floors that start at once has the new folder', said == [str(new)] * 3, said); said = add.communicate(timeout=30)[0]; ok('and both that were written are in it', add.returncode == 0 and (new / 'late.json').exists() and (new / 'half.txt').read_text() == 'whole' and old.is_symlink(), said)
    p = home('both'); shutil.copytree(p / 'board', p / 'floor'); was = all_of(p); r = board(p); ok('where both are there nothing is moved, and it says so', r.returncode != 0 and 'both there' in r.stderr and all_of(p) == was, r.stdout + r.stderr)
    p = home('between'); (p / 'board').rename(p / 'floor'); e = {**env(p), 'BOARD_DIR': str(p / 'board')}; r = subprocess.run([str(hand.BOARD), 'ls'], env=e, capture_output=True, text=True, stdin=subprocess.DEVNULL); ok('a command with the old path between the two steps makes no new folder, and says that it did nothing', r.returncode != 0 and not (p / 'board').exists(), r.stdout + r.stderr)
    p = D / 'none/phantom'; p.mkdir(parents=True); r = board(p, 'ls'); ok('where there is none a new one is made', r.returncode == 0 and [x.name for x in p.iterdir()] == ['floor'], r.stderr)
shutil.rmtree(D); print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

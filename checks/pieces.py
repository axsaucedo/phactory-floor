#!/usr/bin/env python3
"""The new ph work, played through with made-up pieces: the files, the order, a list that was changed by hand, the end, and the clean-up against a GitHub that is
a bare repository beside it."""
import datetime, json, os, re, shutil, subprocess, sys
import hand
bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
D = hand.TMP / 'pieces'; shutil.rmtree(D, ignore_errors=True); P = D / 'ph/phantom'; W, B = P / 'work', P / 'board'; B.mkdir(parents=True); L = W / 'priority.md'; ls = D / 'ls.json'; ls.write_text('[]')
ph = D / 'ph-stand-in'; ph.write_text(f'#!/bin/sh\ncat {ls}\n'); ph.chmod(0o755); env = {**{k: v for k, v in os.environ.items() if not k.startswith(('PH_', 'BOARD'))}, 'PH_DIR': str(D / 'ph'), 'PH_BIN': str(ph)}
def work(*a, by='phantom'): return subprocess.run([sys.executable, str(hand.ROOT / 'pieces.py'), *map(str, a)], capture_output=True, text=True, env={**env, 'PH_PANE': by})
def refused(what, r, word): ok(f'refused: {what}', r.returncode == 1 and word in r.stderr and 'Traceback' not in r.stderr, (r.returncode, r.stdout, r.stderr))
def add(*a): r = work('add', *a); return r.stdout[:3] if r.returncode == 0 else sys.exit(f'FAIL add: {r.stderr}')
def lines(): return re.findall(r'^(\d+)\. (\S{3}) ', L.read_text(), re.M)
def card(id, short, state='open', **more): (B / f'{id}.json').write_text(json.dumps({'id': id, 'short': short, 'project': 'shop', 'title': 'A sign?', 'asked': 1, 'state': state, 'holds': False, **more}))
# ---- the files and the order
ok('an empty list says what to do', 'Tell the phantom' in work().stdout, work()); refused('a workstream that nobody made', work('add', 'The sign', 'shop'), 'no workstream'); (W / 'shop').mkdir(); (W / 'yard').mkdir()
A = add('The sign  over\nthe door', 'shop'); C = add('The gate', '#yard'); F = add('The lamp', 'shop', '--at', '1'); ok('add makes the file and the line, at the end or at its place', [i for _, i in lines()] == [F, A, C] and (W / f'yard/{C}.md').exists() and f'2. {A} The sign over the door #shop\n' in L.read_text(), L.read_text())
refused('a place that is none', work('move', A, '0'), 'a place is'); refused('a move by a session', work('move', A, '1', by='shop'), 'only the phantom'); work('move', C, 1); ok('a move, and the others close up', lines() == [('1', C), ('2', F), ('3', A)], lines())
L.write_text(L.read_text().replace(f'3. {A}', f'- {A}').replace(f'1. {C} The gate #yard\n', '') + f'{C} the old gate #shop\n'); (W / f'shop/{F}.md').rename(W / f'yard/{F}.md'); work()
ok('lines that were moved by hand keep their order, and numbers, titles and tags are put right', lines() == [('1', F), ('2', A), ('3', C)] and f'1. {F} The lamp #yard\n' in L.read_text() and '3. ' + C + ' The gate #yard\n' in L.read_text(), L.read_text())
was = L.read_text(); L.write_text(was + 'ask about the paint\n'); refused('a line that names no piece, and nothing is written over it', work('move', C, 1), 'ask about the paint'); ok('it is still there', 'ask about the paint' in L.read_text()); L.write_text(was.replace(f'2. {A} The sign over the door #shop\n', '')); work(); ok('a piece that lost its line comes back at the end', lines()[-1][1] == A, lines())
more = [add(f'Shelf {n}', 'shop') for n in range(59)]; top = L.read_text().split('## '); ok('30 curated, 30 rough, the rest piled', [len(re.findall(r'^\d+\. ', t, re.M)) for t in top] == [0, 30, 30, 2] and [t.split('\n')[0] for t in top[1:]] == ['Curated', 'Rough', 'Piled'], top)
N = add('The bell', 'yard', '--at', 5); T = L.read_text(); ok('what comes in at 5 pushes 30 under the next heading', lines()[4][1] == N and lines()[30][1] == more[26] and f'## Rough\n\n31. {more[26]} ' in T, T); ok('ph work prints 30, all prints all, a tag its own', [work(*a).stdout.count('#') for a in ([], ['all'], ['yard'])] == [30, 63, 3], work('yard').stdout)
(W / f'yard/{A}.md').write_text('id: x\n'); refused('the same ID in 2 folders', work(), 'twice'); (W / f'yard/{A}.md').unlink()
# ---- where it stands
def field(id, text): f = next(W.glob(f'*/{id}.md')); f.write_text(f.read_text().replace('\n\n', f'\n{text}\n\n', 1))
def stands(id): return next(l.split(' · ')[1] for l in work('all').stdout.split('\n') if f' {id} ' in l)
ok('without a yes it needs a card', stands(A) == 'needs a card', stands(A)); card('sign', 'a2b', work=A); ok('with an open one it waits', stands(A) == 'waits for you, card a2b', stands(A)); field(A, 'yes: hang it\nsession: smith')
ls.write_text(json.dumps([{'pane': 'smith', 'state': 'working', 'about': ''}])); ok('its session works on it, and the card is still named', stands(A) == 'at work, smith, card a2b', stands(A)); field(C, 'yes: paint it\nsession: smith'); ok('a session with 2 pieces that names none: unknown', stands(C).startswith('unknown'), stands(C))
ls.write_text(json.dumps([{'pane': 'smith', 'state': 'working', 'about': f'{C}: the paint'}])); card('sign', 'a2b', 'done', work=A); ok('it names one', stands(C) == 'at work, smith' and stands(A) == 'ready, smith is at another piece', (stands(C), stands(A))); field(N, f'after: {C}'); ok('one that comes after another', stands(N) == f'after {C}', stands(N))
# ---- the end
G = D / 'repo'; G.mkdir(); git = lambda *a, at=G: subprocess.run(['git', '-C', str(at), '-c', 'user.name=a', '-c', 'user.email=a@b.c', *a], capture_output=True, text=True).stdout.strip(); git('init', '-q', '-b', 'main'); git('commit', '-q', '--allow-empty', '-m', 'a'); good = git('rev-parse', 'HEAD'); git('checkout', '-q', '-b', 'side'); git('commit', '-q', '--allow-empty', '-m', 'b'); side = git('rev-parse', 'HEAD')
refused('a commit that is not in main', work('end', A, f'commit {G} {side}', 'phantom'), 'not in main'); refused('no proof', work('end', A, 'it hangs', 'phantom'), 'a proof is'); refused('its own session looked at it', work('end', A, f'commit {G} {good}', 'smith'), 'not the session'); f = W / f'shop/{A}.md'; f.write_text(f.read_text() + '- [ ] it holds 5 kg\n'); refused('an open check', work('end', A, f'commit {G} {good}', 'phantom'), '5 kg'); f.write_text(f.read_text().replace('[ ]', '[x]'))
today = datetime.datetime.now(datetime.timezone.utc).date(); r = work('end', A, f'commit {G} {good}', 'phantom'); d = W / 'done' / str(today) / f'{A}.md'; ok('an end moves the file to its day, with the proof, and takes the line out', r.returncode == 0 and d.exists() and not f.exists() and all(x in d.read_text() for x in ('workstream: shop', f'proof: commit {G} {good}', 'seen by: phantom', 'it holds 5 kg')) and A not in L.read_text(), (r, d))
r = work('end', C, 'no: the gate stays', 'phantom'); ok('a no is an end too', r.returncode == 0 and stands(N) != f'after {C}', r)
# ---- the clean-up
far = D / 'github.git'; subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(far)]); git('init', '-q', '-b', 'main', at=P); git('remote', 'add', 'origin', str(far), at=P)
def day(ago): d = W / 'done' / str(today - datetime.timedelta(days=ago)); d.mkdir(); return d
old, week = day(9), day(7); (W / f'done/{today}/{A}.md').rename(old / f'{A}.md'); (week / 'z9z.md').write_text('id: z9z\ntitle: Young\n'); git('add', '-A', at=P); git('commit', '-qm', 'a', at=P)
r = work('clean'); ok('nothing goes while GitHub has nothing', (old / f'{A}.md').exists() and r.returncode == 1, r); git('push', '-q', 'origin', 'main', at=P); (old / f'{A}.md').write_text((old / f'{A}.md').read_text() + 'one more word\n'); r = work('clean'); ok('nor while a file differs from the one there', (old / f'{A}.md').exists() and 'stays' in r.stderr, r)
(old / 'note.txt').write_text('mine'); git('add', '-A', at=P); git('commit', '-qm', 'b', at=P); r = work('clean'); ok('nor by a commit that was not pushed', (old / 'note.txt').exists() and 'stays' in r.stderr, r); git('push', '-q', 'origin', 'main', at=P); r = work('clean')
y, w, _ = (today - datetime.timedelta(days=9)).isocalendar(); wk = W / f'done/{y}-w{w:02}.md'; ok('then the day goes, and its line stays', not old.exists() and week.exists() and wk.exists() and f'- {A} The sign over the door #shop' in wk.read_text() and 'hang it' in wk.read_text(), r)
sys.path.insert(0, str(hand.ROOT)); os.environ.update(PH_DIR=str(D / 'ph')); import pieces; ok('its ID stays given out', A in pieces.ended() and C in pieces.ended())
# ---- 2 at the same moment
two = [subprocess.Popen([sys.executable, str(hand.ROOT / 'pieces.py'), 'add', f'Nail {n}', 'yard'], env=env, stdout=subprocess.DEVNULL) for n in range(8)]; [p.wait() for p in two]; ok('8 at the same moment all get their line', L.read_text().count(' Nail ') == 8 and len({i for _, i in lines()}) == len(lines()) == len(list(W.glob('*/???.md'))), len(lines()))
print('failed: ' + ', '.join(bad) if bad else 'all passed'); sys.exit(bool(bad))

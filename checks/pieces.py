#!/usr/bin/env python3
"""The new ph work, played through with made-up pieces: the files, the order, a list that was changed by hand, the end, and the clean-up against a GitHub that is
a bare repository beside it."""
import datetime, fcntl, json, os, re, shutil, subprocess, sys, time
import hand
bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
D = hand.TMP / 'pieces'; shutil.rmtree(D, ignore_errors=True); P = D / 'ph/phantom'; W, B = P / 'work', P / 'board'; B.mkdir(parents=True); subprocess.run(['git', 'init', '-q', '-b', 'main', str(P)]); L = W / 'priority.md'; ls = D / 'ls.json'; ls.write_text('[]')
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
def free(*more):
    """An ID for what the check makes by itself: one that nothing has at this moment, since the program draws its own by chance."""
    sys.path.insert(0, str(hand.ROOT)); import store
    return store.a_new_one({json.loads(f.read_text()).get('short') for f in B.glob('*.json') if not f.name.endswith('.answer.json')} | store.ever(W) | {*more})
def field(id, text): f = next(W.glob(f'*/{id}.md')); f.write_text(f.read_text().replace('\n\n', f'\n{text}\n\n', 1))
def stands(id): return next(l.split(' · ')[1] for l in work('all').stdout.split('\n') if f' {id} ' in l)
a2b = free()
ok('without a yes it needs a card', stands(A) == 'needs a card', stands(A)); card('sign', a2b, work=A); ok('with an open one it waits', stands(A) == f'waits for you, card {a2b}', stands(A)); field(A, 'yes: hang it\nsession: smith')
ls.write_text(json.dumps([{'pane': 'smith', 'state': 'working', 'about': ''}])); ok('its session works on it, and the open card counts first', stands(A) == f'waits for you, card {a2b}', stands(A)); field(C, 'yes: paint it\nsession: smith'); ok('a session with 2 pieces that names none: unknown', stands(C).startswith('unknown'), stands(C))
ls.write_text(json.dumps([{'pane': 'smith', 'state': 'working', 'about': f'{C}: the paint'}])); card('sign', a2b, 'done', work=A); ok('it names one', stands(C) == 'at work, smith' and stands(A) == 'stands still, smith is at another piece', (stands(C), stands(A))); field(more[9], f'yes: later\nafter: {C}'); ok('one that comes after another', stands(more[9]) == f'after {C}', stands(more[9])); field(N, f'after: {C}'); ok('without a yes it still needs its card', stands(N) == 'needs a card', stands(N))
# ---- the end
G = D / 'repo'; G.mkdir(); git = lambda *a, at=G: subprocess.run(['git', '-C', str(at), '-c', 'user.name=a', '-c', 'user.email=a@b.c', *a], capture_output=True, text=True).stdout.strip(); git('init', '-q', '-b', 'main'); git('commit', '-q', '--allow-empty', '-m', 'a'); good = git('rev-parse', 'HEAD'); git('checkout', '-q', '-b', 'side'); git('commit', '-q', '--allow-empty', '-m', 'b'); side = git('rev-parse', 'HEAD')
refused('a commit that is not in main', work('end', A, f'commit {G} {side}', 'phantom'), 'not in main'); refused('no proof', work('end', A, 'it hangs', 'phantom'), 'a proof is'); refused('its own session looked at it', work('end', A, f'commit {G} {good}', 'smith'), 'not the session'); f = W / f'shop/{A}.md'; f.write_text(f.read_text() + '- [ ] it holds 5 kg\n'); refused('an open check', work('end', A, f'commit {G} {good}', 'phantom'), '5 kg'); f.write_text(f.read_text().replace('[ ]', '[x]'))
today = datetime.datetime.now(datetime.timezone.utc).date(); r = work('end', A, f'commit {G} {good}', 'phantom'); d = W / 'done' / str(today) / f'{A}.md'; ok('an end moves the file to its day, with the proof, and takes the line out', r.returncode == 0 and d.exists() and not f.exists() and all(x in d.read_text() for x in ('workstream: shop', f'proof: commit {G} {good}', 'seen by: phantom', 'it holds 5 kg')) and A not in L.read_text(), (r, d))
r = work('end', C, 'no: the gate stays', 'phantom'); ok('a no is an end too', r.returncode == 0 and stands(more[9]) == 'ready', r)
# ---- the clean-up
far = D / 'github.git'; subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(far)]); git('remote', 'add', 'origin', str(far), at=P)
def day(ago): d = W / 'done' / str(today - datetime.timedelta(days=ago)); d.mkdir(); return d
old, week = day(9), day(7); (W / f'done/{today}/{A}.md').rename(old / f'{A}.md'); (week / f'{(z9z := free())}.md').write_text(f'id: {z9z}\ntitle: Young\n'); git('add', '-A', at=P); git('commit', '-qm', 'a', at=P)
r = work('clean'); ok('nothing goes while GitHub has nothing', (old / f'{A}.md').exists() and r.returncode == 1, r); git('push', '-q', 'origin', 'main', at=P); (old / f'{A}.md').write_text((old / f'{A}.md').read_text() + 'one more word\n'); r = work('clean'); ok('nor while a file differs from the one there', (old / f'{A}.md').exists() and 'stays' in r.stderr, r)
(old / 'note.txt').write_text('mine'); git('add', '-A', at=P); git('commit', '-qm', 'b', at=P); r = work('clean'); ok('nor by a commit that was not pushed', (old / 'note.txt').exists() and 'stays' in r.stderr, r); git('push', '-q', 'origin', 'main', at=P); r = work('clean')
y, w, _ = (today - datetime.timedelta(days=9)).isocalendar(); wk = W / f'done/{y}-w{w:02}.md'; gone = not old.exists(); late = W / 'done' / str(today - datetime.timedelta(days=9)); late.mkdir(); k7k, m6m = sorted((one := free(), free(one))); (late / f'{m6m}.md').write_text(f'id: {m6m}\ntitle: Named above\n'); (late / f'{k7k}.md').write_text(f'id: {k7k}\ntitle: Says - {m6m} in it\n'); git('add', '-A', at=P); git('commit', '-qm', 'c', at=P); git('push', '-q', 'origin', 'main', at=P); work('clean'); ok('a piece whose ID stands in the title of another has its own line', f'\n- {m6m} Named above' in wk.read_text(), wk.read_text()); ok('then the day goes, and its line stays', gone and week.exists() and wk.exists() and f'- {A} The sign over the door #shop' in wk.read_text() and 'hang it' in wk.read_text(), r)
sys.path.insert(0, str(hand.ROOT)); os.environ.update(PH_DIR=str(D / 'ph')); import pieces; ok('its ID stays given out', A in pieces.ended() and C in pieces.ended())
# ---- what git keeps on this Mac
zz9 = 'zz' + 'i'   # i is in no ID that is drawn
(P / '.gitignore').write_text(f'# only here\n/work/**/{zz9}.md\n# more\n/tmp/\n'); S = add('The safe behind the wall', 'yard', '--here'); ok('git is told of it behind the others', (P / '.gitignore').read_text() == f'# only here\n/work/**/{zz9}.md\n/work/**/{S}.md\n/board/**/work-{S}.*\n/floor/**/work-{S}.*\n# more\n/tmp/\n', (P / '.gitignore').read_text()); ok('a piece that stays on this Mac has only its ID in the list, and on the screen', f'. {S} on this Mac\n' in L.read_text() and 'safe' not in L.read_text() + work('all').stdout, work('all').stdout)
work('end', S, 'no: it is empty', 'phantom'); (W / f'done/{today}/{S}.md').rename(day(8) / f'{S}.md'); r = work('clean'); left = W / 'done' / str(today - datetime.timedelta(days=8)) / f'{S}.md'; ok('the clean-up leaves its file, and writes no line of it', left.exists() and not any(S in p.read_text() for p in (W / 'done').glob('*.md')), r)
# ---- what the Floor and the sessions call, on the same folders
os.chmod(hand.ROOT / 'bin/work', 0o755); old = lambda *a, by='phantom': subprocess.run([str(hand.ROOT / 'bin/work'), *map(str, a)], capture_output=True, text=True, env={**env, 'PH_PANE': by, 'WORK_BOARD': str(B)}); rows = lambda: {w['id']: w for w in json.loads(old('ls', '--json').stdout)}
f = next(W.glob(f'*/{more[8]}.md')); was = f.read_bytes(); wrong = []
for text in (b'', was.split(b'\n\n', 1)[1], was.replace(b'title', b'project')):
    f.write_bytes(text); r = [old(more[8], 'going', 'I saw'), old(more[8], 'project', 'shop'), work('end', more[8], 'no: not now', 'phantom')]; wrong += [(text, x) for x in r if x.returncode != 1 or 'cannot be read' not in x.stderr]; f.read_bytes() == text or wrong.append((text, f.read_bytes()))
f.write_bytes(was); ok('an empty page, or one that has lost its head, is refused and stays as it is', not wrong, wrong)
R = rows(); ok('the Floor gets every page, open and ended, and says what needs a card', {*pieces.files()} <= {*R} and R[C]['is'] == 'done' and R[more[0]]['is'] == 'needs a card' and R[more[0]]['project'] == 'shop', old('ls', '--json').stderr)
q9q = free()
ok('ph work all is every piece, also by the command itself', old('all').stdout.count('#') == len(lines()), old('all')); (W / f'{q9q}.md').write_text(f'id: {q9q}\ntitle: By hand\n'); ok('a page beside the folders has its place too, and is named', f'{q9q}.md' in work().stderr and lines()[-1][1] == q9q, work()); (W / f'{q9q}.md').unlink(); L.write_text(re.sub(rf'\d+\. {q9q} .*\n', '', L.read_text()))
o9 = free(); (W / f'{o9}.md').write_text(f'id: {o9}\ntitle: Long over\nended: 2026-12-01 06:00\n'); ok('a page beside the folders that has ended is no open piece', o9 not in work('all').stdout + work().stderr and o9 not in L.read_text()); (W / f'{o9}.md').unlink()
first = lines()[0][1]; q1 = free(); card('brush', q1, work=first, title='Which brush?'); r = old('cards'); ok('ph work cards has the first 30, each with its cards below it', r.stdout.split('\n')[1] == f'      card {q1} Which brush?, Waits for you' and r.stdout.count(' · ') == 30, r); (B / 'brush.json').unlink()
ok('ph work is the list, and a session reports into its page where that is', old().stdout.startswith('  1 ') and old(N, 'going', 'I tune it', by='').returncode == 0 and 'going: I tune it' in (W / f'yard/{N}.md').read_text() and not (W / f'{N}.md').exists(), old(N, 'going', 'I tune it', by=''))
c3d = free()
card('oil', c3d, gives='smith', ends='it is oiled', yes='I oil it', asks=[], step=None, kind='decision'); (B / 'oil.answer.json').write_text(json.dumps({'yes': {'is': 'yes', 'sent': 5}, 'each': [], 'comments': [], 'whole': []})); r = old('card', c3d); I = r.stdout[:3]
ok('a yes on a card makes its piece, and that has its place in the order', (W / f'unsorted/{I}.md').exists() and lines()[-1][1] == I and '#unsorted' in L.read_text(), (r.stdout, r.stderr))
e5f = free()
card('bell', e5f, work=N, yes='I ring it', asks=[], step=None, kind='decision'); (B / 'bell.answer.json').write_text(json.dumps({'yes': {'is': 'yes', 'sent': 5}, 'each': [], 'comments': [], 'whole': []})); old('card', e5f); ok('a yes to a piece that had none is its yes', pieces.head(W / f'yard/{N}.md').get('source') == f'card {e5f}', (W / f'yard/{N}.md').read_text())
(D / 'ph/mandate-ledger.md').write_text('- 1969-12-31 09:00:05 UTC: the host user answered on the Phactory Floor: "On the Phactory Floor, z8z \\"A nail?\\", the owner says:\\n    Yes: a nail\n'); r = old('check').stdout; ok('ph work check calls no piece wrong for having no yes yet, and lists no yes from before there was any', f'{more[5]}: a source' not in r and '1969-12-31' not in r and f'{S}: ' not in r, r[:600])
g7h = free()
card('rope', g7h, gives='smith', ends='it holds', yes='I tie it', asks=[], step=None, kind='decision'); (B / 'rope.answer.json').write_text(json.dumps({'yes': {'is': 'yes', 'sent': 5}, 'each': [], 'comments': [], 'whole': []})); was = L.read_bytes(); L.write_bytes(was + b'\xff\n'); ls.write_text(json.dumps([{'pane': 'smith', 'state': 'idle', 'about': ''}])); r = old('card', g7h); L.write_bytes(was); I = r.stdout[r.stdout.find(' is made') - 3:][:3]
ok('a broken list keeps no yes from its session', r.returncode == 0 and 'session: smith' in (W / f'unsorted/{I}.md').read_text() and 'no line in' in r.stdout, (r.stdout, r.stderr)); work()
def pool(): return subprocess.run([sys.executable, '-c', 'import store, work; print(*store.taken()); print(work.new_id())'], cwd=hand.ROOT, capture_output=True, text=True, env={**env, 'BOARD_DIR': str(B), 'WORK_BOARD': str(B)})
ok('no ID is given twice, also not one that has only its line left', {A, C, S, N} <= {*pool().stdout.split()}, pool())
# ---- the runs for the machine
for n, who in ((0, 'baker'), (1, 'cook'), (2, 'cook')): field(more[n], f'session: {who}')
q = D / 'queue.json'; q.write_text(json.dumps([['nobody', 5, 'a run of nobody'], ['cook', 5, 'which one?'], ['helper', 9, 'the long one'], ['cook', 5, f'{more[1]} the first shelf'], ['baker', 2, 'the second one']])); ls.write_text(json.dumps([{'pane': 'helper', 'state': 'working', 'parent': 'baker'}, {'pane': 'baker', 'state': 'idle', 'parent': None}]))
slow = subprocess.Popen([sys.executable, str(hand.ROOT / 'pieces.py'), 'runs'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**env, 'PH_PANE': 'phantom'}); t = time.time()
while (free := open(W / '.lock', 'w')) and time.time() < t + 1: fcntl.flock(free, fcntl.LOCK_EX | fcntl.LOCK_NB); free.close(); time.sleep(.05)
ok('while it waits for its list, everybody else goes on', slow.poll() is None, slow.poll()); said = slow.communicate('baker the second one\n', timeout=20); ok('and then it says the place', 'baker: the second one' in said[0], said)
r = work('runs', q); got = [l.split(': ', 1)[1] for l in r.stdout.splitlines()]; ok('a run goes by its piece, that of a worker by the one that started it, and the older first', [x.split(' (')[0] for x in got] == ['the long one', 'the second one', f'{more[1]} the first shelf', 'which one?', 'a run of nobody'], (r.stdout, r.stderr))
ok('a session with 2 pieces that names none goes by the lower one, and is told so', 'cook has 2 pieces' in r.stdout and f' {more[2]} cook: which one?' in r.stdout, r.stdout); work('move', more[2], 1); work('move', more[1], 1); r = work('runs', q); ok('a move of the piece moves its run', r.stdout.startswith(f'  1 {more[1]} cook: {more[1]} the first shelf\n  2 {more[2]} cook: which one?'), r.stdout)
q.write_text('{"a": 1}'); refused('a queue that is none', work('runs', q), 'no list')
# ---- 2 at the same moment
two = [subprocess.Popen([sys.executable, str(hand.ROOT / 'pieces.py'), 'add', f'Nail {n}', 'yard'], env=env, stdout=subprocess.DEVNULL) for n in range(8)]; [p.wait() for p in two]; ok('8 at the same moment all get their line', L.read_text().count(' Nail ') == 8 and len({i for _, i in lines()}) == len(lines()) == len(list(W.glob('*/???.md'))), len(lines()))
print('failed: ' + ', '.join(bad) if bad else 'all passed'); sys.exit(bool(bad))

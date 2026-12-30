#!/usr/bin/env python3
"""What the phantom does with the board: put up, change, end, and what is refused. A stand-in ph says which session waits."""
import json, shutil, subprocess, sys, time
import hand
d = hand.TMP / 'store' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.parent.mkdir(parents=True); bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more)
    if not good: bad.append(what)
ph = d.parent / 'ph'; ph.write_text('#!/bin/sh\necho \'[{"pane":"shop","state":"working","needs":""},{"pane":"docs","state":"blocked","needs":""},{"pane":"cart","state":"working","needs":"a yes"}]\'\n'); ph.chmod(0o755)
notes = d.parent / 'notes.txt'; X = {'PH_BIN': str(ph), 'PH_NOTES': str(notes)}
text = 'The shop needs a second lantern. **I would take the red one.**\n\n- red\n- green\n'
brief = 'The shop has room for one more.\n\n**Yes:** it is bought, for an hour of work.\n\n**My advice:** yes, since it is dark.'
add = lambda id, *a, inp=text, brief=brief: hand.store(d, 'add', id, '--project', 'shop', '--kind', 'review', '--step', 'ADRs', '--summary', brief, '--no', 'It stays dark.', *([] if '--yes' in a else ['--yes', 'It is taken.']), *a, inp=inp, **X)
r = add('lantern', '--title', 'Which lantern comes next?', '--yes', 'The red one goes into the shop.', '--kind', 'permission', '--holds', 'docs'); ok('an entry goes up, and holds up work where the session waits', r.returncode == 0 and hand.entry(d, 'lantern')['holds'], r.stderr)
ok('also where a session said that it needs something', add('cart', '--title', 'May the cart open today?', '--kind', 'permission', '--holds', 'cart').returncode == 0)
r = add('nope', '--title', 'Does this hold up work?', '--kind', 'permission', '--holds', 'shop'); ok('--holds is refused for a session that works', r.returncode and 'does not wait' in r.stderr, r.stderr)
E = hand.env(d, {'BOARD_METRICS': '/some/real/program'}); out = {k: E.get(k) for k in ('HOME', 'TMPDIR', 'BOARD_DIR', 'METRICS_DATA') if not str(E.get(k, '')).startswith(str(hand.TMP))}
ok('nothing that a check starts, also a real program, writes into what is not of the checks', not out and not [k for k in E if k.startswith('PH_')], out)
ok('and for one that is not there', 'no session' in add('nope', '--title', 'Does this hold up work?', '--kind', 'permission', '--holds', 'gone').stderr)
ok('a review is never Blocking', all('only a permission' in add('nope', '--title', 'Does this hold up work?', *x).stderr for x in (('--holds', 'docs'), ('--blocks',)))); ok('a permission is, also where no session stands still', add('push', '--title', 'May the push go out?', '--kind', 'permission', '--blocks').returncode == 0 and hand.entry(d, 'push')['holds']); [f.unlink() for f in d.glob('push.*')]
ok('refused with nothing to read, and with a summary that is too short or too long', 'summary' in add('nope', '--title', 'Is this an entry?', brief='', inp='').stderr and all('summary' in add('nope', '--title', 'Is this an entry?', brief=b).stderr for b in ('Too short.', 'One more line.\n' * 21, 'word ' * 400)) and add('long', '--title', 'Is this an entry?', brief='[a page](/' + 'far/' * 400 + ') is all there is.\n' * 1 + 'It says what is asked.').returncode == 0)
for f in d.glob('long.*'): f.unlink()
ok('a short card has only its text', add('short', '--title', 'Is this an entry?', brief='').returncode == 0 and [p['name'] for p in hand.entry(d, 'short')['parts']] == ['Summary'])
for f in d.glob('short.*'): f.unlink()
ok('20 lines are not too long', add('long', '--title', 'Is this an entry?', brief='One more line.\n' * 20).returncode == 0)
for f in d.glob('long.*'): f.unlink()
ok('the title is the question: a text is not needed, and one of a word is refused', add('bare', '--title', 'Is this an entry?', inp='').returncode == 0 and [p['name'] for p in hand.entry(d, 'bare')['parts']] == ['Summary'] and 'leave it out' in add('nope', '--title', 'Is this an entry?', inp='Yes?').stderr)
for f in d.glob('bare.*'): f.unlink()
ok('refused with a title of one word, or with a bad ID', 'title' in add('nope', '--title', 'Read').stderr and 'ID' in add('../x', '--title', 'Is this an entry?').stderr)
ok('refused with a file that is not there', '--file' in add('nope', '--title', 'Is this an entry?', '--file', 'Plan=/not/there.md').stderr and not any(e['id'] == 'nope' for e in hand.entries(d)))
real = json.loads((d / 'lantern.json').read_text()); twin = d / 'zz.json'; twin.write_text(json.dumps({**real, 'title': 'Is the shop sold?', 'yes': 'It is sold.', 'short': 'zz9'})); its = [e for e in hand.entries(d) if e['id'] == 'lantern']
ok('a second file with the ID of a card is no card, and no row has its words', [e['title'] for e in its] == [real['title']] and all('sold' not in json.dumps(e) for e in hand.entries(d)), its); r = hand.store(d, 'ls'); ok('and board ls names that file', 'zz.json' in r.stdout and 'ID of another card' in r.stdout, r.stdout[-300:]); twin.unlink()
odd, sketch = d.parent / 'odd.bin', d.parent / 'sketch.PNG'; odd.write_bytes(b'\x89\xff\x00'); sketch.write_bytes(b'\x89PNG\xff')
r = add('nope', '--title', 'Is this an entry?', '--file', f'Plan={odd}'); ok('a file that is no text and no picture is refused, with what to do', r.returncode and 'Give a page of Markdown' in r.stderr and 'Traceback' not in r.stderr and not any(e['id'] == 'nope' for e in hand.entries(d)), r.stderr)
r = add('drawn', '--title', 'Is this an entry?', '--file', f'Sketch={sketch}'); ok('and a picture is taken', r.returncode == 0, r.stderr)
for f in d.glob('drawn.*'): f.unlink()
hand.store(d, 'save', 'lantern', inp=json.dumps({'comments': [{'part': 'lantern.md', 'line': 3, 'quote': 'red', 'text': 'how red?\nas a tomato?'}], 'whole': [{'text': 'soon please'}], 'yes': True}))
keys = lambda id: json.dumps({'asked_as': hand.entry(d, id)['asked_as'], 'yes': 'yes', 'each': []})   # what was pressed in the floor
ok('sent to the phantom', hand.store(d, 'send', 'lantern', inp=keys('lantern'), **X).returncode == 0)
got = notes.read_text() if notes.exists() else ''; lines = got.splitlines()
ok('one message, whose first line alone is not set in', len(lines) == 5 and not lines[0].startswith(' ') and all(l.startswith('    ') for l in lines[1:]), got)
ok('with the entry, the answer, and each comment with its line', all(w in got for w in ('Which lantern comes next?', 'entry lantern', 'Yes: The red one goes into the shop.', 'line 3, on "red": how red?', 'On the whole: soon please')), got)
ok('the summary is the first part, before the question', [p['name'] for p in hand.entry(d, 'lantern')['parts']] == ['Summary', 'The question'] and (d / 'lantern.summary.md').read_text().strip() == brief)
e = hand.entry(d, 'lantern'); ok('then it is in progress and holds up nothing', e['state'] == 'progress' and not e['holds'])
ok('nothing is sent twice', 'nothing new' in hand.store(d, 'send', 'lantern', **X).stderr and notes.read_text() == got)
add('lantern', '--title', 'Red, but how large?', '--yes', 'The large one.'); e = hand.entry(d, 'lantern')
ok('asked anew it is open, wants its own yes, and still has what was sent', e['state'] == 'open' and e['answer']['yes'] is None and [(c['text'][:8], bool(c['sent'])) for c in e['answer']['comments'] + e['answer']['whole']] == [('how red?', True), ('soon ple', True)], e)
short = hand.entry(d, 'lantern')['short']; ok('it has three signs, without those that look alike', len(short) == 3 and not set(short) & set('0o1li') and any(c.isdigit() for c in short), short)
ok('which stand in the message and in ls', f'On the Phactory Floor, {short} "Which lantern' in got and hand.store(d, 'ls').stdout.count(short) == 1, got)
r = add(short, '--title', 'Red, but how very large?'); ok('they change the entry in place of its ID, and stay the same', r.returncode == 0 and hand.entry(d, 'lantern')['short'] == short and hand.entry(d, 'lantern')['title'].endswith('very large?'), r.stderr)
a = json.loads((d / 'lantern.json').read_text()); del a['short']; (d / 'lantern.json').write_text(json.dumps(a)); hand.entries(d); short = hand.entry(d, 'lantern')['short']; ok('one from before gets its own, once', len(short) == 3 and hand.entry(d, 'lantern')['short'] == short)
hand.store(d, 'end', short, 'bought'); add('lantern', '--title', 'And one for the garden?'); ok('it is ended by them, and has the same when it comes back', hand.entry(d, 'lantern')['short'] == short and hand.entry(d, 'lantern')['state'] == 'open')
(d.parent / 'work').mkdir(exist_ok=True); signs = 'abcdefghjkmnpqrstuvwxyz23456789'; few = [(d.parent / 'work' / f'{x}{y}{z}.md').touch() for x in signs for y in signs for z in signs if any(c.isdigit() for c in x + y + z) and x + y + z != 'zz9']; add('pool', '--title', 'And one more in the shop?'); ok('no card gets an ID that a piece of work has', hand.entry(d, 'pool')['short'] == 'zz9' or hand.entry(d, 'pool')['short'] not in {f.stem for f in (d.parent / 'work').glob('*.md')}, hand.entry(d, 'pool')['short']); shutil.rmtree(d.parent / 'work'); [f.unlink() for f in d.glob('pool.*')]
ok('a new entry cannot take three signs as its ID', 'no entry' in add('a2b', '--title', 'Is this an entry?').stderr)
ok('refused without a kind, and a review without its step', all(w in add('nope', '--title', 'Is this an entry?', *k).stderr for w, k in (('--kind', ('--kind', '')), ('--kind', ('--kind', 'other')), ('--step', ('--step', '')), ('--step', ('--step', 'Plan')))) and add('lantern', '--title', 'And one for the garden?', '--kind', 'decision', '--step', '').returncode == 0)
# A card that comes back after comments shows only what is new.
hand.store(d, 'save', 'lantern', inp=json.dumps({'comments': [{'part': 'lantern.md', 'line': 3, 'quote': 'red', 'text': 'not yet sent'}], 'whole': []})); page = d.parent / 'new.md'; page.write_text('# Only what is new\n\nThe lantern is blue now.\n'); K = ('--title', 'It is blue now. Shall it hang?', '--kind', 'review', '--step', 'Verification', '--project', 'shop', '--yes', 'It hangs.', '--no', 'It does not.')
r = hand.store(d, 'add', 'lantern', *K, '--new', str(page)); a = hand.entry(d, 'lantern'); w = json.loads((d / 'lantern.answer.json').read_text())
ok('one that comes back with --new has that page alone', r.returncode == 0 and [p['file'] for p in a['parts']] == [str(page)] and a['state'] == 'open', r.stderr)
ok('what was sent is put aside and not lost, and a draft stays', [c['text'] for c in a['answer']['comments'] + a['answer']['whole']] == ['not yet sent'] and [c['text'][:8] for c in w['before']] == ['how red?', 'soon ple'], w)
ok('--new is refused for a new card, with a summary, and without its page', all('--new' in hand.store(d, 'add', i, *K, '--new', n, *m).stderr for i, n, m in (('nope', str(page), ()), ('lantern', str(page), ('--summary', brief)), ('lantern', '/not/there.md', ()))))
hand.store(d, 'save', 'lantern', inp=json.dumps({'comments': [], 'whole': []}))
add('lantern2', '--title', 'And one for the cellar?'); add('lantern3', '--title', 'And one for the roof?'); hand.store(d, 'top', 'lantern3', '1')
for f in (*d.glob('lantern2.*'), *d.glob('lantern3.*')): f.unlink()
hand.store(d, 'end', 'cart', 'it is open since noon'); ok('one that is settled goes from the list, and keeps the why', 'cart' not in {e['id'] for e in hand.entries(d)} and json.loads((d / 'cart.json').read_text())['why'] == 'it is open since noon')
ok('ls names what is open, for the phantom', 'lantern' in (o := hand.store(d, 'ls').stdout) and 'tasks' not in o, o)
# ph takes what is sent, since it knows whether a key was pressed here. What it does not take goes into the file as before.
def through(id, says, code):
    ph.write_text(f'#!/bin/sh\n[ "$1" = floor ] && {{ cat > {d.parent}/took; echo "{says}"; exit {code}; }}\necho "[]"\n'); before = notes.read_text(); add(id, '--title', 'One more?', '--yes', 'ph becomes public.')
    hand.store(d, 'save', id, inp=json.dumps({'comments': [], 'whole': [], 'yes': True})); r = hand.store(d, 'send', id, inp=keys(id), **X); return (d.parent / 'took').read_text(), notes.read_text()[len(before):], r.returncode
took, more, code = through('one', 'typed', 0); ok('ph takes the answer, with what the yes does, and the file gets nothing', 'Yes: ph becomes public.' in took and 'One more?' in took and took.count('\n') == took.count('\n    ') + 1 and not more and not code, (took, more))
took, more, code = through('two', 'not typed', 0); ok('also when it saw no key', took and not more and not code, more)
took, more, code = through('three', 'unknown', 1); ok('if ph fails, it is in the file and not lost', more == took and more and not code, more)
r = hand.store(d, 'add', 'bare', '--title', 'And this?', '--project', 'shop', '--kind', 'decision', '--summary', brief, '--yes', 'It is taken.', inp=text); ok('a card without a no is refused', r.returncode and '--no' in r.stderr, r.stderr)
# A yes is for the card that was read: whatever a yes does with it is part of that, and what only orders the list is not.
page = d.parent / 'new.md'; page.write_text('# What is new\n\nThe rope is blue.\n'); add('read', '--title', 'Which rope for the sign?'); f = d / 'read.json'; card = {**json.loads(f.read_text()), 'state': 'open'}; other = d.parent / 'other.md'; other.write_text('# Another page\n')
def after(**x):
    """The yes that was pressed on this card, sent when these fields are others."""
    f.write_text(json.dumps(card)); (d / 'read.answer.json').unlink(missing_ok=True); k = keys('read'); f.write_text(json.dumps({**card, **x})); return hand.store(d, 'send', 'read', inp=k, **X)
for x in ({'ways': '2'}, {'gives': 'docs'}, {'ends': 'the rope hangs'}, {'guess': 30}, {'work': 'zz9'}, {'step': 'Verification' if card['step'] != 'Verification' else 'Research'}, {'project': 'another shop'}, {'parts': card['parts'] + [{'name': 'More', 'file': str(other)}]}):
    r = after(**x); ok(f'a yes does not count when another {[*x][0]} came after it was read', r.returncode and 'has changed' in r.stderr, r.stderr)
r = after(score=[3.0, 0.0], asked=card['asked'] + 60, holds=True); ok('a new score, time or place does not take the yes away', r.returncode == 0, r.stderr)
card = {**card, 'parts': [{'name': 'What is new', 'file': str(page)}]}; f.write_text(json.dumps(card)); (d / 'read.answer.json').unlink(missing_ok=True); k = keys('read'); page.write_text('# What is new\n\nThe rope is red.\n')
r = hand.store(d, 'send', 'read', inp=k, **X); ok('nor when the page of what is new says something else', r.returncode and 'has changed' in r.stderr, r.stderr)
# One page that nobody can read takes neither the list away nor the yes of another card.
def one(why): r = hand.store(d, 'cards'); ok(f'a page {why} leaves all cards in the list', r.returncode == 0 and {'read', 'lantern'} <= {e['id'] for e in json.loads(r.stdout or '[]')}, r.stderr[-300:])
page.write_bytes(b'# What is new\n\nThe rope is \xff.\n'); one('that is no UTF-8'); k = keys('read'); page.write_bytes(b'# What is new\n\nThe rope is \xfe.\n'); r = hand.store(d, 'send', 'read', inp=k, **X); ok('and a yes to it does not count for other bytes', r.returncode and 'has changed' in r.stderr, r.stderr[-300:])
page.chmod(0); one('that may not be read'); page.chmod(0o644); page.unlink(); page.mkdir(); one('that is a folder now'); page.rmdir(); one('that is gone'); [x.unlink() for x in d.glob('read.*')]
# ---- one card or one answer that cannot be read: the others go on, it is named, and nothing is written to it
page.unlink(missing_ok=True); [x.unlink() for x in d.iterdir() if x.is_file()]; W = d.parent / 'work'; W.mkdir(exist_ok=True); run = lambda *a, inp='': hand.store(d, *a, inp=inp, **X); last = lambda r: (r.stdout + r.stderr).strip().split('\n')[-1][:200]
def rows(): r = run('cards'); return {e['id']: e for e in json.loads(r.stdout)} if not r.returncode else {}
own = {'comments': [{'part': 'b.md', 'line': 1, 'quote': 'red', 'text': 'my first words', 'at': 5.5}], 'whole': [], 'yes': False, 'each': []}; more = {'comments': [], 'whole': [{'text': 'my new words', 'at': 7.25}], 'yes': False, 'each': []}
def four():
    """The cards a, b, c and e in this order. b has words that are not sent."""
    [x.unlink() for x in d.iterdir() if x.is_file()]; [x.unlink() for x in (d / '.unread').glob('*')]
    for n, i in enumerate(('apple', 'berry', 'cherry', 'elder'), 1): r = add(i, '--title', f'Is the {i} ripe now?', '--place', str(n)); assert not r.returncode, r.stderr
    run('save', 'berry', inp=json.dumps(own)); return {i: hand.entry(d, i)['short'] for i in ('apple', 'berry', 'cherry', 'elder')}
places = lambda: (d / '.order').read_text().split()
ways = {'has an odd byte': (lambda b: b.replace(b'e', b'\xff', 1), 'is no letter'), 'is cut off': (lambda b: b[:len(b) // 2], 'line'), 'holds something else': (lambda b: b'[1]', 'something else'), 'may not be read': (None, 'denied')}
for name, (change, why) in ways.items():
    for kind, f in (('card', d / 'berry.json'), ('answer', d / 'berry.answer.json')):
        S = four(); good = f.read_bytes(); f.chmod(0) if change is None else f.write_bytes(change(good)); other = d / ('berry.answer.json' if kind == 'card' else 'berry.json'); both = (f.stat().st_mtime_ns, f.stat().st_ino, other.read_bytes(), None if change is None else f.read_bytes()); got = rows(); what = f'{"a card" if kind == "card" else "an answer"} that {name}'
        ok(f'{what}: all others are in the list', {'apple', 'cherry', 'elder'} <= {*got}, last(run('cards'))); r = run('ls'); ok(f'{what}: ls names the file and says why', r.returncode == 0 and any(f.name in l and why in l for l in r.stdout.split('\n')) and 'a question of a session' not in r.stdout, last(r))
        if kind == 'card': ok(f'{what}: it has no row, and its place is kept', bool(got) and 'berry' not in got and places() == ['apple', 'berry', 'cherry', 'elder'], (places(), last(run('cards'))))
        else: b = got.get('berry', {}); ok(f'{what}: its row says so', 'cannot be read' in b.get('title', '') and 'Is the berry ripe now?' in b.get('title', '') and places()[1] == 'berry', b.get('title'))
        for by in ('berry', S['berry']) if name in ('has an odd byte', 'is cut off') or kind == 'answer' else ('berry',):
            for c, i in ((['save', by], json.dumps(more)), (['send', by], '{}'), (['again', 'berry'], ''), (['end', by], ''), (['back', by, '1'], ''), (['score', by, '2', '1'], ''), (['top', by, '1'], '')): r = run(*c, inp=i); ok(f'{what}: refused with a sentence: {c[0]}{" by its three signs" if by != "berry" else ""}', r.returncode == 1 and r.stderr.startswith(f'floor: refused, {f.name} cannot be read') and why in r.stderr and r.stderr.count('\n') == 1, last(r))
        r = add('berry', '--title', 'Is the berry sweet?'); ok(f'{what}: refused with a sentence: add', r.returncode == 1 and r.stderr.startswith(f'floor: refused, {f.name} cannot be read') and r.stderr.count('\n') == 1, last(r)); ok(f'{what}: both files are as they were, and so is its place', both == (f.stat().st_mtime_ns, f.stat().st_ino, other.read_bytes(), None if change is None else f.read_bytes()) and places() == ['apple', 'berry', 'cherry', 'elder'], places())
        r = add('fig', '--title', 'Is the fig ripe now?', '--after', 'cherry'); r2 = run('end', 'elder'); ok(f'{what}: another card comes and goes as before', r.returncode == 0 and r2.returncode == 0 and [i for i in places() if i != 'elder'] == ['apple', 'berry', 'cherry', 'fig'], (last(r), last(r2), places())); f.chmod(0o644); f.write_bytes(good); got = rows(); ok(f'{what}: put right by hand, it is back where it was, with its words', [i for i in places() if i != 'elder'] == ['apple', 'berry', 'cherry', 'fig'] and got.get('berry', {}).get('title') == 'Is the berry ripe now?' and [c['text'] for c in got['berry']['answer']['comments']] == ['my first words'], places())
# Its three signs stay taken: with all of the pool gone but those of the bad card, a new one finds none.
S = four(); (d / 'berry.json').write_bytes((d / 'berry.json').read_bytes()[:60]); r = hand.subprocess.run([sys.executable, '-c', f"import sys; sys.path.insert(0, {str(hand.ROOT)!r}); import store as m, json\nm.random = type('R', (), {{'choice': staticmethod(lambda free: sys.exit('taken again' if {S['berry']!r} in free else 'kept'))}})\n(m.DIR / 'new.json').write_text(json.dumps({{'id': 'new', 'title': 'A new one', 'state': 'open', 'holds': False}})); m.shorts()"], capture_output=True, text=True, env=hand.env(d, X)); ok('the three signs of a card that cannot be read stay taken', r.stderr.strip() == 'kept', last(r))
# ---- a yes on it could not be written down, so it asks for none: neither its own, nor one that goes into a session
four(); A = d / 'berry.answer.json'; c = json.loads((d / 'berry.json').read_text()); (d / 'berry.json').write_text(json.dumps({**c, 'yes': '', 'no': '', 'go': 'docs', 'enter': 'yes, eat it', 'enter_no': 'no, leave it', 'asks': ['one', 'two'], 'stays': True})); A.write_bytes(A.read_bytes()[:50]); b = rows().get('berry', {'go': 'none'}); ok('nothing on such a card asks for a yes, also not for a session', not any(b.get(k) for k in ('go', 'enter', 'enter_no', 'yes', 'no', 'asks')), b); ok('and its file still has all of it', json.loads((d / 'berry.json').read_text())['enter'] == 'yes, eat it')
# ---- a card whose time is a word, and one without its project
four(); c = json.loads((d / 'berry.json').read_text()); (d / 'berry.json').write_text(json.dumps({**c, 'asked': 'today'})); r = run('ls'); ok('a time that is none makes a card one that cannot be read', {'apple', 'cherry', 'elder'} <= {*rows()} and r.returncode == 0 and 'berry.json cannot be read' in r.stdout, last(r)); del c['project']; (d / 'berry.json').write_text(json.dumps(c)); r = run('ls'); ok('one without its project is in ls all the same', r.returncode == 0 and 'berry' in r.stdout, last(r))
# ---- a card whose session goes on, and one that is settled: words that cannot be read may be there
four(); c = json.loads((d / 'berry.json').read_text()); (d / 'berry.json').write_text(json.dumps({**c, 'go': 'gone', 'stays': False, 'asked': time.time() - 99})); (d / '.waiting').write_text('[]'); A = d / 'berry.answer.json'; A.write_bytes(A.read_bytes()[:50]); ok('one that is answered in a session is not ended while its answer cannot be read', 'berry' in rows() and json.loads((d / 'berry.json').read_text())['state'] == 'open', last(run('cards'))); (d / '.waiting').unlink()
four(); run('end', 'berry'); A.write_bytes(A.read_bytes()[:50]); b = rows().get('berry', {}); ok('one that is settled stays in the list, since nobody knows whether words on it were sent', b.get('over') and 'cannot be read' in b['title'], b.get('title'))
# ---- what is written on such a card meanwhile. The floor took it for one without words, so it hands over only the new ones
before = lambda: sorted(d.glob('*.answer.before-*')); words = lambda: sorted(c['text'] for k in ('comments', 'whole') for c in json.loads(A.read_text())[k])
def broken(was=own):
    """b with WAS on it was listed while its answer could not be read, and is put right by hand."""
    four(); run('save', 'berry', inp=json.dumps(was)); good = A.read_bytes(); A.write_bytes(b'\xff' + good); row = rows().get('berry', {}); r = run('save', 'berry', inp=json.dumps(more)); assert r.returncode == 1; A.write_bytes(good); return good, row
keys = lambda **k: json.dumps({'asked_as': rows()['berry']['asked_as'], **k})
good, _ = broken(); r = run('save', 'berry', inp=json.dumps(more)); r2 = run('save', 'berry', inp=json.dumps(more)); ok('put right meanwhile: the new words are on it once, and the old file is beside it whole, once', r.returncode == r2.returncode == 0 and words() == ['my new words'] and [p.read_bytes() for p in before()] == [good], (words(), before()))
r = run('ls'); ok('ls names the old file', any('berry.answer.before-1' in l and 'not sent' in l for l in r.stdout.split('\n')), last(r)); sent = notes.read_text(); now = A.read_bytes(); r = run('send', 'berry', inp=keys(yes='yes')); ok('nothing of it is sent until somebody has looked, and it says why', r.returncode == 1 and 'berry.answer.before-1' in r.stderr and r.stderr.count('\n') == 1 and notes.read_text() == sent and A.read_bytes() == now, last(r))
[p.rename(d.parent / 'looked') for p in before()]; r = run('send', 'berry', inp=keys()); ok('then it goes out', r.returncode == 0 and 'my new words' in notes.read_text()[len(sent):] and 'my first words' not in notes.read_text()[len(sent):], last(r))
good, _ = broken(); run('save', 'berry', inp=json.dumps(more)); A.write_bytes(b'\xff'); rows(); A.write_bytes(good); run('save', 'berry', inp=json.dumps(more)); ok('a second old file does not go over the first', len(before()) == 2, before())
# The floor has read the old words again: it hands them over, and so it may take them away.
both = {**own, 'whole': more['whole']}; broken(); rows(); run('save', 'berry', inp=json.dumps(both)); ok('handed over with the new ones, all are on it once, and nothing is set aside', words() == ['my first words', 'my new words'] and not before(), (words(), before())); run('save', 'berry', inp=json.dumps(more)); ok('and one that is taken away after that stays away', words() == ['my new words'] and not before(), words())
# A yes from before and one from meanwhile: neither goes out without a new key.
sent = notes.read_text(); good, row = broken({**own, 'yes': True}); r = run('send', 'berry', inp=json.dumps({'asked_as': row.get('asked_as'), 'yes': 'no'})); ok('a key from when it could not be read sends nothing, and it says why', r.returncode == 1 and 'look at it' in r.stderr and notes.read_text() == sent and A.read_bytes() == good, last(r))
for was in ({'yes': True}, {'each': ['no', False]}): good, _ = broken({**own, **was}); rows(); run('save', 'berry', inp=json.dumps({**both, 'yes': 'no'})); ok(f'an old pick that was not sent is set aside too: {was}', [p.read_bytes() for p in before()] == [good], before())
broken({**own, 'yes': True}); r = run('send', 'berry', inp=keys()); out = notes.read_text()[len(sent):]; ok('the old yes alone does not count once it is read again', r.returncode == 0 and 'my first words' in out and 'Yes' not in out, out)
four(); run('save', 'berry', inp=json.dumps(more)); ok('a card that could always be read is saved as ever', words() == ['my new words'] and not before() and not (d / '.unread' / 'berry').exists(), before())
# ---- what the floor and ph work write beside the cards
four(); row = {k: '' for k in ('id', 'title', 'project', 'session', 'steps', 'step', 'page', 'checked', 'ends', 'yes', 'yes at', 'source', 'thought', 'guess', 'after', 'found in', 'order', 'started', 'ended', 'took', 'rest', 'imported', 'why', 'proof', 'seen by', 'replaced by', 'card')} | {'id': 'k3k', 'title': 'The bell', 'is': 'next', 'state': 'next', 'step': 'ADRs'}
(d / '.work').write_text(json.dumps([row])); (W / 'k3k.md').write_bytes(b'id: k3k\n\nThe bell \xff rings.\n'); got = rows(); ok('a page of the work with an odd byte takes no card away', {'apple', 'work-k3k'} <= {*got} and 'rings.' in (d / '.tasks/work-k3k.md').read_text(), last(run('cards'))); ok('words that nobody has given are no line on it', 'Your words' not in (d / '.tasks/work-k3k.md').read_text() if (d / '.tasks/work-k3k.md').exists() else False)
(d / '.tasks').mkdir(exist_ok=True); (d / '.tasks/work-k3k.md').write_bytes(b'\xff'); ok('nor does the page that was made of it', {'apple', 'work-k3k'} <= {*rows()}, last(run('cards'))); (d / 'work-k3k.answer.json').write_text('{'); ok('a piece whose comments cannot be read says so', 'cannot be read' in rows().get('work-k3k', {}).get('title', ''), last(run('cards'))); [x.unlink() for x in (d / 'work-k3k.answer.json', d / '.work', W / 'k3k.md')]
(d / '.order').write_bytes(b'apple\nb\xffrry\ncherry\nelder\n'); ok('nor does the order', {'apple', 'berry', 'cherry', 'elder'} <= {*rows()} and [i for i in places() if i in ('apple', 'cherry', 'elder')] == ['apple', 'cherry', 'elder'], (places() if b'\xff' not in (d / '.order').read_bytes() else last(run('cards'))))
(d / '.wrote').write_bytes(b'wait-shop 5.0 -\nwait-\xff 6.0 -\n'); r = run('back', 'shop'); ok('nor what was answered in the sessions', r.returncode == 0, last(r))
# Each piece of the work is read once for a list, however many there are. Counted, since the time says nothing on a busy Mac.
many = [f'{a}{b}2' for a in 'abcdef' for b in 'abcde']; (d / '.work').write_text(json.dumps([{**row, 'id': i} for i in many])); [(W / f'{i}.md').write_text(f'id: {i}\n\nThe bell rings.\n') for i in many]
r = subprocess.run([sys.executable, '-c', f"import contextlib, io, sys; sys.path.insert(0, {str(hand.ROOT)!r}); sys.argv = ['store.py', 'cards']; import store; n = []; was = store.words_of; store.words_of = lambda p: (n.append(p) if p.parent.name == 'work' else None, was(p))[1]\nwith contextlib.redirect_stdout(io.StringIO()): store.main()\nprint(len(n))"], capture_output=True, text=True, env=hand.env(d, X)); ok('30 pieces of the work are 30 readings', r.stdout.strip() == '30', (r.stdout, r.stderr[-300:]))
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

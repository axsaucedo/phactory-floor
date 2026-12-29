#!/usr/bin/env python3
"""What the phantom does with the board: put up, change, end, and what is refused. A stand-in ph says which session waits."""
import json, os, shutil, sys, time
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
(d.parent / 'work').mkdir(exist_ok=True); import random; signs = 'abcdefghjkmnpqrstuvwxyz23456789'; few = [(d.parent / 'work' / f'{x}{y}{z}.md').touch() for x in signs for y in signs for z in signs if any(c.isdigit() for c in x + y + z) and x + y + z != 'zz9']; add('pool', '--title', 'And one more in the shop?'); ok('no card gets an ID that a piece of work has', hand.entry(d, 'pool')['short'] == 'zz9' or hand.entry(d, 'pool')['short'] not in {f.stem for f in (d.parent / 'work').glob('*.md')}, hand.entry(d, 'pool')['short']); shutil.rmtree(d.parent / 'work'); [f.unlink() for f in d.glob('pool.*')]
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
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

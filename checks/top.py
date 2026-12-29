#!/usr/bin/env python3
"""The Top 5, and under it what holds up work and what is open: five of each, and all of them with Tab. Each stands in one place only."""
import json, re, shutil, sys, time
import hand
d = hand.TMP / 'top' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more)
    if not good: bad.append(what)
now = time.time()
def card(id, n, **k): (d / f'{id}.md').write_text('It is made up.\n'); (d / f'{id}.json').write_text(json.dumps({'id': id, 'project': 'shop', 'title': f'What becomes of {id}?', 'asked': now - 9000 + n, 'holds': False, 'state': 'open', 'kind': 'decision', 'step': '', 'yes': 'It is done.', 'parts': [{'name': 'The question', 'file': f'{id}.md'}], **k}))
for n in range(7): card(f'h{n}', n, holds=True)
for n in range(9): card(f'o{n}', 20 + n)
top = lambda *a: hand.store(d, 'top', *a); order = lambda: [e['id'] for e in hand.entries(d) if e.get('top')]
for id in ('o3', 'h2', 'o4', 'o5', 'h1'): top(id)
ok('they stand in the order in which they were put there', order() == ['o3', 'h2', 'o4', 'o5', 'h1'], order())
top('o8', '1'); ok('a sixth pushes the last one down', order() == ['o8', 'o3', 'h2', 'o4', 'o5'], order())
top('o4', '2'); ok('one of them changes its place', order() == ['o8', 'o4', 'o3', 'h2', 'o5'], order())
top('o3', '0'); ok('one is taken out', order() == ['o8', 'o4', 'h2', 'o5'], order()); top('o3', '3')
T = ['o8', 'o4', 'o3', 'h2', 'o5']; H = ['h0', 'h1', 'h3', 'h4', 'h5', 'h6']; O = ['o7', 'o6', 'o2', 'o1', 'o0']   # the newest first: what came this morning is not under all that is older
card('o9', 30); O.insert(0, 'o9')
h = hand.Hand(d, 65, 47); S = lambda k: h.state().get(k)
def walk():
    h.does('g'); got = [S('id')]
    while True:
        h.does('j', 120)
        if S('id') == got[-1]: return got
        got.append(S('id'))
got = walk(); ok('each stands once, the Top 5 first, then all that is blocking, and five of the others', got == T + H + O[:5], got)
h.does('g', 120); h.does('G', 200); ok('G goes to the last that is shown', S('id') == 'o1', S('id'))
words = lambda: (d / '.shown.txt').read_text(); ok('it says how many more there are', words().count('and 1 more') == 1, words())
h.does('g\t', 600); ok('Tab does nothing in the Top 5', S('id') == 'o8' and words().count('and 1 more') == 1, (S('id'), words()))
h.does('jjjjj'); h.shot(d / 'lines.png'); h.does('\t', 600); h.shot(d / 'cards.png'); ok('Tab in Blocking makes cards of its lines', (d / 'lines.png').read_bytes() != (d / 'cards.png').read_bytes()); got = walk(); ok('and shows the same', got == T + H + O[:5], got)
h.does('G' + '\t'); got = walk(); ok('and in the next one', got == T + H + O, got)
h.kill(); h = hand.Hand(d, 65, 47); got = walk(); ok('a new start remembers it', got == T + H + O, got)
h.does('g' + 'j' * 16); a = S('id'); h.does('\t'); ok('closed again, one stands on the last that is shown', (a, S('id')) == ('o0', 'o1'), (a, S('id')))
h.does('gyo', 900); time.sleep(1.5); h.settle(); ok('one of the Top 5 that is answered leaves it, and the others move up', order() == T[1:] and hand.entry(d, 'o8')['state'] == 'progress' and S('id') == 'o4', (order(), h.state()))
hand.store(d, 'end', 'o4'); ok('one that is ended too', order() == T[2:] and [e['top'] for e in hand.entries(d) if e.get('top')] == [1, 2, 3], order())
# What is open goes by what the phantom says, and what came later stands above it.
def rest(): return [i for i in walk() if i not in order() and i[0] != 'h' and hand.entry(d, i)['state'] == 'open']   # what stands under Open
hand.store(d, 'order', 'o1', 'o9', 'o0'); time.sleep(1.5); h.settle(); h.does('g')
for _ in range(30):
    if S('id') != 'o1': h.does('j', 120)
h.does('\t', 600); W = rest(); ok('the phantom gives what is open its order, and all else follows, the newest first', W[:3] == ['o1', 'o9', 'o0'] and W[3:] == sorted(W[3:], reverse=True) and len(W) > 4, W)
card('new', 0, asked=time.time()); time.sleep(1.5); h.settle(); W = rest(); ok('a new one is the first of them, until the phantom orders again', W[:4] == ['new', 'o1', 'o9', 'o0'], W)
store = [e['id'] for e in json.loads(hand.store(d, 'cards').stdout) if e['state'] == 'open' and not e.get('top') and not e['holds']]; ok('and the files say the same order as the screen', store == W, store)
r = hand.store(d, 'order', 'o1', 'nobody'); ok('an order with one that is not open changes nothing', r.returncode and rest() == W)
h.kill(); h = hand.Hand(d, 65, 24); h.does('g', 600); n = lambda: int((re.search(r'^(\d+) more below', words(), re.M) or [0, 0])[1]); all = len([e for e in hand.entries(d) if e['state'] == 'open']); first = n(); h.shot(d / 'below.png')
ok('on a small screen the foot says how many more wait below', 0 < first < all, (first, all)); seen = [first]
for _ in range(30):
    if n(): h.does('\x1b[6~', 500); seen.append(n())
ok('a click on it, which sends PageDown, shows the next ones each time, until none is left', len(seen) > 2 and seen[-1] == 0 and all(a > b for a, b in zip(seen, seen[1:])), seen); h.does('G', 900); ok('and none at the end', n() == 0, words())
h.kill(); print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

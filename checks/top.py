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
top = lambda *a: hand.store(d, 'top', *a); all_order = lambda: [e['id'] for e in sorted(hand.entries(d), key=lambda e: e.get('top') or 99) if e.get('top')]; order = lambda: all_order()[:5]
for n, id in enumerate(('o3', 'h2', 'o4', 'o5', 'h1'), 1): top(id, str(n))
ok('they stand in the order in which they were put there', order() == ['o3', 'h2', 'o4', 'o5', 'h1'], order())
top('o8', '1'); ok('one at the first place pushes the fifth down', all_order()[:6] == ['o8', 'o3', 'h2', 'o4', 'o5', 'h1'], all_order())
top('o4', '2'); ok('one of them changes its place', order() == ['o8', 'o4', 'o3', 'h2', 'o5'], order())
top('o3', '7'); ok('one goes further down, and the sixth moves up', all_order()[:7] == ['o8', 'o4', 'h2', 'o5', 'h1', 'h0', 'o3'], all_order()); top('o3', '3')
ok('a place is a number', 'a place is a number' in top('o3', 'x').stderr)
top('o3', '0'); ok('0 takes one out of the Top 5, to right below them', all_order()[5] == 'o3', all_order()); top('o3'); ok('and without a place it goes into them, behind the others', all_order()[4] == 'o3', all_order()); top('o3', '3')
T = ['o8', 'o4', 'o3', 'h2', 'o5']; H = ['h1', 'h0', 'h3', 'h4', 'h5', 'h6']; O = ['o0', 'o1', 'o2', 'o6', 'o7', 'o9']   # one order: its first five, then what is left of the blocking ones, then the rest
card('o9', 30)
h = hand.Hand(d, 65, 47); S = lambda k: h.state().get(k)
def walk():
    h.does('g'); got = [S('id')]
    while True:
        h.does('j', 120)
        if S('id') == got[-1]: return got
        got.append(S('id'))
got = walk(); ok('each stands once, the Top 5 first, then all that is blocking, and five of the others', got == T + H + O[:5], got)
h.does('g', 120); h.does('G', 200); ok('G goes to the last that is shown', S('id') == 'o7', S('id'))
words = lambda: (d / '.shown.txt').read_text(); ok('it says how many more there are', words().count('and 1 more') == 1, words())
h.does('g\t', 600); ok('Tab does nothing in the Top 5', S('id') == 'o8' and words().count('and 1 more') == 1, (S('id'), words()))
h.does('jjjjj'); h.shot(d / 'lines.png'); h.does('\t', 600); h.shot(d / 'cards.png'); ok('Tab in Blocking makes cards of its lines', (d / 'lines.png').read_bytes() != (d / 'cards.png').read_bytes()); got = walk(); ok('and shows the same', got == T + H + O[:5], got)
h.does('G' + '\t'); got = walk(); ok('and in the next one', got == T + H + O, got)
h.kill(); h = hand.Hand(d, 65, 47); got = walk(); ok('a new start remembers it', got == T + H + O, got)
h.does('g' + 'j' * 16); a = S('id'); h.does('\t'); ok('closed again, one stands on the last that is shown', (a, S('id')) == ('o9', 'o7'), (a, S('id')))
h.does('g\r', 700); hand.until(h, lambda: S('screen') == 'entry'); h.does('\x01y', 900); time.sleep(1.5); h.settle(); ok('one of the Top 5 that is answered leaves it, and the others move up', order() == T[1:] + ['h1'] and hand.entry(d, 'o8')['state'] == 'progress' and S('id') == 'o4', (order(), h.state()))
hand.store(d, 'end', 'o4'); ok('one that is ended too', order() == T[2:] + ['h1', 'h0'] and sorted(e['top'] for e in hand.entries(d) if e.get('top')) == list(range(1, 16)), order())
# The order is that of the phantom, and no card stands somewhere by its age.
def opened(): state = {e['id']: e['state'] for e in hand.entries(d)}; return [i for i in walk() if state.get(i) == 'open']
def rest(): return [i for i in opened() if i not in order() and i[0] != 'h']   # what stands under Open
def add(id, *a, **k): return hand.store(d, 'add', id, '--project', 'shop', '--title', f'What becomes of {id}?', '--kind', 'permission', '--summary', 'It is made up, and a yes costs nothing. A no costs nothing either.', '--yes', 'It is done.', '--no', 'It is not.', *a, inp='It is made up, all of it.', **k)
soon = lambda want: hand.until(h, lambda: rest() == want, 9)
h.does('g', 600)
for _ in range(30):
    if S('id') != 'o0': h.does('j', 120)
h.does('\t', 600); top('o2', '6'); ok('the phantom puts one before the others', soon(['o2', 'o0', 'o1', 'o6', 'o7', 'o9']), rest())
r = add('new', place=''); ok('a new card without a place is refused, and hears what is missing', r.returncode and '--before' in r.stderr and 'new' not in all_order(), r.stderr)
r = add('new', '--after', 'o2'); h.settle(1500); ok('with one it stands there', rest()[:3] == ['o2', 'new', 'o0'], (r.stderr, rest()))
was = all_order(); r = add('new', place=''); ok('one that is changed stays where it is', not r.returncode and all_order() == was, (r.stderr, all_order()))
r = add('also', '--before', 'nobody'); ok('and before one that is not there is refused', r.returncode and 'also' not in all_order(), r.stderr)
r = add('also', '--blocks', '--place', '99'); h.settle(1500); got = opened(); ok('a blocking one at the end is the last of its section, and above Open', got.index('h6') + 1 == got.index('also') == got.index('o2') - 1, got)
store = [e['id'] for e in json.loads(hand.store(d, 'cards').stdout) if e['state'] == 'open']; hand.until(h, lambda: False, 1); seen = opened(); ok('and the files say the same order as the screen', store[:len(seen)] == seen and len(seen) > 14, (store, seen))
h.kill(); h = hand.Hand(d, 65, 24); h.does('g', 600); n = lambda: int((re.search(r'^(\d+) more below', words(), re.M) or [0, 0])[1]); all = len([e for e in hand.entries(d) if e['state'] == 'open']); first = n(); h.shot(d / 'below.png')
ok('on a small screen the foot says how many more wait below', 0 < first < all, (first, all)); seen = [first]
for _ in range(30):
    if n(): h.does('\x1b[6~', 500); seen.append(n())
ok('a click on it, which sends PageDown, shows the next ones each time, until none is left', len(seen) > 2 and seen[-1] == 0 and seen == sorted(set(seen), reverse=True), seen); h.does('G', 900); ok('and none at the end', n() == 0, words())
h.kill(); print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

#!/usr/bin/env python3
"""The Top 5, and under it what holds up work and what is open: five of each, and all of them with Tab. Each stands in one place only."""
import json, shutil, sys, time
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
T = ['o8', 'o4', 'o3', 'h2', 'o5']; H = ['h0', 'h1', 'h3', 'h4', 'h5', 'h6']; O = ['o0', 'o1', 'o2', 'o6', 'o7']
card('o9', 30); O.append('o9')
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
h.does('g\t'); ok('Tab does nothing in the Top 5', S('id') == 'o8' and words().count('more') == 1)
h.does('jjjjj'); h.shot(d / 'lines.png'); h.does('\t', 600); h.shot(d / 'cards.png'); ok('Tab in Blocking makes cards of its lines', (d / 'lines.png').read_bytes() != (d / 'cards.png').read_bytes()); got = walk(); ok('and shows the same', got == T + H + O[:5], got)
h.does('G' + '\t'); got = walk(); ok('and in the next one', got == T + H + O, got)
h.kill(); h = hand.Hand(d, 65, 47); got = walk(); ok('a new start remembers it', got == T + H + O, got)
h.does('g' + 'j' * 16); a = S('id'); h.does('\t'); ok('closed again, one stands on the last that is shown', (a, S('id')) == ('o9', 'o7'), (a, S('id')))
h.does('gyo', 900); time.sleep(1.5); h.settle(); ok('one of the Top 5 that is answered leaves it, and the others move up', order() == T[1:] and hand.entry(d, 'o8')['state'] == 'progress' and S('id') == 'o4', (order(), h.state()))
hand.store(d, 'end', 'o4'); ok('one that is ended too', order() == T[2:] and [e['top'] for e in hand.entries(d) if e.get('top')] == [1, 2, 3], order())
h.kill(); print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

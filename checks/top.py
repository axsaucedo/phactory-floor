#!/usr/bin/env python3
"""One order over all that waits. Its first five are the Top 5, under them stands what holds up work, then what is open, and all of it is always shown. What is in progress shows five, and all
with Tab. Each stands in one place only, and when one is answered the next one is up in the same drawing. FLOOR_PIECE=1 plays a piece."""
import json, os, re, shutil, sys, time
import hand
d = hand.TMP / 'top' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more)
    if not good: bad.append(what)
now = time.time()
def card(id, n, **k): (d / f'{id}.md').write_text('It is made up.\n'); (d / f'{id}.json').write_text(json.dumps({'id': id, 'project': 'shop', 'title': f'What becomes of {id}?', 'asked': now - 9000 + n, 'holds': False, 'state': 'open', 'kind': 'decision', 'step': '', 'yes': 'It is done.', 'parts': [{'name': 'The question', 'file': f'{id}.md'}], **k}))
for n in range(7): card(f'h{n}', n, holds=True)
for n in range(9): card(f'o{n}', 20 + n)
P = [f'p{n}' for n in range(7)]; [card(p, 40 + n, state='progress') for n, p in enumerate(P)]
top = lambda *a: hand.store(d, 'top', *a); all_order = lambda: [e['id'] for e in hand.entries(d) if e['state'] == 'open']; order = lambda: all_order()[:5]
T = ['o8', 'o4', 'o3', 'h2', 'o5']; H = ['h1', 'h0', 'h3', 'h4', 'h5', 'h6']; O = ['o0', 'o1', 'o2', 'o6', 'o7', 'o9']   # one order: its first five, then what is left of the blocking ones, then the rest
S = lambda k: h.state().get(k)
def walk():
    """Each row, from the first to the last. Each key is waited for: on a full Mac the picture comes late, and what has not moved yet is not the end."""
    h.does('G', 400); hand.until(h, lambda: S('row') != '0', 5); h.settle(400); last = S('id'); h.does('g', 200); hand.until(h, lambda: S('row') == '0', 10); got = [S('id')]
    while got[-1] != last:
        h.does('j', 120)
        if not hand.until(h, lambda: S('id') != got[-1], 10): return got
        got.append(S('id'))
    h.does('j', 120); return got if S('id') == last else got + [S('id')]
words = lambda: (d / '.shown.txt').read_text()
# The order is that of the phantom, and no card stands somewhere by its age.
def opened(): state = {e['id']: e['state'] for e in hand.entries(d)}; return [i for i in walk() if state.get(i) == 'open']
def rest(): return [i for i in opened() if i not in order() and i[0] != 'h']   # what stands under Open
def add(id, *a, **k): return hand.store(d, 'add', id, '--project', 'shop', '--title', f'What becomes of {id}?', '--kind', 'permission', '--summary', 'It is made up, and a yes costs nothing. A no costs nothing either.', '--yes', 'It is done.', '--no', 'It is not.', *a, inp='It is made up, all of it.', **k)
soon = lambda want: hand.until(h, lambda: rest() == want, 9)

def the_first_five():
    global h
    for n, id in enumerate(('o3', 'h2', 'o4', 'o5', 'h1'), 1): top(id, str(n))
    ok('they stand in the order in which they were put there', order() == ['o3', 'h2', 'o4', 'o5', 'h1'], order())
    top('o8', '1'); ok('one at the first place pushes the fifth down', all_order()[:6] == ['o8', 'o3', 'h2', 'o4', 'o5', 'h1'], all_order())
    top('o4', '2'); ok('one of them changes its place', order() == ['o8', 'o4', 'o3', 'h2', 'o5'], order())
    top('o3', '7'); ok('one goes further down, and the sixth moves up', all_order()[:7] == ['o8', 'o4', 'h2', 'o5', 'h1', 'h0', 'o3'], all_order()); top('o3', '3')
    ok('a place is a number from 1 on', all('a place is a number, 1 or more' in top('o3', n).stderr for n in ('x', '0', '')) and order()[2] == 'o3', order())
    was = all_order(); card('o9', 30); ok('one that has no place yet begins right behind the first five', all_order() == was[:5] + ['o9'] + was[5:], all_order()); top('o9', '99')
    h = hand.Hand(d, 65, 47)
    W = T + H + O; got = walk(); ok('each stands once, the Top 5 first, then all that is blocking, then all that is open, and five of what is in progress', got == W + P[:5], got)
    more = lambda: re.findall(r'and \d+ more', words()); ok('only what is in progress says how many more there are', more() == ['and 2 more'], words())
    h.does('G', 400); ok('G goes to the last that is shown', hand.until(h, lambda: S('id') == P[4], 5), S('id')); ok('there Tab is at the foot', 'tab_show_all' in S('keys'), h.state())
    for n, name in ((0, 'the Top 5'), (5, 'Blocking'), (11, 'Open')):
        h.does('g' + 'j' * n, 300); hand.until(h, lambda: S('id') == W[n], 5); foot = S('keys'); h.does('\t', 600); ok(f'Tab does nothing in {name}, and is not at the foot', S('id') == W[n] and more() == ['and 2 more'] and 'tab' not in foot, (S('id'), foot, words()))
    h.does('G' + '\t', 400); got = walk(); ok('in what is in progress it shows all', got == W + P and not more(), got)
    h.kill(); h = hand.Hand(d, 65, 47); got = walk(); ok('a new start remembers it', got == W + P, got)
    h.does('G', 400); a = S('id'); h.does('\t', 400); ok('closed again, one stands on the last that is shown', (a, S('id')) == (P[6], P[4]), (a, S('id')))
    h.kill(); (d / '.wide').write_text('012'); h = hand.Hand(d, 65, 47); got = walk(); ok('what an older Floor kept hides nothing that waits', got == W + P[:5], got)
    h.does('v', 600); got = walk(); ok('as lines all that waits is there too', got == W + P[:5], got); h.does('v', 600)
    h.does('g\r', 700); hand.until(h, lambda: S('screen') == 'entry'); h.does('\x01y', 900); ok('one of the Top 5 that is answered leaves it, and the others move up', hand.until(h, gone := lambda: order() == T[1:] + ['h1'] and hand.entry(d, 'o8')['state'] == 'progress' and S('id') == 'o4') and (h.settle(), gone())[1], (order(), h.state()))
    hand.store(d, 'end', 'o4'); ok('one that is ended too', order() == T[2:] + ['h1', 'h0'] and len(all_order()) == len(set(all_order())) == 15, all_order())

def the_phantoms_order():
    h.does('g', 600); top('o2', '6'); ok('the phantom puts one before the others', soon(['o2', 'o0', 'o1', 'o6', 'o7', 'o9']), rest())
    r = add('new', place=''); ok('a new card without a place is refused, and hears what is missing', r.returncode and '--before' in r.stderr and 'new' not in all_order(), r.stderr)
    r = add('new', '--after', 'o2'); h.settle(1500); ok('with one it stands there', rest()[:3] == ['o2', 'new', 'o0'], (r.stderr, rest()))

def the_end_of_the_list():
    global h
    was = all_order(); r = add('new', place=''); ok('one that is changed stays where it is', not r.returncode and all_order() == was, (r.stderr, all_order()))
    r = add('also', '--before', 'nobody'); ok('and before one that is not there is refused', r.returncode and 'also' not in all_order(), r.stderr)
    r = add('also', '--blocks', '--place', '99'); h.settle(1500); got = opened(); ok('a blocking one at the end is the last of its section, and above Open', got.index('h6') + 1 == got.index('also') == got.index('o2') - 1, got)
    holds = {e['id'] for e in hand.entries(d) if e['holds']}; store = [l.split()[2] for l in hand.store(d, 'ls').stdout.split('\n') if l[:1].isdigit()]; store = store[:5] + [i for i in store[5:] if i in holds] + [i for i in store[5:] if i not in holds]; hand.until(h, lambda: False, 1); seen = opened(); ok('and board ls says the same order as the screen, which puts what is blocking first below the five', store[:len(seen)] == seen and len(seen) > 14, (store, seen))
    # The list goes on to the last row above its keys: no row counts what comes below, and no place of it leaves an empty end. Between 2 sections there are up to 2 empty rows.
    h.kill(); h = hand.Hand(d, 65, 24); h.does('g', 900); LAST = 22
    def empty(y): return not any(h.images[i][2].strip(b'\0') for i, *_ in h.rows.get(y, []) if i in h.images)
    def end(): return next((n for n in range(LAST) if not empty(LAST - n)), LAST)
    ends = [end()]; h.shot(d / 'below.png')
    for _ in range(80): h.does('\x1b[<65;320;600M', 100); ends.append(end())
    ok('at each step of the wheel the list goes on to the last row above its keys', len(h.images) > 9 and max(ends) <= 2, ends); ok('and no row counts what is below', not re.search(r'more below|cards? below', words()), words())
    h.does('g', 900); seen = [int(S('row'))]
    for _ in range(30):
        h.does('\x1b[6~', 500); seen.append(int(S('row')))
        if seen[-1] == seen[-2]: break
    h.does('G', 900); ok('PageDown goes on by a screen each time, to the last one', len(seen) > 3 and seen[:-1] == sorted(set(seen)) and seen[-1] == int(S('row')), (seen, S('row')))
    for _ in range(30): h.does('\x1b[5~', 300)
    ok('and PageUp back to the first', S('row') == '0', S('row'))
    h.kill()

# Seven cards, and the first one is answered: at no moment do fewer than five stand on top. Then a question on the screen of a session: it begins right
# behind them, and moves up like a card. Two floors one after the other say the same.
def seven_cards():
    global d
    d = hand.TMP / 'top' / 'seven' / 'board'; d.mkdir(parents=True); shown = d / '.shown.txt'; asks = d.parent / 'asks.json'; asks.write_text('[]')
    for n in range(7): card(f'c{n}', n, **({'top': 7 - n} if n else {'top': 7, 'holds': True}))
    ok('the cards from before keep the order that they had on the screen', all_order() == ['c6', 'c5', 'c4', 'c3', 'c2', 'c0', 'c1'], all_order())
    for n in range(7): top(f'c{n}', str(n + 1))
    def five(text): return [m for m in re.findall(r'^[> ] \S+ +Top 5 \w+, .*?: (?:.*?: )?What becomes of (\w+)\?', text, re.M)] + ['ASK' for l in text.split('\n') if ' Top 5' in l and 'What becomes' not in l]
    sock = d.parent / 's'; sock = sock if len(str(sock)) < 100 else __import__('pathlib').Path(f'/tmp/floor-top-{os.getpid()}.s'); hand.Ph(sock); more = {'PH_ASKS': str(asks), 'PH_SOCK': str(sock)}
    h = hand.Hand(d, 65, 60, **more); S = lambda k: h.state().get(k); hand.until(h, lambda: shown.exists() and five(shown.read_text()) == [f'c{n}' for n in range(5)]); ok('the first five are on top', five(shown.read_text()) == [f'c{n}' for n in range(5)], shown.read_text())
    h.does('g\r', 700); hand.until(h, lambda: S('screen') == 'entry'); h.calm(); h.send('\x01y'); seen, end = [], time.time() + 6
    while time.time() < end:
        h.take(20, quiet=20); t = shown.read_text()
        if 'the list' in t and (not seen or seen[-1] != five(t)): seen.append(five(t))
    ok('the first is answered, and the sixth is up at once: no list was drawn without it', seen == [['c1', 'c2', 'c3', 'c4', 'c5']], seen)
    now_asked = {'code': 'k3', 'pane': 'shop', 'name': 'the shop', 'about': '', 'folder': '/shop', 'asks': 'gh repo edit shop/lamps --visibility public', 'text': 'tool: Bash\nfolder: /shop\ncommand: gh repo edit shop/lamps --visibility public', 'since': int(now)}
    asks.write_text(json.dumps([now_asked])); six = lambda: [l.split()[2] for l in hand.store(d, 'ls').stdout.split('\n') if l[:1].isdigit() and 'question of a session' not in l]
    line = lambda: next((l.split()[0] for l in hand.store(d, 'ls').stdout.split('\n') if 'question of a session' in l), None)
    ok('a question of a session begins right behind the five', hand.until(h, lambda: line() == '6' and 'blocking, Claude Code asks' in shown.read_text()) and 'ASK' not in five(shown.read_text()), (line(), shown.read_text()))
    hand.store(d, 'end', 'c3'); want = ['c1', 'c2', 'c4', 'c5', 'ASK']; ok('and moves up as a card does', hand.until(h, lambda: five(shown.read_text()) == want) and hand.until(h, lambda: line() == '5'), (five(shown.read_text()), line()))
    h.kill(); shown.unlink(); h = hand.Hand(d, 65, 60, **more); ok('a new start says the same', hand.until(h, lambda: shown.exists() and five(shown.read_text()) == want) and line() == '5' and six() == ['c1', 'c2', 'c4', 'c5', 'c6'], (shown.read_text(), line(), six()))
    asks.write_text('[]'); ok('when the question is over it is in no order, and the next card is up', hand.until(h, lambda: five(shown.read_text()) == ['c1', 'c2', 'c4', 'c5', 'c6']) and hand.until(h, lambda: line() is None), (five(shown.read_text()), line()))
    h.kill(); sock.unlink(missing_ok=True)

# A piece that does not play what stands above it gets the same state by the same keys, without the checks and the walks.
def as_after_the_first_part():
    global h
    for n, id in enumerate(('o3', 'h2', 'o4', 'o5', 'h1'), 1): top(id, str(n))
    top('o8', '1'); top('o4', '2'); top('o3', '7'); top('o3', '3'); card('o9', 30); top('o9', '99')
    (d / '.wide').write_text('012'); h = hand.Hand(d, 65, 47); assert walk() == T + H + O + P[:5], S('id')
    h.does('g\r', 700); hand.until(h, lambda: S('screen') == 'entry'); h.does('\x01y', 900)
    assert hand.until(h, lambda: order() == T[1:] + ['h1'] and hand.entry(d, 'o8')['state'] == 'progress' and S('id') == 'o4'), (order(), h.state())
    h.settle(); hand.store(d, 'end', 'o4'); assert order() == T[2:] + ['h1', 'h0'], order()
def as_after_the_phantoms_order():
    as_after_the_first_part(); top('o2', '6'); r = add('new', '--after', 'o2'); assert not r.returncode, r.stderr
    h.settle(1500); assert soon(['o2', 'new', 'o0', 'o1', 'o6', 'o7', 'o9']), rest()

# The pieces, each about 2 minutes. Without a number all of them play, one after the other on the same floor.
PIECES = [(None, the_first_five), (as_after_the_first_part, the_phantoms_order), (as_after_the_phantoms_order, the_end_of_the_list), (None, seven_cards)]
hand.pieces(len(PIECES))
for above, part in [PIECES[hand.PIECE - 1]] if hand.PIECE else PIECES:
    if above and hand.PIECE: above()
    part()
if hand.PIECE in (1, 2): h.kill()   # the next part goes on with this floor, where all of them play
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

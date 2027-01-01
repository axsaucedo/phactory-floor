#!/usr/bin/env python3
"""A key or a click counts for the card that is shown: an answer counts once that card has stood on the screen for a moment, and else the words and marks stay and the Floor asks
for the key again. A right answer always goes, and a new list always comes. seen.py [CASE...], and FLOOR_PIECE=1 plays a piece."""
import base64, json, os, pathlib, shutil, signal, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import hand, mark
from mark import Floor
A = '\x01'; bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
click = lambda x, y: f'\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m'; NEW = 'Is the whole shop sold?'
def held(name, ids, on, change, key, page=False):
    """Nobody reads the picture of the Floor for a while. Meanwhile CHANGE is made, the new list is ready, and KEY comes."""
    f = Floor(name, ids); d = f.d; f.h.kill(); b = d.parent / 'bin'; b.mkdir(); slow, came, out, py = d.parent / 'slow', d.parent / 'came', d.parent / 'out', b / 'python3'
    py.write_text(f'#!/bin/sh\n[ "$2" = cards ] && [ -e {slow} ] || exec {sys.executable} "$@"\n{sys.executable} "$@" > {out}; sleep 3; cat {out}; touch {came}\n'); py.chmod(0o755)
    long = d.parent / 'long.md'; long.write_text('# Lamps\n' + '\nOne more of them.\n' * 90); page and f.add(on, '--file', f'Lamps={long}')
    h = f.h = hand.Hand(d, 65, 47, PATH=f'{b}:{hand.env(d)["PATH"]}'); f.st = h.state; f.to(on); page and h.does('\r', 700); h.settle(1500); key = key(f) if callable(key) else key
    slow.touch(); change(f, long); h.take(1500, until=b'never')
    for i in range(80):
        if h.unread() > 900: break   # the Floor stands still at its full screen, and KEY still has room behind these: nobody may read before it is sent
        h.send('Gg'[i % 2] if page else '\x1b[<65;300;700M\x1b[<64;300;700M'); time.sleep(.01)
    end = time.time() + 20
    while not came.exists() and time.time() < end: time.sleep(.05)
    time.sleep(.5); slow.unlink(); h.send(key); time.sleep(.2); h.settle(2500); time.sleep(1); return f
def asks_anew(f, long=None): f.add('b', *(['--file', f'Lamps={long}'] if long else []), title=NEW)
def shows(f, words=NEW, each=lambda: None):
    """Until that is drawn, and no longer."""
    end = time.time() + 20
    while words not in (f.d / '.shown.txt').read_text() and time.time() < end: each(); f.h.take(10, until=b'never')
def open_b(name, ids='abc'): f = Floor(name, list(ids)); f.to('b'); f.h.does('\r', 900); return f
def end(f): f.h.settle(1500); time.sleep(1); s = f.said(), f.st(); f.h.kill(); return s

def enter_in_list():
    f = held('enter', list('abcdef'), 'c', lambda f, _: hand.store(f.d, 'end', 'c'), '\r'); s = f.st(); ok('Enter opens the card that has the mark on the screen, or none', s.get('screen') == 'overview' or s.get('id') == 'c', s); f.h.kill()
def click_in_list():
    f = held('click', list('abcdef'), 'a', lambda f, _: hand.store(f.d, 'end', 'b'), lambda f: click(*f.nos()[2])); said, s = end(f); ok('a click on a No in the list is for the card that is shown there, or for none', said <= {'c'}, (said, s))
def click_title():
    f = held('title', list('abcdef'), 'a', lambda f, _: hand.store(f.d, 'end', 'b'), lambda f: click(200, f.nos()[2][1])); s = f.st(); ok('a click on a card in the list opens the one that is shown there, or none', s.get('screen') == 'overview' or s.get('id') == 'c', s); f.h.kill()
def yes_on_page():
    f = held('page', list('abc'), 'b', asks_anew, A + 'y', page=True); said, s = end(f); ok('a yes on an open card is for the question that is shown', not said, (said, s))
def click_on_page():
    f = held('page-click', list('abc'), 'b', asks_anew, click(950, 76), page=True); said, s = end(f); ok('and so is a click on its No', not said, (said, s))
def other_opens():
    f = open_b('opens'); f.h.does(A, 200); (f.d / '.open').write_text(hand.entry(f.d, 'c')['short']); shows(f, ' c, Permission'); f.h.send('y' + A + 'y'); said, s = end(f); ok('a card that opens by its ID is answered once it is shown', not said and s.get('id') == 'c', (said, s))
def card_moves():
    f = held('moves', list('abcdef'), 'd', lambda f, _: (hand.store(f.d, 'end', 'a'), hand.store(f.d, 'end', 'b')), A + 'y', page=True); said, s = end(f); ok('a card whose place in the list changes has its own answer, or none', said <= {'d'}, (said, s))
def card_ends():
    f = held('ends', list('abcd'), 'b', lambda f, _: hand.store(f.d, 'end', 'b'), A + 'y', page=True); said, s = end(f); ok('the answer to a card that is settled goes to no other', said <= {'b'}, (said, s))
    f = held('ends-ahead', list('abcd'), 'b', lambda f, _: hand.store(f.d, 'end', 'b'), '\r' + A + 'y'); said, s = end(f); ok('also with Enter before it', said <= {'b'}, (said, s))
def lead():
    f = open_b('lead'); asks_anew(f); shows(f, each=lambda: f.st().get('lit') == '1' or (f.h.send(A), f.h.take(60, until=b'never'))); f.h.take(900, until=b'never'); f.h.send('y'); said, s = end(f); ok('C-a is for the question that it was pressed on', not said and s.get('lit') == '0', (said, s))
def just_drawn():
    f = open_b('just'); f.h.does('C', 300); f.h.does('only by day', 200); f.h.does('\r', 700); asks_anew(f); shows(f); f.h.send(A + 'y'); f.h.settle(700); s = f.st(); ok('an answer counts once the card has stood for a moment: before that it says so, and the comment stays', not f.said() and 'look_again' in s.get('bar', '') and s.get('drafts') == '1', (f.said(), s))
    f.h.does(A + 'y', 900); ok('and pressed once more it goes', f.answered(1) and f.said() == {'b'}, f.st()); f.h.kill()
def ahead():
    f = Floor('ahead', list('abcd')); f.to('b'); f.h.send('\r' + A + 'y'); said, s = end(f); ok('Enter and a yes in one go: the card opens, and is answered once it is shown', not said and s.get('id') == 'b' and s.get('screen') == 'entry', (said, s))
    f = open_b('twice', 'abcd'); f.h.send((A + 'y') * 2); said, s = end(f); ok('a yes twice in one go answers one card', said == {'b'}, (said, s))
    f = open_b('next', 'abcd'); f.h.does('C', 300); f.h.does('only once', 200); f.h.does('\r', 700); f.h.send(A + 'O' + A + 'y'); said, s = end(f); ok('C-a O and a yes in one go: the next card is answered once it is shown', said <= {'b'}, (said, s))
    f = Floor('double', list('abcdef')); at = f.nos()[1]; f.h.send(click(*at) * 2); said, s = end(f); ok('a double click on a No in the list answers one card', said == {'b'}, (said, s))
def clicks():
    for ms in (100, 400, 700):
        f = Floor(f'clicks-{ms}', list('abcdef')); at = f.nos()[1]; f.h.send(click(*at)); f.h.take(ms, until=b'never'); f.h.send(click(*at)); said, s = end(f); ok(f'a second click on the same place after {ms} ms answers no other card', said == {'b'}, (said, s))
def clicks_on():
    f = Floor('clicks-on', list('abcdef')); all = f.nos(); f.h.send(click(*all[1])); f.answered(1); f.h.take(350, until=b'never'); x, y = all[2]; f.h.send(f'\x1b[<35;{x};{y - 9}M' + click(x, y)); ok('one on another card counts, once the pointer has moved there', f.answered(2) and f.said() == {'b', 'd'}, (f.said(), f.st()))
    f.h.settle(1500); f.h.send(click(x, y)); ok('and one on the same place after a calm moment', f.answered(3) and f.said() == {'b', 'd', 'e'}, (f.said(), f.st())); f.h.kill()
def session():
    """The question of a session that waits, and of an agent. ph is a stand-in."""
    d = hand.TMP / 'seen-session' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); rows, ls, asks, ph = (d.parent / n for n in ('rows.json', 'ls.json', 'asks.json', 'ph')); ls.write_text('[]'); ph.write_text(f'#!/bin/sh\n[ "$1" = waiting ] && cat {rows}; [ "$1" = ls ] && cat {ls}; exit 0\n'); ph.chmod(0o755)
    def put(p, x): t = p.with_suffix('.new'); t.write_text(json.dumps(x)); t.replace(p)
    waits = lambda words: put(rows, [{'n': 1, 'pane': 'docs', 'who': 'docs', 'state': 'blocked', 'message': words, 'kind': 'needs', 'group': 'holds', 'waiting_since': time.time() - 60, 'about': 'the garden', 'yes': 'it is so', 'no': 'it is not'}])
    q = lambda code, text, since: {'code': code, 'pane': 'shop', 'name': 'the shop', 'about': 'The lamps', 'folder': '/shop', 'asks': text, 'text': f'Bash\n\t{text}', 'since': since}
    waits('Is the old sign to go?'); put(asks, []); sock = pathlib.Path(f'/tmp/floor-seen-{os.getpid()}.s'); srv = hand.Ph(sock); sent = lambda: [g[1]['op'] for g in srv.got if g[1].get('text') in ('yes', 'no')]
    class F: pass
    f = F(); f.d = d; h = f.h = hand.Hand(d, 65, 47, PH_NOTES=str(d / 'notes'), PH_BIN=str(ph), PH_ASKS=str(asks), PH_SOCK=str(sock)); shown = lambda w: hand.until(h, lambda: w in (d / '.shown.txt').read_text())
    shown('Is the old sign'); h.to('wait-docs'); h.does('\r', 900); waits('Is the garden sold?'); shows(f, 'Is the garden'); h.send(A + 'y'); h.settle(1500); ok('a yes to a session that waits is for the question that is shown', not sent() and h.state().get('id') == 'wait-docs', (sent(), h.state()))
    h.does(A + 'y', 900); ok('and then it goes', hand.until(h, lambda: sent() == ['enter']), (sent(), h.state())); srv.got.clear()
    h.state().get('screen') == 'entry' and h.does('\x7f', 700); put(asks, [q('k1', 'gh repo view shop/lamps', 1000)]); shown('Claude Code asks'); h.to('ask-k1'); h.does('\r', 900); put(asks, [q('k2', 'gh repo delete shop/lamps', 2000)]); hand.until(h, lambda: 'over' in h.state().get('bar', '')); h.send(A + 'y'); h.settle(1500); ok('a yes to an agent is for the question that is shown', not sent(), (sent(), h.state()))
    h.does('\x7f', 700); shown('shop/lamps'); h.to('ask-k2'); h.calm(); h.send('\r' + A + 'y'); h.settle(1500); ok('and counts once that is shown', hand.until(h, lambda: h.state().get('screen') == 'entry') and not sent() and h.state().get('id', '').startswith('ask-k2'), (sent(), h.state())); h.does(A + 'y', 900); ok('and then goes too', hand.until(h, lambda: sent() == ['answer']), (sent(), h.state())); line = lambda: (d / '.pressed').read_text().splitlines()[-1]; hand.until(h, lambda: 'went out' in line()); ok('its line in .pressed has a number for the question, and none of its text', len(json.loads(line())['asked_as']) == 16 and not any(w in line() for w in ('delete', 'lamps')), line()); h.kill(); sock.unlink(missing_ok=True)
def by_ph():
    """The letters as ph hands them over, by signs of its own."""
    asks = hand.TMP / 'seen-by-ph.json'; asks.parent.mkdir(parents=True, exist_ok=True); asks.write_text('[]'); sock = pathlib.Path(f'/tmp/floor-seen-{os.getpid()}.s'); srv = hand.Ph(sock); srv.then = lambda j: srv.reply.update(text=base64.b64decode(j.get('data', '')).decode()); sign = lambda c: f'\x1b[9{ord(c):03}~'
    f = Floor('by-ph', list('abc')); f.h.kill(); h = f.h = hand.Hand(f.d, 65, 47, PH_ASKS=str(asks), PH_SOCK=str(sock)); f.st = h.state; f.to('b'); h.does('\r', 900); hand.until(h, lambda: 'C-a_answer' in h.state().get('keys', ''))
    h.does(sign(A), 300); lit = f.st().get('lit'); asks_anew(f); shows(f); h.send(sign('y')); h.settle(1500); ok('handed over by ph, a letter is for the question that C-a was pressed on', lit == '1' and not f.said(), (lit, f.said(), f.st()))
    asks_anew(f); f.add('b', title='And what becomes of b now?'); shows(f, 'becomes of b now'); h.send(sign(A) + sign('y')); h.settle(1500); ok('and counts once the card is shown', not f.said(), (f.said(), f.st())); h.does(sign(A) + sign('y'), 900); ok('and then it goes', f.answered(1) and f.said() == {'b'}, f.st()); h.kill(); sock.unlink(missing_ok=True)
def right_ones():
    f = open_b('right', 'abcde'); f.h.does(A + 'y', 900); f.answered(1); ok('a yes on the card that is shown goes', f.said() == {'b'}, f.said())
    f.to('c'); f.h.does('\r', 900); f.add('d', title='And what becomes of d now?'); time.sleep(.2); f.h.settle(2500); f.h.does(A + 'y', 900); f.answered(2); ok('also after another card has changed', f.said() == {'b', 'c'}, f.said()); f.h.settle(1500)
    f.h.does(click(*f.nos()[0]), 900); f.answered(3); ok('and a click on a No in the list', len(f.said()) == 3, f.said()); f.h.settle(1500)
    f.to('e'); f.h.does('\r', 100); f.h.take(450, until=b'never')
    for i in range(6): f.h.send('jk'[i % 2]); f.h.take(60, until=b'never')
    f.h.send(A + 'y'); ok('a card that is only drawn again has stood on: its yes goes at once', f.answered(4) and 'e' in f.said(), (f.said(), f.st())); f.h.kill()
def resized():
    f = open_b('resized'); size = lambda c: hand.fcntl.ioctl(f.h.fd, hand.termios.TIOCSWINSZ, hand.struct.pack('HHHH', 47, c, 0, 0)); was = f.st().get('pics'); size(80); os.kill(f.h.pid, signal.SIGWINCH); hand.until(f.h, lambda: f.st().get('pics') != was); f.h.send(A + 'y'); said, s = end(f); ok('in a window of another size a card is answered once it has stood there', not said and s.get('id') == 'b', (said, s))
def neighbour():
    """Another card changes each half second."""
    f = Floor('neighbour', list('abcdef')); at = f.nos()[1]; on = True; f.h.send(f'\x1b[<35;{at[0]};{at[1]}M')
    def writes(n=0):
        while on: n += 1; f.add('f', title=f'What becomes of f, for the {n}th time?'); time.sleep(.5)
    t = threading.Thread(target=writes); t.start(); shows(f, 'for the 2th time'); f.h.take(900, until=b'never'); f.h.send(click(*at)); ok('a click on a card that stands still goes while another one changes', f.answered(1) and f.said() == {'b'}, (f.said(), f.st()))
    f.to('c'); f.h.send('\r'); hand.until(f.h, lambda: f.st().get('screen') == 'entry'); f.h.take(900, until=b'never'); f.h.send(A + 'y'); ok('and a yes on an open one', f.answered(2) and f.said() == {'b', 'c'}, (f.said(), f.st())); on = False; t.join(); f.h.kill()
def wheel():
    f = Floor('wheel', list('abc')); f.add('b', *[w for q in ('One', 'Two', 'Three', 'Four', 'Five') for w in ('--ask', f'{q} of the lamps')]); f.h.settle(2500); f.to('b'); f.h.does('\r', 900); f.h.settle(1500); x, y = 950, 317; each = lambda: [bool(q) for q in hand.entry(f.d, 'b')['answer'].get('each') or []]
    f.h.does(click(x, y), 1200); first = each(); f.h.does(click(x, y), 1200); f.h.send(f'\x1b[<65;{x};{y}M' + click(x, y)); f.h.settle(1500); ok('a click on one of several questions is for the one that is shown there', any(first) and (each() == first or not any(each())), (first, each(), f.st())); f.h.kill()
def keeps_coming():
    f = Floor('coming', mark.MANY); on = True
    def types():
        while on: f.h.send('jk'); time.sleep(.001)
    t = threading.Thread(target=types); t.start(); f.add('new', '--place', '2', title=NEW); began = time.time(); shows(f); took = time.time() - began; on = False; t.join(); ok('a new list comes also while keys keep coming', took < 12, f'{took:.0f} s'); f.h.kill()
def pressed():
    f = open_b('pressed'); p = f.d / '.pressed'; p.write_text('{}\n' * 2100); f.h.does('C', 300); f.h.does('only by day', 200); f.h.does('\r', 700); asks_anew(f); shows(f); f.h.send(A + 'y'); f.h.settle(900); f.h.does(A + 'y', 900); f.answered(1); hand.until(f.h, lambda: 'went out' in p.read_text()); all = [json.loads(l) for l in p.read_text().splitlines()]; e = hand.entry(f.d, 'b')
    ok('each key that answers has its line: what was pressed, on what, and whether it went out', [(l['key'], l['id'], l['short'], l['asked_as'], l['title'], l['is']) for l in all[-2:]] == [('C-a y', 'b', e['short'], e['asked_as'], NEW, i) for i in ('held back', 'went out')] and all[-2]['stood_ms'] < 300 <= all[-1]['stood_ms'], all[-2:])
    ok('with the time in UTC, and no word of a comment', all[-1]['at'][:16] in [time.strftime('%Y-%m-%dT%H:%M', time.gmtime(time.time() - s)) for s in (0, 60)] and all[-1]['at'][19] == '.' and 'only by day' not in p.read_text(), all[-1]); ok('and about 2000 lines are kept', 2000 <= len(all) < 2100, len(all)); f.h.kill()
def whole_files():
    f = Floor('whole', mark.MANY); on = True; none = {f.h.state_file: 0, f.d / '.shown.txt': 0}
    def look():
        while on:
            for p in none: none[p] += os.stat(p).st_size == 0
    t = threading.Thread(target=look); t.start()
    for i in range(150): f.h.send('jk'[i // 7 % 2]); f.h.take(40, until=b'never')
    on = False; t.join(); ok('what the Floor writes for others is whole at each moment', not any(none.values()), {p.name: n for p, n in none.items()}); f.h.kill()
def walks():
    f = Floor('walks', mark.MANY); f.to('c03'); os.kill(f.h.pid, signal.SIGSTOP); threading.Timer(1.5, os.kill, (f.h.pid, signal.SIGCONT)).start(); f.to('c03'); time.sleep(2); f.h.settle(); ok('a check that walks to a row stands on it, however slow the Floor is', f.at()[0] == 'c03', f.at()); f.h.kill()
CASES = {f.__name__: f for f in (session, enter_in_list, click_in_list, click_title, yes_on_page, click_on_page, other_opens, card_moves, card_ends, lead, just_drawn, ahead, clicks, clicks_on, by_ph, right_ones, resized, neighbour, wheel, keeps_coming, pressed, whole_files, walks)}
if __name__ == '__main__':
    if case := os.environ.get('CASE'): CASES[case](); sys.exit(bool(bad))
    def one(c): r = subprocess.run([sys.executable, __file__], env={**os.environ, 'CASE': c}, capture_output=True, text=True); print((r.stdout + r.stderr[-900:]).strip(), flush=True); return c if r.returncode else None
    names = sys.argv[1:] or list(CASES)
    hand.pieces(3)
    if hand.PIECE: names = [names[i::3] for i in range(3)][hand.PIECE - 1]   # every third, so that the 3 pieces take about as long
    with ThreadPoolExecutor(4) as ex: bad = [c for c in ex.map(one, names) if c]
    print('failed:', ', '.join(bad) if bad else 'none'); sys.exit(bool(bad))

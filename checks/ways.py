#!/usr/bin/env python3
"""A card that offers several ways takes the advised one with y. With a comment beside that yes it asks once more which of the two is meant,
and nothing goes out before that. Each answer to it, any other key, and the cards that do not ask."""
import shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand
S = 'The lamp can hang in three places, and the first two cost less than the third.'
def start(name, cols=65):
    d = hand.TMP / f'ways-{name}' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True)
    r = hand.store(d, 'add', 'lamp', '--project', 'shop', '--title', 'Where does the lamp hang?', '--kind', 'decision', '--yes', 'It hangs in the window.', '--no', 'It stays in its box.', *([] if name == 'plain' else ['--ways', 'way 3']), '--summary', S, inp='In the window, at the door or over the till?')
    assert not r.returncode, r.stderr
    return hand.Hand(d, cols, 40), d, lambda: (d / 'sent-to-the-phantom.txt').read_text() if (d / 'sent-to-the-phantom.txt').exists() else ''
def until(h, f, s=12):
    end = time.time() + s
    while not f() and time.time() < end: h.take(80, quiet=80)
    return bool(f())
def ways(name):
    bad = []
    def ok(what, good, more=''):
        print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
        if not good: bad.append(what)
    if name == 'store':
        d = hand.TMP / 'ways-store' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True)
        add = lambda *a, text='Which way is it, of these?', s=S: hand.store(d, 'add', 'lamp', '--project', 'shop', '--title', 'Where does the lamp hang?', '--kind', 'decision', '--yes', 'In the window.', '--no', 'In its box.', '--summary', s, *a, inp=text)
        r = add(s=S + ' Way 1 is the door, way 2 is the till.'); ok('a card with ways that does not say which one y takes is refused', r.returncode and '--ways' in r.stderr, r.stderr)
        ok('and taken once it says it', not add('--ways', 'way 2', s=S + ' Way 1 is the door, way 2 is the till.').returncode); ok('one with no ways needs nothing', not add().returncode)
        ok('not together with --ask', add('--ways', 'way 1', '--ask', 'one', '--ask', 'two').returncode); return bad
    h, d, sent = start(name, 38 if name == 'comment' else 65); comment = lambda: [c for k in ('comments', 'whole') for c in hand.entry(d, 'lamp')['answer'][k]]
    h.does('\r', 700); until(h, lambda: h.state().get('screen') == 'entry'); h.does('y', 400)
    if name != 'alone': h.does('C', 400); until(h, lambda: h.state().get('editing') == '1'); h.does('the door is better', 300); h.does('\r', 700); until(h, lambda: h.state().get('editing') == '0'); until(h, comment)
    if name == 'list': h.does('\x7f', 700); until(h, lambda: h.state().get('screen') == 'overview')
    time.sleep(.5); h.does('o', 900)
    if name in ('alone', 'plain'): ok('it goes out at once ' + ('with no comment beside the yes' if name == 'alone' else 'from a card without ways'), until(h, lambda: 'Yes: It hangs' in sent()), sent()); h.kill(); return bad
    time.sleep(1); ok('nothing goes out before the question is answered', sent() == '' and h.state().get('screen') == 'entry', (sent(), h.state())); h.shot(hand.TMP / f'ways-{name}.png')
    if name == 'other':
        h.does('j', 500); time.sleep(1); ok('any other key sends nothing', sent() == ''); h.does('y', 500); time.sleep(1); ok('and a y after it only takes the yes back', sent() == '' and not (hand.entry(d, 'lamp')['answer'].get('yes') or {}).get('sent'), sent())
        ok('the comment is still there', [c['text'] for c in comment()] == ['the door is better'], comment()); h.does('o', 900); ok('and goes out alone', until(h, lambda: 'the door is better' in sent()) and 'Yes:' not in sent(), sent())
    else:
        h.does('y' if name == 'yes' else 'c', 900); ok('then the comment goes out', until(h, lambda: 'the door is better' in sent()), sent())
        ok('with the yes' if name == 'yes' else 'without the yes', ('Yes: It hangs' in sent()) == (name == 'yes'), sent()); ok('once', sent().count('the door is better') == 1, sent())
        ok('and the card is in progress', until(h, lambda: hand.entry(d, 'lamp')['state'] == 'progress'))
    h.kill(); return bad
CASES = ('store', 'yes', 'comment', 'list', 'other', 'alone', 'plain')
if __name__ == '__main__':
    if len(sys.argv) > 1: sys.exit(bool(ways(sys.argv[1])))
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); print((f'-- {n}\n' + r.stdout + r.stderr[-900:]).strip(), flush=True); return n if r.returncode else None
    with ThreadPoolExecutor(3) as ex: bad = [n for n in ex.map(one, CASES) if n]
    print('failed:', ', '.join(bad) if bad else 'none'); sys.exit(bool(bad))

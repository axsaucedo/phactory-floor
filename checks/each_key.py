#!/usr/bin/env python3
"""Each key, click and paste that at_once.py does not press changes the screen. One program takes many of them, one after the other, so this lasts
seconds. The time ends when both are there: the first thing that comes back, and what that key is for. As in at_once.py it is red only if nothing comes, and make slower judges the time. The list of all keys is in each_key.md."""
import json, os, pathlib, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand
LIMIT = 2000   # then nothing has come, as in slower.py
# Escape as a terminal sends it once the Floor has asked for keys that cannot be taken for the begin of another. A bare one waits 100 ms for what may follow.
DOWN, RIGHT, ESC = '\x1b[B', '\x1b[C', '\x1b[27u'
def click(x, y): return f'\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m'
def is_(k, v): return lambda a, b: b.get(k) == v
def other(k): return lambda a, b: k in b and b[k] != a.get(k)
def has(k, v): return lambda a, b: v in b.get(k, '')
def text(f): return f.read_text() if f.exists() else ''

def press(h, key, so, draws=True):
    """ms from the key until something has come back and it is so. DRAWS is off where the change is made by ph, and nothing of ours is drawn."""
    while hand.select.select([h.fd], [], [], .3)[0]: os.read(h.fd, 1 << 16)
    was = h.state(); t = time.time(); h.send(key); drew = not draws
    while time.time() < t + 5:
        if hand.select.select([h.fd], [], [], .001)[0]:
            drew = True
            if b'\x1b[c' in os.read(h.fd, 1 << 16): os.write(h.fd, hand.ANSWERS)   # before the whole screen is drawn anew it asks the terminal, which answers at once
        if drew and so(was, h.state()): return round((time.time() - t) * 1000)
    return 5000

def fresh(name): d = hand.TMP / name / 'board'; shutil.rmtree(d.parent, ignore_errors=True); subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True); return d
def program(f, does): f.write_text('#!/bin/sh\n' + does); f.chmod(0o755); return str(f)

# Each gives its program, and then what is pressed before, the name, the key, and what is so once it is done.
def the_list():
    d = fresh('list'); at = d.parent; log = at / 'log'; shown = lambda: text(d / '.shown.txt'); (d / '.wide').write_text('0123')
    for n in range(12): (d / f'more{n}.json').write_text(json.dumps({**json.loads((d / 'logo.json').read_text()), 'id': f'more{n}', 'title': f'Which lamp hangs on hook {n}?'}))
    # The map and the metrics: they say that they have begun, and any key ends them. The strip is a picture of one colour.
    opens = f'was=$(stty -g); stty -icanon -echo min 1; echo "$0" >> {log}; head -c 1 > /dev/null; stty "$was"\n'
    strip = '''[ "$1" = can ] && exit 0
if [ "$1" = strip ]; then head -c $(($2 * $3 * 4)) /dev/zero > "$4.rgba"; echo '{"left":0,"right":0,"number":{"left":0,"right":0,"words":[]},"points":[]}' > "$4.new"; mv "$4.new" "$4.json"; exit 0; fi
'''
    h = hand.Hand(d, 100, 40, pictures=False, PH_GRAPH=program(at / 'map', opens), BOARD_METRICS=program(at / 'metrics', strip + opens))
    hand.until(h, lambda: h.state().get('drawn') == '1' and h.state().get('entries') == '15'); h.does('g'); wheel = lambda b: f'\x1b[<{b};500;800M'
    begun = lambda who: lambda a, b: f'/{who}\n' in text(log)
    return h, [('j', 'up in the list', 'k', other('id')), ('', 'the last card', 'G', other('id')), ('', 'the first card', 'g', other('id')), ('', 'half a page down in the list', '\x04', other('id')), ('', 'half a page up in the list', '\x15', other('id')),
        ('', 'the wheel down in the list', wheel(65), other('list')), ('', 'the wheel up in the list', wheel(64), other('list')),
        ('g', 'the strip gets small', 'p', is_('pace', '2')), ('', 'the strip gets large', 'p', is_('pace', '7')), ('', 'all keys', '?', lambda a, b: 'the keys are shown' in shown()), ('', 'back from all keys', '?', lambda a, b: '\nthe list\n' in shown()),
        ('w', 'from the work to the Floor', 'f', is_('screen', 'overview')), ('w', 'back from the work', '\x7f', is_('screen', 'overview')), ('', 'a click on the row of keys', click(232, 1310), is_('screen', 'work')),
        # How soon another program draws is its own affair: here the time ends when the Floor has left the screen to it.
        ('f', 'the map', 'm', lambda a, b: True), (None, '', '', begun('map')), ('x', 'the metrics', 's', lambda a, b: True), (None, '', '', begun('metrics')), ('x', 'the end', 'q', lambda a, b: True)]
def a_card():
    d = fresh('card'); (d / 'logo.md').write_text('# Which lantern?\n\nTake [the one](other.md) or [the other lantern](third.md).\n\n' + ''.join(f'Lantern {n} hangs over the door.\n\n' for n in range(60))); (d / 'other.md').write_text('# The one\n\nIt is here.\n')
    px = lambda b, col, row, end='M': f'\x1b[<{b};{col * 16};{row * 33}{end}'; wheel = lambda b: f'\x1b[<{b};500;800M'; drag = px(0, 10, 16) + px(32, 40, 18) + px(0, 40, 18, 'm')
    words = lambda a, b: 'too small' in text(d / '.typed/logo.json') + text(d / 'logo.answer.json')
    h = hand.Hand(d, 100, 40, pictures=False); h.does('g'); h.does('\r', 700)
    return h, [('', 'the next link', DOWN, has('keys', 'open_the_link')), ('', 'a link opens', '\r', is_('home', '0')), ('', 'back from a link', '\x7f', is_('home', '1')),
        ('gg', 'the wheel down on a card', wheel(65), lambda a, b: other('up')(a, b) or other('line')(a, b)), ('', 'the wheel up on a card', wheel(64), lambda a, b: other('up')(a, b) or other('line')(a, b)),
        ('', 'the end of a card', 'G', other('line')), ('', 'the top of a card', 'gg', other('line')), ('', 'a click on a line', click(160, 660), other('line')),
        ('', 'the cursor', 'e', has('keys', 'back_to_reading')), ('', 'Escape ends the cursor', ESC, lambda a, b: 'back_to_reading' not in b.get('keys', 'back_to_reading')),
        ('', 'marking begins', 'v', is_('leads', 'Escape')), ('', 'Escape ends what is marked', ESC, is_('leads', 'none')), ('gg', 'words are dragged over', drag, is_('leads', 'Escape')),
        (ESC + '/la', 'Escape ends a search', ESC, is_('leads', 'none')), ('gg', 'a comment on the whole card', 'C', is_('editing', '1')), ('', 'a paste into a comment', '\x1b[200~too small\x1b[201~', words),
        ('', 'Escape in a comment', ESC, lambda a, b: True), (ESC, 'a click on the way back', click(40, 60), is_('screen', 'overview'))]
def several():
    d = fresh('several'); r = hand.store(d, 'add', 'three', '--project', 'shop', '--title', 'What becomes of the three?', '--kind', 'permission', '--summary', 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.', '--yes', 'All three go out.', '--no', 'All three stay here.', '--ask', 'The shop opens', '--ask', 'The page is pushed', '--ask', 'The sign is hung'); assert not r.returncode, r.stderr
    h = hand.Hand(d, 100, 40, pictures=False); h.to('three'); h.does('\r', 700); part = has('bar', '1_of_3_answered')
    return h, [('', 'an arrow to the answers', RIGHT, is_('at', 'yes')), ('', 'an arrow to No', RIGHT, is_('at', 'no')), ('', 'an arrow to 1 of several', DOWN, is_('at', 'yes0')), ('', 'yes to 1 of several', '\x01y', part),
        (DOWN, 'Enter on 1 of several', '\r', has('bar', '2_of_3_answered')), ('', 'the way back through the parts', '\x1b[Z', other('at'))]
def beside():
    d = fresh('beside'); at = d.parent; went, asks = at / 'went', at / 'asks.json'; sock = pathlib.Path(f'/tmp/floor-each-{os.getpid()}.s'); ph = hand.Ph(sock)
    long = 'tool: Bash\nfolder: /shop\ncommand: cd /shop; ' + ''.join(f'echo {i} is fine; ' for i in range(60)) + 'git push origin main; ls'
    asks.write_text(json.dumps([{'code': 'u9', 'pane': 'shop', 'name': 'the shop', 'about': 'The lamps go out', 'folder': '/shop', 'asks': 'approve Bash: x', 'text': long, 'since': 7000}]))
    cli = program(at / 'ph', f'[ "$1" = ls ] && echo \'[{{"pane":"shop","state":"idle","about":""}}]\'\n[ "$1" = waiting ] && echo "[]"\n[ "$1" = focus ] && echo "$2" >> {went}\nexit 0\n')
    h = hand.Hand(d, 100, 40, pictures=False, PH_ASKS=str(asks), PH_SOCK=str(sock), PH_BIN=cli, PH_NOTES=str(at / 'notes'), PH_DIR=str(at)); h.ends = lambda: (ph.s.close(), sock.unlink(missing_ok=True))
    hand.until(h, lambda: 'push to origin?' in text(d / '.shown.txt')); h.to('ask'); page = lambda: ''.join(p.read_text() for p in (d / '.pages').glob('ask-*.md')); n = lambda who: text(went).split('\n').count(who); shop = lambda k: lambda a, b: n('shop') == k
    return h, [('', 'to a tab from the list', 't', has('bar', 'to_its_tab')), (None, '', '', shop(1)), ('\r', 'to a tab from a card', 't', has('bar', 'to_its_tab')), (None, '', '', shop(2)),
        # The j before it takes the words at the foot away, so what comes back first is the page itself.
        ('j', 'all of a long command', 'a', lambda a, b: 'echo 7 is fine;' in page()), ('\x7f', 'over to the phantom', 'q', lambda a, b: n('phantom') == 1, False)]

def play(group):
    """All of a group, up to three times, until the quickest of each is quick enough."""
    best, last = {}, ''
    for _ in range(1 if hand.TIMES else 3):
        h, all = group()
        try:
            for before, name, key, so, *draws in all:
                # Without a key only what the one before has set going is waited for, and it has to come.
                if before is None:
                    if not hand.until(h, lambda: so({}, h.state()), 9): best[last] = 5000
                    continue
                if before: h.does(before, 300)
                last = name; best[name] = min(best.get(name, 5000), press(h, key, so, *draws))
        finally: h.kill(); getattr(h, 'ends', lambda: None)()
        if all_quick(best): break
    return best
def all_quick(best): return all(t <= LIMIT for t in best.values())
if __name__ == '__main__':
    groups = {f.__name__: f for f in (the_list, a_card, several, beside)}
    if len(sys.argv) > 1: print(json.dumps(play(groups[sys.argv[1]]))); sys.exit()
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); return json.loads(r.stdout.strip().split('\n')[-1]) if r.returncode == 0 else {f'{n} broke off: {r.stderr[-600:]}': 5000}
    with ThreadPoolExecutor(4) as pool: took = {n: t for best in pool.map(one, groups) for n, t in best.items()}
    if hand.TIMES: [print(f'ok   {n}: {t} ms') for n, t in took.items()]; sys.exit()
    bad = [n for n, t in took.items() if t > LIMIT]
    for n, t in took.items(): print('FAIL' if n in bad else 'ok  ', n, f'{t} ms')
    print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

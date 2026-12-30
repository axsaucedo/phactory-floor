#!/usr/bin/env python3
"""One key for each thing, what it says when it fails, and the yes and no of the card in every state of an entry. Each case has a board of its own, six at a time."""
import shutil, subprocess, sys, time, zlib
from multiprocessing import get_context
import hand
def px(b, col, row, end='M'): return f'\x1b[<{b};{col * 16};{row * 33}{end}'
DRAG = [px(0, 10, 16), px(32, 40, 18), px(0, 40, 18, 'm')]
# What was pressed before, and whether the y and the n are the card's then. Where not, the card says which key leads there.
STATES = {'at once': ([], 1), 'after l, e and other keys that go sideways': (['e', 'l', '$'], 1), 'after a search': (['/', 'lantern', '\r'], 1), 'after a comment': (['\r', 'abc', '\r'], 1),
    'after a comment on a selection': (['v', 'j', '\r', 'abc', '\r'], 1), 'after a comment on a drag': (DRAG + ['\r', 'abc', '\r'], 1), 'after a click': ([px(0, 10, 16), px(0, 10, 16, 'm')], 1),
    'on a page behind a link': (['\x1b[B', '\r'], 1), 'after Tab': (['\t', '\t'], 1), 'with something selected': (['v', 'j'], 'Escape'), 'with something dragged over': (DRAG, 'Escape'),
    'after half a command': (['g'], 1), 'after half a command in normal mode': (['e', 'f'], 1), 'while a comment is typed': (['\r', 'ab'], 'Enter'), 'while a search is typed': (['/', 'cr'], 'Escape')}
LINKS = {'Tab goes only to what the card and the head have': 'tab', 'Down and Up go from link to link, and Tab only chooses one': 'down', 'the last row has the keys that work there, on a card, on a link, while one writes and in the list': 'foot', 'and in half a window too': 'narrow', 'after a key that goes sideways Tab does the same, and in the paragraph with links it chooses those': 'normal', 'on a page behind a link Tab stays off its links': 'away'}

# Keys, and then the screen, whether one is on the entry's own page, and how many of its comments and marks are left.
BACK = {'Backspace goes back to the list': (['\x7f'], 'overview'), 'and from normal mode': (['e', '\x7f'], 'overview'), 'and with something selected': (['v', 'j', '\x7f'], 'overview'),
    'from a page behind a link it goes to the entry first': (['\x1b[B', '\r', '\x7f'], 'entry 1'), 'also from normal mode there': (['\x1b[B', '\r', 'e', '\x7f'], 'entry 1'), 'and then to the list': (['\x1b[B', '\r', '\x7f', '\x7f'], 'overview'),
    'while one types it takes a letter': (['\r', 'abc', '\x7f'], 'entry 1'), 'and in a search too': (['/', 'cra', '\x7f', '\x1b'], 'entry 1'),
    'Escape does nothing when nothing is typed or marked': (['\x1b', '\x1b'], 'entry 1'), 'on a page behind a link too': (['\x1b[B', '\r', '\x1b', '\x1b'], 'entry 0'), 'Escape ends a selection and stays': (['v', 'j', '\x1b', '\x1b', '\x1b'], 'entry 1'),
    'Escape ends a search and stays': (['/', 'la', '\x1b', '\x1b'], 'entry 1'), 'and after a search too': (['/', 'lantern', '\r', '\x1b', '\x1b'], 'entry 1'), 'Escape ends an empty comment and stays': (['\r', '\x1b', '\x1b'], 'entry 1'), 'q does not go back': (['q', 'e', 'q'], 'entry 1')}
SEND = {'C-a y sends and returns to the list': (['\x01y'], 'overview', 'Yes: Lantern 2'), 'n does too': (['\x01n'], 'overview', 'No: '), 'with a comment both go': (['\r', 'abc', '\r', '\x01y'], 'overview', 'Yes: Lantern 2'), 'an o behind the y does no more': (['\x01y', 'o'], 'overview', 'Yes: Lantern 2'), 'and the same key twice does not answer the next one': (['\x01y', 'y', 'y'], 'overview', 'Yes: Lantern 2'), 'o sends a comment and returns to the list': (['\r', 'abc', '\r', '\x01\r'], 'overview', 'abc'), 'O sends and opens the next one': (['\r', 'abc', '\r', '\x01O'], 'entry', 'abc'), 'o from normal mode too': (['\r', 'abc', '\r', 'e', '\x01\r'], 'overview', 'abc'), 'Tab to send and Enter does as o': (['\r', 'abc', '\r', 'gg', '\x1b[Z', '\r'], 'overview', 'abc')}

def board(name, cols=100):
    d = hand.TMP / 'keys' / str(zlib.crc32(name.encode())) / 'board'; shutil.rmtree(d.parent, ignore_errors=True)
    subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True)
    (d / 'logo.md').write_text('# Which lantern?\n\nTake [the one](other.md) or [the other lantern](third.md).\n\nmore lantern\n\nlast\n'); (d / 'other.md').write_text('# The one\n\nIt is [here](third.md).\n')
    h = hand.Hand(d, cols, 40, pictures=False); h.does('\r', 700); return d, h
def more(h):
    got = b''
    while hand.select.select([h.fd], [], [], 0.6)[0]: got += hand.os.read(h.fd, 1 << 16)
    return hand.re.sub(r'\x1b\[[0-9;?]*[A-Za-z]', '', got.decode(errors='replace')).split('READING')[-1]
def said(d, want):
    for _ in range(30):
        a = hand.entry(d, 'logo')['answer']['yes']
        if a and a['is'] == want: return True
        time.sleep(0.1)
    return False
def state(case):
    name, k = case; keys, free = STATES[name]; d, h = board(name + k); want = 'yes' if k == 'y' else 'no'
    for x in keys: h.does(x, 250)
    leads = h.state().get('leads')
    if free != 1:
        if leads != free: h.kill(); return f'{k} {name}', False, f'the card says {leads}, not {free}'
        h.does('\x1b' if free == 'Escape' else '\r', 250)
    h.does('\x01' + k, 900); good = said(d, want) and h.state()['screen'] == 'overview'; more = h.state(); h.kill(); return f'{k} {name}', good, more
def back(name):
    keys, want = BACK[name]; d, h = board(name)
    for x in keys: h.does(x, 350)
    s = h.state(); h.kill(); return name, (s['screen'] + (' ' + s['home'] if s['screen'] == 'entry' else '')) == want, s
def send(name):
    keys, want, words = SEND[name]; d, h = board(name); out = d / 'sent-to-the-phantom.txt'
    for x in keys: h.does(x, 350)
    hand.until(h, lambda: out.exists() and words in out.read_text() and h.state().get('screen') == want, 9); h.settle(400)
    s = h.state(); h.kill(); sent = out.read_text() if out.exists() else ''; return name, s['screen'] == want and s['id'] not in ('', 'logo') and words in sent and sent.count('the owner says') == 1, (s, sent)
def link(name):
    d, h = board(name, 160 if LINKS[name] == 'foot' else 73 if LINKS[name] == 'narrow' else 100); at = lambda: h.state().get('at'); foot = lambda: h.state().get('foot', '')
    kind = LINKS[name]; got = []
    if kind in ('tab', 'normal'):
        for _ in range(5): h.does(('e' if kind == 'normal' else '') + '\t', 250); got.append(at())
        good = got == (['yes', 'no', 'whole', 'page', 'yes'] if kind == 'tab' else ['yes', 'yes', 'yes', 'page', 'page'])   # e goes over three words of the title first
        good = good and h.state().get('home') == '1'
    elif kind == 'down':
        h.does('\x1b[B\x1b[B\x1b[A', 250); h.does('\r', 500); got.append(h.state().get('home')); h.does('\x7f', 400)
        [h.does('\t', 250) for _ in range(6) if at() != 'no']; h.does('\r', 400); got += [h.state().get('screen'), said(d, 'no')]; good = got == ['0', 'overview', True]
    elif kind == 'away':
        h.does('\x1b[B', 250); h.does('\r', 500)
        for _ in range(3): h.does('\t', 250); got.append((at(), h.state().get('home')))
        good = got == [('yes', '0'), ('no', '0'), ('page', '0')]
    else:
        there = lambda: h.state().get('keys', '').replace('_', ' ').split('|'); has = lambda *w: all(x in there() for x in w)
        good = has('C-a C-a answer', 'enter comment', 'tab parts'); got.append(there()); h.does('\x1b[B', 300); good = good and has('C-a C-a answer', 'enter open the link'); got.append(there()); h.does('\x01', 300); good = good and has('y send yes', 'n send no') and not has('enter open the link'); got.append(there()); h.does('\x1b', 200)
        h.does('gg', 200); h.does('\r', 300); h.does('abc', 200); good = good and there() == ['']; got.append(there()); h.does('\r', 400); good = good and has('C-a C-a answer'); h.does('\x01', 300); good = good and has('y send yes', 'n send no', 'enter send only the comment'); h.does('\x1b', 200); got.append(there()); h.does('\x7f', 700); good = good and has('enter open') and not any(x[:2] in ('y ', 'n ') for x in there()); got.append(there())
    h.kill(); return name, good, got

# What cannot be done says so, in place of nothing. Keys, what is in the way (a folder where the setting is kept, or a ph that does not find the tab), and what the line says.
FAILS = {'t in the list, and ph does not find the tab': (['g', 't'], '', 'no_pane_shop'), 't on a card, and ph does not find the tab': (['g', '\r', 't'], '', 'no_pane_shop'),
    'v, and it cannot be kept': (['v'], '.view', 'not_kept_for_the_next_start'), 'Tab, and it cannot be kept': (['jjjjj', '\t'], '.wide', 'not_kept_for_the_next_start'), 'p, and it cannot be kept': (['p'], '.pace', 'not_kept_for_the_next_start'),
    'p once more, with no metrics for the strip, and it cannot be kept': (['p', 'j', 'p'], '.pace', 'not_kept_for_the_next_start')}
def fails(name):
    keys, kept, words = FAILS[name]; d = hand.TMP / 'keys' / str(zlib.crc32(name.encode())) / 'board'; shutil.rmtree(d.parent, ignore_errors=True); subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True)
    ph = d.parent / 'ph'; ph.write_text('#!/bin/sh\ncase "$1" in ls) echo \'[{"pane":"shop","state":"blocked","needs":"x"}]\';; waiting) echo "[]";; focus) echo "ph: no pane $2" >&2; exit 1;; esac\n'); ph.chmod(0o755)
    if kept: (d / kept).mkdir()
    else: r = hand.store(d, 'add', 'sign', '--title', 'Shall the sign be hung?', '--project', 'shop', '--kind', 'permission', '--enter', 'shop', 'yes, hang it', 'no, wait', '--summary', 'The shop has a new sign. A yes costs an hour, a no costs nothing.', inp='The sign is there, and the hooks too.', PH_BIN=str(ph)); assert not r.returncode, r.stderr; hand.store(d, 'top', 'sign', '1')
    if kept == '.wide': [(d / f'more{n}.json').write_text(hand.json.dumps({**hand.json.loads((d / 'logo.json').read_text()), 'id': f'more{n}'})) for n in range(8)]   # Tab is for a section with more than five
    h = hand.Hand(d, 100, 40, pictures=False, PH_BIN=str(ph))
    for x in keys: h.does(x, 700)   # t counts for a card that has stood for a moment
    good = hand.until(h, lambda: words in h.state().get('bar', ''), 9); s = h.state(); h.kill(); return name, good, s

def outside(name):
    """In ph the first C-a is its own, so there the words name 2. Without ph 1 is enough, and they say so, in the bar and on the page of all keys."""
    board(name)[1].kill(); d = hand.TMP / 'keys' / str(zlib.crc32(name.encode())) / 'board'; h = hand.Hand(d, 100, 40, pictures=False, PH_PANE=''); h.does('\r', 700)
    keys = h.state().get('keys', ''); h.does('?', 0); page = more(h); h.does('q', 400); h.does('\x01y', 900); s = h.state(); h.kill()
    return name, 'C-a_answer' in keys and 'C-a_C-a' not in keys and 'C-a' in page and 'C-a C-a' not in page and s['screen'] == 'overview', (keys, page[:300], s)

if __name__ == '__main__':
    with get_context('spawn').Pool(6) as p:
        a, b = p.map_async(state, [(n, k) for n in STATES for k in 'yn'], 1), p.map_async(link, list(LINKS), 1)
        c, e, f = p.map_async(back, list(BACK), 1), p.map_async(send, list(SEND), 1), p.map_async(fails, list(FAILS), 1); g = p.map_async(outside, ['outside of ph 1 C-a is named, and it answers'], 1); all = g.get() + a.get() + b.get() + c.get() + e.get() + f.get()
    for name, good, more in all: print('ok  ' if good else 'FAIL', name, '' if good else more)
    bad = [a[0] for a in all if not a[1]]; print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

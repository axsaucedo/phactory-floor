#!/usr/bin/env python3
"""What one wrote is there when one comes back: after leaving, after sending, when the entry is put up again and when its page has changed.
The entry has three sections, and the comment is on "The lamp is green." in the second. It is looked for in the picture: a sent one is green."""
import json, shutil, sys, time
from multiprocessing import get_context
import hand
PAGE = '# Lamps\n\nThe lamp is red.\n\nThe lamp is green.\n\nThe lamp is blue.\n'; NEW = '# Lamps\n\nOne more line.\n\nAnd another.\n\nThe lamp is red.\n\nThe lamp is green.\n\nThe lamp is blue.\n'; GONE = '# Lamps\n\nNothing of it is left.\n'
# What happens after the comment, the line of the second part where it has to be, and whether it was sent.
CASES = {'leaving and coming back, not sent': ([], 5, 0), 'sent, and opened from the list again': (['send'], 5, 1), 'sent, and put up again': (['send', 'add'], 5, 1), 'put up again with another title and text': (['send', 'other'], 5, 1),
    'sent, and the page has changed: it follows its words': (['send', 'new', 'add'], 9, 1), 'not sent, and the page has changed': (['new', 'add'], 9, 0), 'sent, and put up again twice': (['send', 'add', 'new', 'add'], 9, 1),
    'its words are gone: it stays in its part': (['send', 'gone', 'add'], None, 1), 'not sent and its words are gone': (['gone', 'add'], None, 0), 'one that an older floor had put aside': (['send', 'aside'], 5, 1)}
SENT = (110, 200, 140)
def rows(h, inside, colour=None, below=0):
    """From which row of pixels to which one there is something in these columns: in that colour, or in any that is bright."""
    from PIL import Image
    f = hand.TMP / 'again' / f'{h.pid}.png'; h.shot(f); i = Image.open(f).convert('RGB').crop((inside[0], 100, inside[1], 39 * 33)); w = i.width; px = [p for y in range(i.height) for p in (i.getpixel((x, y)) for x in range(w))]; f.unlink()
    hit = [n // w for n, p in enumerate(px) if (max(abs(a - b) for a, b in zip(p, colour)) < 12 if colour else max(p) > 90)]
    hit = [y for y in hit if y > below]; return (min(hit), max(hit)) if hit else None
def bar(h, words): h.does(f'/{words}\r'); h.does('\x0c'); return rows(h, (22, 44))
def case(name):
    does, line, was_sent = CASES[name]; d = hand.TMP / 'again' / str(list(CASES).index(name)) / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); p = d.parent / 'lamps.md'; p.write_text(PAGE); q = d.parent / 'end.md'; q.write_text('The end of it.\n'); out = d / 'sent-to-the-phantom.txt'
    def add(title='Which lamp comes next?', text='The shop needs one more lamp, and three are there.'): r = hand.store(d, 'add', 'lamp', '--project', 'shop', '--title', title, '--kind', 'review', '--step', 'ADRs', '--summary', 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.', '--yes', 'It is bought.', '--no', 'The place stays empty.', '--file', f'Lamps={p}', '--file', f'Again={q}', inp=text); assert not r.returncode, r.stderr
    add(); h = hand.Hand(d, 100, 40, pictures=False); h.does('\r', 700); h.does('/lamp is green\r'); h.does('\x0c\r'); h.does('why green?'); h.does('\r')
    time.sleep(.5); first = hand.entry(d, 'lamp')['answer']['comments']
    gone = lambda words: hand.until(h, lambda: out.exists() and words in out.read_text())   # at low priority that takes some seconds, and nobody ends the board before
    if 'send' in does: h.does('\x01y', 1100); gone('why green?')
    else: h.does('\x7f', 500)
    for x in does:
        if x == 'add': add()
        elif x == 'other': add('Which of the lamps is it?', 'Another text, which says it in other words.')
        elif x in ('new', 'gone'): p.write_text(NEW if x == 'new' else GONE)
        elif x == 'aside': a = json.loads((d / 'lamp.answer.json').read_text()); a.update(past=a['comments'] + [a['yes']], comments=[], yes=None); (d / 'lamp.answer.json').write_text(json.dumps(a)); e = json.loads((d / 'lamp.json').read_text()); (d / 'lamp.json').write_text(json.dumps({**e, 'state': 'open'}))
    h.kill(); h = hand.Hand(d, 100, 40); h.does('g\r', 900); s = h.state(); words = (d / '.shown.txt').read_text(); c = hand.entry(d, 'lamp')['answer']['comments']
    at = rows(h, (140, 152), SENT) if was_sent else True
    if line: b = bar(h, 'lamp is green'); at = rows(h, (140, 152), SENT, b[0]) if was_sent else at; shown = bool(at) and (at is True or 0 < at[0] - b[0] < 100)
    else:   # below the second section, and not below the third: the view may move between the two
        a = bar(h, 'Lamps'); at = rows(h, (140, 152), SENT, a[0]) if was_sent else at; z = bar(h, 'Again'); shown = bool(at) and (not was_sent or rows(h, (140, 152), SENT, z[0]) is None)
    if not was_sent: h.does('gg'); h.does(']c'); w = h.state(); shown = w['part'] == '2' and (not line or int(w['line']) == line)
    good = len(first) == 1 and shown and ', Review: ADRs: Which' in words and not any(w in (d / '.pages/lamp.md').read_text() for w in ('step 2', ' of 4', 'Which of the lamps')) and f', {"sent" if was_sent else "not sent"}\n' in words.split('\npart 2: Lamps')[1].split('\npart 3: Again')[0] and 'why green' not in words and len(c) == 1 and c[0]['text'] == 'why green?' and bool(c[0]['sent']) == bool(was_sent)
    if good and was_sent and 'add' in does:   # Another comment goes out alone, and the first is not sent again.
        h.does('C'); h.does('and soon'); h.does('\r'); h.does('\x01\r', 700); gone('and soon'); time.sleep(.5); t = out.read_text(); good = t.count('why green?') == 1 and t.count('and soon') == 1
    h.shot(hand.TMP / 'again' / f'case{list(CASES).index(name)}.png'); h.kill(); return name, good, (len(first), at, s, c)
if __name__ == '__main__':
    with get_context('spawn').Pool(6) as p: all = p.map(case, list(CASES), 1)
    for name, good, more in all: print('ok  ' if good else 'FAIL', name, '' if good else more)
    bad = [a[0] for a in all if not a[1]]; print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

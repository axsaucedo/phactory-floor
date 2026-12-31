#!/usr/bin/env python3
"""What a card asks is its first section and scrolls with the page. Only the head stays, always as high, with a small yes and no.
questions.py FILE writes a picture of each step beside FILE."""
import json, shutil, sys
import hand
bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
SIX = ['1: The lamps. All of them, also the red one.', 'The sign', 'The door. It sticks when it rains, and a new one costs a day.', 'The till', 'The window', 'The shelf. It hangs askew.']
def floor(name, cols, rows, **more):
    d = hand.TMP / 'questions' / name / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); q = d.parent / 'lamps.md'; q.write_text('# Lamps\n\nA red one.\n' + '\nMore of it.\n' * 40)
    S = 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.\n\nThe lamp is red.\n\nIt was made last year.'
    def add(id, title, ask, *a): r = hand.store(d, 'add', id, '--project', 'shop', '--title', title, '--kind', 'permission', '--summary', S, '--yes', 'It is bought.', '--no', 'The place stays empty.', '--file', f'Lamps={q}', *a, inp=ask); assert not r.returncode, r.stderr
    add('one', 'What becomes of the lamp in the window, now that the whole shop has moved?', 'Shall the lamp be bought?')
    add('six', 'What becomes of the six?', 'May these six be done?', *[x for a in SIX for x in ('--ask', a)])
    h = hand.Hand(d, cols, rows, **more); h.settle(600); return d, h
S = lambda h, k: h.state().get(k)
def to(h, id):
    h.does('g', 200)
    for _ in range(4):
        if S(h, 'id') != id: h.does('j', 200)
    h.does('\r', 700); return hand.until(h, lambda: S(h, 'screen') == 'entry' and S(h, 'id') == id, 9)
def each(d): return [x and x['is'] for x in json.loads((d / 'six.answer.json').read_text()).get('each', [])] if (d / 'six.answer.json').exists() else []
def soon(h, f, want): return hand.until(h, lambda: f() == want, 9)
look = lambda h, n: h.shot(sys.argv[1] + f'-{n}.png') if len(sys.argv) > 1 else None
up = lambda h: int(S(h, 'up') or 0)
for name, cols, rows in (('wide', 62, 47), ('narrow', 45, 47), ('low', 62, 22)):
    d, h = floor(name, cols, rows); page = d / '.pages/six.md'
    ok(f'{name}: the card opens on what it asks', to(h, 'six') and up(h) == 0 and S(h, 'at') == 'page', h.state()); look(h, name)
    text = page.read_text(); ok(f'{name}: nothing is said twice: no title, no step, and not the question', not any(w in text for w in ('What becomes of the six', 'May these six', ' of 3')) and text.startswith('###### Summary'), text[:200])
    h.does('jjjjjjjjjjjj', 700); down = up(h); ok(f'{name}: what is asked goes out at the top with the text', down > 0 and int(S(h, 'line')) > 1, h.state()); look(h, name + '-down')
    h.does('gg', 600); ok(f'{name}: gg comes back to it', up(h) == 0, h.state())
    h.send('\x1b[<65;300;500M' * 4); h.settle(500); a = up(h); h.send('\x1b[<65;300;500M' * 30); h.settle(500); b = up(h); ok(f'{name}: the wheel takes it away', 0 < a <= b, (a, b)); h.send('\x1b[<64;300;500M' * 60); h.settle(500); ok(f'{name}: and brings it back', up(h) == 0, h.state())
    h.does('gg', 300); h.does('\x1b[A', 300); h.does('\x1b[B', 300); seen = []
    for n in range(6): h.does('\x1b[B', 300); hand.until(h, lambda: S(h, 'at') not in ('page', 'yes', 'no', *seen), 9); seen.append(S(h, 'at'))   # each key is waited for: on a full Mac the picture comes late
    ok(f'{name}: Down goes from one to the next', seen == [f'yes{i}' for i in range(6)], seen); look(h, name + '-last')
    h.does('\x1b[C', 300); h.does('\r', 400); ok(f'{name}: Enter answers the one with the frame', soon(h, lambda: each(d), [None] * 5 + ['no']), each(d))
    h.does('\x01y', 400); ok(f'{name}: y there turns only that one', soon(h, lambda: each(d), [None] * 5 + ['yes']), each(d)); h.does('\x01n', 400); soon(h, lambda: each(d), [None] * 5 + ['no']); h.does('gg', 300); look(h, name + '-one'); h.does('\x01', 300); ok(f'{name}: the keys say what y does', 'y_send_yes' in (S(h, 'keys') or ''), h.state()); h.does('\x1b', 200)
    h.does('\x01y', 900); ok(f'{name}: a yes for all goes out at once, and not over that no', soon(h, lambda: each(d), ['yes'] * 5 + ['no']) and soon(h, lambda: S(h, 'screen'), 'overview'), (each(d), h.state()))
    h.kill()
d, h = floor('head', 62, 47); high = []
for id in ('one', 'six'):
    to(h, id); f = hand.TMP / 'questions' / f'{id}.png'; h.shot(f); from PIL import Image; i = Image.open(f).convert('RGB'); row = lambda y: {i.getpixel((x, y)) for x in range(4, 60, 8)}; high.append(next((y for y in range(60, 400) if len(row(y)) == 1 and max(next(iter(row(y)))) > 25), 0)); h.does('\x7f', 600)

# The first thing below the head is the green Yes where the title has room there, and the title itself, in white, where it is cut.
def first(title, text):
    d, h = floor('once', 62, 47); r = hand.store(d, 'add', 'one', '--project', 'shop', '--title', title, '--kind', 'permission', '--summary', 'The shop has room for one more lamp, for an hour of work.', '--yes', 'It is bought.', '--no', 'The place stays empty.', inp=text); assert not r.returncode, r.stderr
    h.settle(1500); to(h, 'one'); f = hand.TMP / 'questions' / 'once.png'; h.shot(f); h.kill(); i = Image.open(f).convert('RGB')
    row = next(y for y in range(high[0] + 6, 400) if any(max(i.getpixel((x, y))) > 150 for x in range(30, 160))); box = [i.getpixel((x, y)) for y in range(row, row + 24) for x in range(30, 110)]; r, g, b = max(box, key=sum); return 'green' if g > r + 40 and g > b + 40 else 'white'
for title, text, want in (('Shall the lamp be bought?', '', 'green'), ('Shall the lamp be bought?', 'Shall the lamp be bought?', 'green'), ('Shall the lamp in the window be bought, now that the whole shop has moved?', '', 'white'), ('Shall the lamp be bought?', 'It is the red one, from the window.', 'white')):
    ok(f'the question stands once: {title[:34]} / {text[:20]}', (got := first(title, text)) == want, got)
ok('the head is as high with one question and a long title as with six', high[0] and high[0] == high[1], high)
to(h, 'one'); y = high[1] - 24; click = lambda x: (h.calm(), h.send(f'\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m'), h.settle(500))
yes = lambda i: (json.loads((d / f'{i}.answer.json').read_text()).get('yes') or {}) if (d / f'{i}.answer.json').exists() else {}
def anew(i): (d / f'{i}.answer.json').unlink(missing_ok=True); e = json.loads((d / f'{i}.json').read_text()); (d / f'{i}.json').write_text(json.dumps({**e, 'state': 'open'})); h.settle(1800); to(h, i); hand.until(h, lambda: 'C-a_C-a_answer' in h.state().get('keys', ''))   # it asks again
click(885); ok('a click on the small no sends it', soon(h, lambda: (yes('one').get('is'), bool(yes('one').get('sent'))), ('no', True)), h.state()); anew('one'); click(825); ok('and one on the small yes', soon(h, lambda: (yes('one').get('is'), bool(yes('one').get('sent'))), ('yes', True)), h.state()); anew('one')
h.does('G', 600); a = up(h); h.does('\x01n', 900); ok('from the end of the page n answers too', a > 0 and soon(h, lambda: yes('one').get('is'), 'no'), h.state()); anew('one')
h.does('gg', 300); h.does('jj', 300); h.does('\r', 300); h.does('why this one?', 400); h.does('\r', 400); ok('a comment on the summary has its place', soon(h, lambda: [c['part'] for c in json.loads((d / 'one.answer.json').read_text())['comments']], ['one.summary.md']), (d / 'one.answer.json').read_text())
# What sessions read counts the sections as the head does: what is asked is the first, and the summary of one question belongs to it.
words = lambda: (d / '.shown.txt').read_text(); parts = lambda: [l for l in words().split('\n') if l.startswith(('at ', 'part ', '  comment'))]; find = lambda: (h.does('/A red one\r'), h.does('\x0c', 400))
find(); ok('with one question the summary is in part 1, with its comment, and the file is part 2', soon(h, lambda: (parts()[0].split(',')[0], parts()[1], parts()[2].startswith('  comment on line '), parts()[3:]), ('at part 2 of 2', 'part 1: Question', True, ['part 2: Lamps'])) and soon(h, lambda: S(h, 'part'), '2'), (words(), h.state()))
h.does('\x7f', 700); to(h, 'six'); h.does('gg', 400); ok('with several the questions are part 1, and one is there', soon(h, parts, ['at part 1 of 3', 'part 1: Questions', 'part 2: Summary', 'part 3: Lamps']) and soon(h, lambda: S(h, 'part'), '1'), (words(), h.state()))
h.does('jj', 400); ok('then comes the summary', soon(h, lambda: parts()[0].split(',')[0], 'at part 2 of 3') and soon(h, lambda: S(h, 'part'), '2'), (words(), h.state())); find(); ok('and the file is part 3', soon(h, lambda: parts()[0].split(',')[0], 'at part 3 of 3') and soon(h, lambda: S(h, 'part'), '3'), (words(), h.state()))
h.kill(); print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

#!/usr/bin/env python3
"""How much work a yes starts stands on each card beside its age, as a number, our robot and a second number, which is there only from 1 up. The same is in
the head of the open card, and in words where there is no picture. The robot is looked for in the picture that a terminal would show."""
import json, shutil, sys
import hand
bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
d = hand.TMP / 'scores/board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); shots = sys.argv[1] if len(sys.argv) > 1 else str(d.parent / 'shot')
def add(id, *a, score=None, kind=('decision',), **k): return hand.store(d, 'add', id, '--project', 'shop', '--title', f'What becomes of the {id}?', '--kind', *kind, '--summary', 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.', '--yes', 'It is bought.', '--no', 'The place stays empty.', *a, score=score, **k)
file = lambda id: json.loads((d / f'{id}.json').read_text())
# The store.
r = add('lamp'); ok('a card without a score is taken, and has none', not r.returncode and file('lamp').get('score') is None, r.stderr); [f.unlink() for f in d.glob('lamp.*')]
ok('one below 0, or that is no number, too', all(add('lamp', score=s).returncode for s in (('-1', '0'), ('nan', '0'), ('much', '0'))))
STEP = ('review', '--step', 'Verification', '--checked', '2 of 4')
for id, score, kind in (('lamp', ('4', '1'), ('decision',)), ('bell', ('0.2', '6'), STEP), ('door', ('1', '0.4'), ('decision',)), ('sign', ('0', '0'), ('decision',)), ('wall', ('12.4', '2.5'), ('decision',))): r = add(id, score=score, kind=kind); assert not r.returncode, r.stderr
r = add('lamp', '--ways', ''); ok('a card that is changed keeps its own', not r.returncode and file('lamp')['score'] == [4, 1], (r.stderr, file('lamp')))
hand.store(d, 'score', 'door', '1', '0.5'); asked = file('door')['asked']; hand.store(d, 'score', 'door', '1', '0.4'); ok('score sets it alone, and the card is not asked anew', file('door')['score'] == [1, 0.4] and file('door')['asked'] == asked, file('door'))
ls = hand.store(d, 'ls').stdout; ok('board ls says it in words', all(w in ls for w in ('lamp? (score 4, later 1)', 'bell? (score 0.2, later 6)', 'door? (score 1)', 'sign? (score 0)', 'wall? (score 12, later 2.5)')), ls)
# One from before, without a score.
r = add('rope', score=('1', '1')); old = file('rope'); old.pop('score'); (d / 'rope.json').write_text(json.dumps(old)); r = add('rope'); ok('one from before has none, and can be changed all the same', not r.returncode and '(score' not in next(l for l in hand.store(d, 'ls').stdout.split('\n') if 'rope' in l), r.stderr)
# The picture. Our robot is the only thing in this blue at the right of a row, and its eyes are cut out.
from PIL import Image
BLUE = (0, 176, 255)
def robots(name, h, top=0):
    """Where a robot stands: its box, and whether what is in the middle of its eyes is not blue."""
    h.shot(f'{shots}-{name}.png'); i = Image.open(f'{shots}-{name}.png').convert('RGB'); w, high = i.size; px = i.load(); seen, out = set(), []
    near = lambda p: all(abs(a - b) < 40 for a, b in zip(p, BLUE))
    for y in range(top, high):
        for x in range(w // 2, w):
            if (x, y) in seen or not near(px[x, y]): continue
            todo, box = [(x, y)], [x, y, x, y]; seen.add((x, y)); n = 0
            while todo:
                a, b = todo.pop(); n += 1; box = [min(box[0], a), min(box[1], b), max(box[2], a), max(box[3], b)]
                for c in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                    if c not in seen and 0 <= c[0] < w and 0 <= c[1] < high and near(px[c]): seen.add(c); todo.append(c)
            wide, tall = box[2] - box[0] + 1, box[3] - box[1] + 1
            eyes = lambda: [not near(px[round(box[0] + wide * k), round(box[1] + tall * .6)]) for k in (.32, .68)]
            # The signs of a card's ID have the same blue, and one of them can be as large. None has two eyes.
            if 17 <= wide <= 26 and 19 <= tall <= 30 and n > 200 and all(eyes()): out.append((*box, eyes()))
    return out
for cols in (62, 73, 120):
    h = hand.Hand(d, cols, 60); shown = lambda: (d / '.shown.txt').read_text() if (d / '.shown.txt').exists() else ''
    hand.until(h, lambda: 'score 12, later 2.5' in shown()); h.settle(); got = robots(f'cards-{cols}', h); ok(f'{cols} columns: each card with a score has the robot, and the one without has none', len(got) == 5, got)
    ok('they stand in rows of their own, left of the age, with two eyes', len({b[1] for b in got}) == 5 and all(b[2] < cols * 16 - 100 and all(b[4]) for b in got), got)
    h.does('v', 900); got = robots(f'lines-{cols}', h); ok('also as lines', len(got) == 5, got); h.does('v', 900)
    h.does('g\r', 900); hand.until(h, lambda: h.state().get('screen') == 'entry'); h.settle(); got = robots(f'head-{cols}', h); ok('and in the head of the open card', len(got) == 1 and got[0][1] < 40, got); ok('in words too', hand.until(h, lambda: 'score 0.2, later 6\n' in shown()), shown())
    # Another score while the card is open.
    hand.store(d, 'score', 'bell', '7', '0'); ok('a new score is there while the card is open', hand.until(h, lambda: 'score 7\n' in shown()), shown()); hand.store(d, 'score', 'bell', '0.2', '6'); h.kill()
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

#!/usr/bin/env python3
"""How much work a yes starts stands on each card beside its age, as a number, our robot and a second number, which is there only from 1 up. The same is in
the head of the open card, and in words where there is no picture. The robot is looked for in the picture that a terminal would show."""
import json, re, shutil, sys
import hand
bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
d = hand.TMP / 'scores/board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); shots = sys.argv[1] if len(sys.argv) > 1 else str(d.parent / 'shot')
def add(id, *a, guess=None, later=None, kind=('decision',), **k): return hand.store(d, 'add', id, '--project', 'shop', '--title', f'What becomes of the {id}?', '--kind', *kind, '--summary', 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.', '--yes', 'It is bought.', '--no', 'The place stays empty.', *a, *(('--guess', guess) if guess is not None else ()), *(('--later', later) if later is not None else ()), guess=None, **k)
file = lambda id: json.loads((d / f'{id}.json').read_text())
# The store.
r = add('lamp'); ok('a new card without --guess is refused, and the one sentence says how', r.returncode == 1 and r.stderr == 'floor: refused, --guess MINUTES is missing: how long agents work after a yes, or 0 if it starts no work\n' and not (d / 'lamp.json').exists(), r.stderr)
ok('one below 0, or that is no number, too', all(add('lamp', guess=g, later=l).returncode for g, l in (('-1', '0'), ('nan', '0'), ('much', '0'), ('30', '-1'), ('60000', '0'))) and not (d / 'lamp.json').exists())
r = add('lamp', '--score', '1', '0', guess='30'); ok('there is no --score any more', r.returncode and not (d / 'lamp.json').exists(), r.stderr)
ok('nobody can choose the three signs of a card', all(add(i, *more, guess='30').returncode for i, more in (('a2b', ()), ('lamp', ('--short', 'a2b')))) and not (d / 'lamp.json').exists() and not (d / 'a2b.json').exists())
r = [add('lamp', guess='30', later=l) for l in ('59', '1')]; ok('a later part that nobody would see is refused, and the sentence says why', all(x.returncode == 1 and x.stderr == 'floor: refused, --later shows from 60 minutes up: give 60 or more, or 0 for none\n' for x in r) and not (d / 'lamp.json').exists(), [x.stderr for x in r])
STEP = ('review', '--step', 'Verification', '--checked', '2 of 4')
for id, guess, later, kind in (('lamp', '240', '60', ('decision',)), ('bell', '12', '360', STEP), ('door', '60', None, ('decision',)), ('sign', '0', None, ('decision',)), ('wall', '744', '150', ('decision',))): r = add(id, guess=guess, later=later, kind=kind); assert not r.returncode, r.stderr
ok('the program gives them', all(re.fullmatch('[a-z2-9]{3}', file(id)['short']) for id in ('lamp', 'bell')) and file('lamp')['short'] != file('bell')['short'])
has = lambda id: (file(id)['score'], file(id)['guess']); short, mark = file('lamp')['short'], hand.entry(d, 'lamp')['asked_as']; r = add('lamp'); ok('a card that is changed keeps its own, its signs too, and is still what a yes was for', not r.returncode and has('lamp') == ([4, 1], 240) and file('lamp')['short'] == short and hand.entry(d, 'lamp')['asked_as'] == mark, (r.stderr, file('lamp')))
page = d.parent / 'new.md'; page.write_text('The lamp is a red one now.\n'); new = lambda guess: hand.store(d, 'add', 'lamp', '--project', 'shop', '--title', 'What becomes of the lamp?', '--kind', 'decision', '--yes', 'It is bought.', '--no', 'The place stays empty.', '--new', str(page), guess=guess); hand.store(d, 'back', 'lamp'); r = new(None); ok('so does one that comes back', not r.returncode and has('lamp') == ([4, 1], 240), (r.stderr, file('lamp')))
add('lamp', guess='30'); one = has('lamp'); add('lamp', later='90'); two = has('lamp'); r = add('lamp', guess='240', later='60'); ok('one of the two that is given changes only that one', one == ([.5, 1], 30) and two == ([.5, 1.5], 30) and has('lamp') == ([4, 1], 240), (one, two, r.stderr))
add('lamp', later='0'); ok('0 takes the later part away', has('lamp') == ([4, 0], 240), file('lamp')); add('lamp', later='60')
# One that is settled is another question when it comes up again.
hand.store(d, 'end', 'lamp', 'bought'); was = (d / 'lamp.json').read_text(); r = [add('lamp'), new(None), add('lamp', later='60')]
ok('one that is settled needs its own --guess when it comes up again, and stays as it is without', all(x.returncode == 1 and '--guess MINUTES is missing' in x.stderr for x in r) and (d / 'lamp.json').read_text() == was, [x.stderr for x in r])
r = add('lamp', guess='30'); ok('and keeps nothing of the old minutes, its later part too', not r.returncode and has('lamp') == ([.5, 0], 30) and file('lamp')['short'] == short, (r.stderr, file('lamp')))
r = add('lamp', guess='240', later='60'); assert not r.returncode, r.stderr
hand.store(d, 'score', 'door', '1', '0.5'); asked = file('door')['asked']; hand.store(d, 'score', 'door', '1', '0.4'); ok('score sets it alone, and the card is not asked anew', has('door') == ([1, 0.4], 60) and file('door')['asked'] == asked, file('door'))
ls = hand.store(d, 'ls').stdout; ok('board ls says it in words', all(w in ls for w in ('lamp? (score 4, later 1)', 'bell? (score 0.2, later 6)', 'door? (score 1)', 'sign? (score 0)', 'wall? (score 12, later 2.5)')), ls)
# Those from before: one with only a score, and one without.
r = add('rope', guess='60'); (d / 'rope.json').write_text(json.dumps({**file('rope'), 'score': [3, 2], 'guess': 0})); r = add('rope'); ok('one from before that has only a score keeps it, and is not refused', not r.returncode and has('rope') == ([3, 2], 0), (r.stderr, file('rope'))); old = file('rope'); old.pop('score'); (d / 'rope.json').write_text(json.dumps(old)); r = add('rope'); ok('one from before has none, and can be changed all the same', not r.returncode and '(score' not in next(l for l in hand.store(d, 'ls').stdout.split('\n') if 'rope' in l), r.stderr)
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

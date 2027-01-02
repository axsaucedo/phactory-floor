"""Makes the film of the README, docs/film.webp, from the real program: python3 docs/film.py

The program runs in a terminal of our own, with made-up cards and made-up work, and gets real keys. A step is what the line under
the picture says, the keys, and how long it stays in ms. Keys in a list are typed one after the other, with a picture for each.
Nothing reaches a real ph: a stand-in answers in its place."""
import json, os, pathlib, shutil, subprocess, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / 'checks'))
from PIL import Image, ImageDraw, ImageFont
import hand
WIDTH, BAR, TYPED, SIZE = 1000, 48, 70, (100, 34)
D = hand.TMP / 'film'; shutil.rmtree(D, ignore_errors=True); P = D / 'ph'; d = P / 'phantom/floor'; d.mkdir(parents=True)
now = time.time(); stamp = lambda ago: time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(now - ago * 60))
states = (('harbour', 80, 'working'), ('harbour', 10, 'idle'), ('shop', 48, 'working'), ('bakery', 90, 'working'))
(D / 'ls.json').write_text(json.dumps([{'pane': p, 'state': s} for p, s in (('harbour', 'idle'), ('shop', 'working'), ('bakery', 'working'))]))
(P / 'log.jsonl').write_text(''.join(json.dumps({'pane': p, 'state': s, 'kind': '', 't': int((now - ago * 60) * 1000)}) + '\n' for p, ago, s in states))
(P / 'mandate-ledger.md').write_text(f'- {stamp(0)} UTC: the host user answered: Yes: go on\n')
ph = D / 'ph-stand-in'; ph.write_text(f'#!/bin/sh\n[ "$1" = ls ] && cat {D}/ls.json && exit\n[ "$1" = waiting ] && echo "[]" && exit\nexit 0\n'); ph.chmod(0o755)

def work(*a, ago=0, by='phantom'):
    e = {k: v for k, v in os.environ.items() if not k.startswith('PH_')} | {'PH_DIR': str(P), 'PH_BIN': str(ph), 'PH_PANE': by, 'WORK_NOW': str(now - ago * 60)}
    r = subprocess.run([str(ROOT / 'target/release/board'), 'work', *map(str, a)], capture_output=True, text=True, env=e)
    if r.returncode: sys.exit(r.stderr)
    return (r.stdout.split() or [''])[0]
def piece(title, project, guess, *more, ago=0): return work('add', '--title', title, '--project', project, '--yes', 'go on', '--source', f'ledger {stamp(0)}', '--ends', 'it is there', '--guess', guess * 3, *more, ago=ago)
signs = piece('Signs for the harbour', 'harbour', 90, ago=90); work('give', signs, 'harbour', ago=80); work('approved', signs, 'R', 'go on', f'ledger {stamp(0)}', ago=60)
prices = piece('Every price with its tax', 'shop', 90, '--steps', 'V', ago=50); work('give', prices, 'shop', ago=48); work(prices, 'going', '31 of 112 prices, no trouble', ago=5, by='shop')
bread = piece('Opening hours in winter', 'bakery', 120, '--begins', 'V', '--piece', 'The sign: seen', '--piece', 'The page: read', ago=100); work('give', bread, 'bakery', ago=90); work(bread, 'checked', '1', 'seen from the street', ago=30, by='bakery')
piece('A list of the ships of the day', 'harbour', 30, '--after', signs)

def card(id, project, title, kind, minutes, summary, yes, no, text, *more):
    r = hand.store(d, 'add', id, '--project', project, '--title', title, '--kind', kind, '--summary', summary, '--yes', yes, '--no', no, *more, inp=text, PH_BIN=str(ph))
    if r.returncode: sys.exit(r.stderr)
    f = d / f'{id}.json'; e = json.loads(f.read_text()); e['asked'] = time.time() - 60 * minutes; f.write_text(json.dumps(e))
card('lantern', 'lantern-shop', 'Which lantern becomes the sign over the door?', 'decision', 21, '**What:** the shop has no sign. Three are drawn, large and as small as on a phone.\n\n**A yes gains:** the round one, which is still clear when it is small. **It costs:** an evening of painting.\n\n**The advice: yes.**',
     'Lantern 2 is painted this evening.', 'The place over the door stays empty.', f'![Three lanterns]({ROOT}/checks/demo/lanterns.png)\n\n- **1** looks like a box when it is small.\n- **2** has a flame that can be seen from the street.\n- **3** is the tallest.')
card('opening', 'moss-radio', 'May the opening hours go out on the radio?', 'permission', 9, '**What:** the hours for winter are checked. The radio reads them out once, at eight.\n\n**A yes gains:** people know that the shop is open late. **It costs:** nothing. **The advice: yes.**', 'The hours are read out at eight this evening.', 'They stand on the door only.', 'The text is one sentence: the shop is open until nine, and on Sundays until six.', '--blocks')
card('signs', 'harbour', 'The signs for the harbour: three decisions', 'review', 40, 'The harbour gets signs in two languages, and three things are open.', 'The signs are painted.', 'Nothing is painted.', 'Three decisions, each in one line.', '--step', 'ADRs', '--work', signs)
card('tide', 'tide-tables', 'Which harbour comes first in the tide tables?', 'decision', 95, 'Three harbours are ready. The numbers of the north one are complete.', 'The north harbour is drawn first.', 'They stay in the order of the map.', 'March is missing for the south one.')
for i, id in enumerate(('lantern', 'signs'), 1): hand.store(d, 'top', id, str(i))

STEPS = [
    ('What your sessions need from you, as cards', [''], 2600),
    ('j   goes to the next card', ['j'], 1000),
    ('k   and back', ['k'], 800),
    ('Enter   opens it: a summary that is enough to decide', ['\r'], 3000),
    ('j   reads on', [*'jjjj'], 1800),
    ('C   a comment on all of it', ['C'], 700),
    ('It is typed right there', [*'Paint it in blue.'], 700),
    ('Enter   keeps it', ['\r'], 1300),
    ('y   picks the yes', ['y'], 1800),
    ('O   sends both, and the next card opens', ['O'], 2600),
    ('Backspace   back to the list', ['\x7f'], 1800),
    ('w   the work that you accepted, and how far it is', ['w'], 3600),
]
def font(size):
    for f in ('/System/Library/Fonts/SFNS.ttf', '/System/Library/Fonts/Helvetica.ttc'):
        if os.path.exists(f): return ImageFont.truetype(f, size)
    return ImageFont.load_default(size)
sent = d / 'sent-to-the-phantom.txt'; h = hand.Hand(d, *SIZE, PH_NOTES=str(sent), PH_BIN=str(ph), PH_GRAPH='/usr/bin/true', BOARD_METRICS='/usr/bin/true'); h.settle(2500); frames, times, letters = [], [], font(24)
try:
    for says, keys, stays in STEPS:
        for i, key in enumerate(keys):
            if key: h.does(key, 700 if len(keys) == 1 else 200)
            h.shot(D / 'shot.png'); shot = Image.open(D / 'shot.png'); height = WIDTH * shot.height // shot.width
            frame = Image.new('RGB', (WIDTH, height + BAR), '#1c1430'); frame.paste(shot.resize((WIDTH, height), Image.LANCZOS)); ImageDraw.Draw(frame).text((24, height + 9), says, font=letters, fill='#f1eaff')
            frames.append(frame); times.append(stays if i == len(keys) - 1 else TYPED)
finally: h.kill()
said = sent.read_text() if sent.exists() else ''
if 'Paint it in blue.' not in said or 'Lantern 2 is painted' not in said: sys.exit(f'the film shows a yes and a comment that were not sent: {said}')
out = ROOT / 'docs/film.webp'; frames[0].save(out, save_all=True, append_images=frames[1:], duration=times, loop=0, quality=80, method=6)
print(f'docs/film.webp: {len(frames)} pictures, {sum(times) / 1000} s, {out.stat().st_size // 1024} KB')

"""A GIF on a card moves while it is in view: one that is a file of the card, and one in its text. python3 checks/gifs.py [FILM.gif SECONDS] says what a film of your own costs."""
import pathlib, shutil, subprocess, sys, time
import hand
from PIL import Image
D = hand.TMP / 'gifs'; shutil.rmtree(D, ignore_errors=True); D.mkdir(parents=True); bad = 0
RED, BLUE = (255, 0, 0), (0, 0, 255); gif = D / 'lamp.gif'
def ok(what, good, *saw):
    global bad
    print('ok  ' if good else 'FAIL', what, *(saw if not good else ())); bad += not good

Image.new('RGB', (200, 60), RED).save(gif, save_all=True, append_images=[Image.new('RGB', (200, 60), BLUE)], duration=400, loop=0)
def opened(name, film, text=''):
    """A card in a board of its own, with a page behind it that is longer than the window."""
    b = D / name; b.mkdir(); long = b / 'long.md'; long.write_text('The shop has lamps.\n\n' * 80); (b / 'text.md').write_text(f'The lamp of the shop, as it burns.\n\n![the lamp]({film.name})\n\n' if text else 'x'); shutil.copy(film, b)
    files = [f'The lamp={b / "text.md" if text else b / film.name}', f'All lamps={long}']
    r = hand.store(b, 'add', 'lamp', '--project', 'shop', '--title', 'Which lamp comes next?', '--kind', 'permission', '--summary', 'The shop has room for one more lamp, for an hour of work.', '--yes', 'It is bought.', '--no', 'The place stays empty.', *[x for f in files for x in ('--file', f)]); assert not r.returncode, r.stderr
    h = hand.Hand(b, 100, 50); h.does('\r', 600); return h

def colours(h):
    h.shot(D / 'now.png'); px = Image.open(D / 'now.png').convert('RGB').getcolors(1 << 24); return tuple(sum(n for n, c in px if all(abs(a - b) < 40 for a, b in zip(c, k))) > 5000 for k in (RED, BLUE))

def sent(h, seconds):
    """How many pictures of rows come while nobody touches it."""
    was = len(h.images); all = set(h.images); end = time.time() + seconds
    while time.time() < end: h.take(100, quiet=100); all |= set(h.images)
    return len(all) - was

def plays(name, text):
    h = opened(name, gif, text); seen = []; end = time.time() + 12
    while time.time() < end and len(seen) < 5:
        h.take(60, quiet=60); c = colours(h)
        if c in ((True, False), (False, True)) and seen[-1:] != [c]: seen.append(c)
    ok(f'{name}: it goes from red to blue and back, again and again', len(seen) == 5, seen)
    h.does('G', 800); h.take(600, quiet=600); ok(f'{name}: out of view nothing is drawn', sent(h, 1.5) == 0 and colours(h) == (False, False), colours(h))
    h.does('gg', 600); ok(f'{name}: and it goes on when it comes back', hand.until(h, lambda: colours(h)[0], 5) and hand.until(h, lambda: colours(h)[1], 5)); h.kill()

if len(sys.argv) > 2:
    h = opened('film', pathlib.Path(sys.argv[1])); cpu = lambda: subprocess.run(['ps', '-o', 'time=,rss=', '-p', str(h.pid)], capture_output=True, text=True).stdout.split()
    h.take(1000, quiet=1000); a = cpu(); n = sent(h, float(sys.argv[2])); print('pictures of rows:', n, 'processor and memory before and after:', a, cpu()); h.shot(D / 'film.png'); h.kill(); raise SystemExit
plays('a file of the card', ''); plays('in the text', 'yes'); raise SystemExit(bool(bad))

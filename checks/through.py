#!/usr/bin/env python3
"""The proof that the board lets the wallpaper through: a normal pane at the left and the board at the right, over a bright and a
dark picture, at rest, in an entry and in the middle of the slide. The pictures are the ones that the board sends, laid over the
wallpaper with their own alpha, as a terminal does it. It is not a photo of Ghostty.   through.py FOLDER"""
import pathlib, shutil, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
import hand
out = pathlib.Path(sys.argv[1]); d = hand.TMP / 'through/board'; shutil.rmtree(d.parent, ignore_errors=True); out.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True)
def paper(bright):
    w = Image.new('RGB', (147 * 16, 47 * 33)); p = ImageDraw.Draw(w)
    for y in range(w.height): t = y / w.height; p.line((0, y, w.width, y), fill=tuple(int(a + (b - a) * t) for a, b in zip(*(((250, 225, 180), (120, 190, 235)) if bright else ((10, 14, 40), (60, 12, 50))))))
    for i in range(-20, 60): p.line((i * 90, 0, i * 90 + 700, w.height), fill=(255, 250, 240) if bright else (34, 40, 90), width=14)
    return w
h = hand.Hand(d, 73, 47); half = 73 * 16; shots = []
def grab(name):
    for kind in (True, False):
        w = paper(kind); right = w.crop((half + 16, 0, 2 * half + 16, w.height)); f = out / 'half.png'; h.shot(f, right); w.paste(Image.open(f), (half + 16, 0)); f.unlink()
        p = ImageDraw.Draw(w); p.rectangle((half, 0, half + 16, w.height), fill=(24, 19, 38)); font = ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', 26)
        for i, l in enumerate(('$ a normal pane', 'its ground is that of the terminal')): p.text((40, 40 + i * 33), l, font=font, fill=(20, 20, 30) if kind else (220, 217, 230))
        w.resize((w.width // 2, w.height // 2)).save(out / f'{name}-{"bright" if kind else "dark"}.png', optimize=True)
def clear():
    """How much of the board covers the wallpaper wholly, of 100."""
    all = [i for r in h.rows.values() for i, *_ in r if i in h.images]; px = b''.join(h.images[i][2][3::4] for i in all); return 100 * px.count(255) / len(px)
grab('list'); print(f'the list covers {clear():.1f} of 100 wholly'); h.does('j\r', 900); grab('entry'); print(f'an entry covers {clear():.1f} of 100 wholly')
h.does('C'); h.does('fine'); h.does('\r', 600); h.send('\x01O')
for _ in range(5): h.take(300, until=hand.END)
grab('slide'); h.kill()

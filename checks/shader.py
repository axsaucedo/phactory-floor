#!/usr/bin/env python3
"""A selection in the floor as the host user sees it: the floor runs in a ph of our own, a window with the shader takes what ph sends, and ph's own shader
runs over that picture. PH_SOURCE is a checkout of ph, and its shader check has the packages: PH_SOURCE=FOLDER FOLDER/tmp/venv/bin/python checks/shader.py [PICTURE.png]"""
import base64, json, os, pathlib, re, select, sys, time
PH_SOURCE = pathlib.Path(os.environ.get('PH_SOURCE') or sys.exit('PH_SOURCE=FOLDER names a checkout of https://github.com/axsaucedo/phantom-factory')); sys.path[:0] = [str(PH_SOURCE / 'tools')]
import numpy as np, pyte
from PIL import Image
import hand, house, shadercheck as S, answers
CW, CH, COLS, ROWS = 16, 33, 72, 48
class Screen(pyte.Screen):
    def draw(self, data): super().draw(data); self.last = data[-1:]
class Window(house.House):
    """What ph sends, as cells, pictures and the numbers for the shader."""
    def __init__(self):
        self.pal, self.pics = [0] * 256, {}; self.screen = pyte.Screen(COLS, ROWS); self.stream = pyte.ByteStream(self.screen); self.raw = b''; super().__init__(COLS, ROWS)
    def frame(self, kind, b):
        if kind == b'J': r = json.loads(b); r['shader'] = r['shader'] or r['op'] == 'ui'; r.get('facts', {}).update(fg='bbbbbb', bg='000000'); b = json.dumps(r).encode()
        super().frame(kind, b)
    def window(self, seconds):
        end = time.time() + seconds
        while (left := end - time.time()) > 0:
            if not select.select([self.s], [], [], left)[0]: break
            b = self.s.recv(1 << 16)
            if not b: raise SystemExit('ph has closed the window: ' + (house.P / 'daemon.log').read_text()[-400:])
            self.raw += b
            while len(self.raw) >= 5 and len(self.raw) >= 5 + (n := int.from_bytes(self.raw[1:5], 'big')):
                kind, f, self.raw = self.raw[:1], self.raw[5:5 + n], self.raw[5 + n:]
                if kind == b'O': self.feed(f)
        return 0, 0
    def until(self, f, seconds=40):
        """Until the floor says so itself: on a full Mac it starts and answers late, and a key that comes before that is lost."""
        end = time.time() + seconds
        while not (there := f()) and time.time() < end: self.window(.1)
        self.window(.5); return there
    def feed(self, b):
        for m in re.finditer(rb'\x1b\]4((?:;\d+;#[0-9a-f]{6})+)\x1b\\', b):
            for i, c in re.findall(rb';(\d+);#([0-9a-f]{6})', m[1]): self.pal[int(i)] = int(c, 16)
        for keys, data in re.findall(rb'\x1b_G([^;\x1b]*);([^\x1b]*)\x1b\\', b):
            k = dict(x.split(b'=') for x in keys.split(b','))
            if k.get(b't') == b'f' and b's' in k: self.pics[int(k[b'i'])] = Image.frombytes('RGBA', (int(k[b's']), int(k[b'v'])), pathlib.Path(base64.b64decode(data).decode()).read_bytes())
        b = re.sub(rb'\x1b_G.*?\x1b\\', b'', b, flags=re.S); b = re.sub(rb'\x1b\].*?(\x1b\\|\x07)|\x1b\[\d* q', b'', b, flags=re.S)
        one = hand.PLACE + rb'(?:' + hand.MARK + rb')*'   # a repeat is written out: pyte does not know it
        self.stream.feed(re.sub(rb'(' + one + rb'|[ -~])\x1b\[(\d+)b', lambda m: m[1] + (hand.PLACE if m[1].startswith(hand.PLACE) else m[1]) * int(m[2]), b))
    def picture(self):
        im = Image.new('RGBA', (COLS * CW, ROWS * CH), (0, 0, 0, 255)); bold = set()
        for y in range(ROWS):
            col = -1
            for x in range(COLS):
                c = self.screen.buffer[y][x]
                if c.data[:1] != S.PLACE: col = -1; continue
                col = hand.MARKS.index(ord(c.data[2])) if len(c.data) > 2 else col + 1; p = self.pics.get(int(c.fg, 16) if re.fullmatch('[0-9a-f]{6}', c.fg) else -1)
                if c.bold: bold.add(y)
                if p: im.alpha_composite(p.crop((col * CW, 0, col * CW + CW, CH)), (x * CW, y * CH))
        return im.convert('RGB'), bold
def main():
    d = answers.floor('shader'); shown = lambda: (d / '.shown.txt').read_text() if (d / '.shown.txt').exists() else ''; late = os.environ.get('SHADER_LATE', '0'); (d / 'lamp.md').write_text('It is made up.\n'); hand.store(d, 'end', 'three', 'gone'); w = Window(); out = []
    try:
        w.ph('new', '-n', 'board', 'env', f'PATH={hand.env(d)["PATH"]}', f'BOARD_DIR={d}', 'sh', '-c', f'sleep {late}; exec "$0"', str(hand.BOARD)); w.until(shown); w.types('\r', .1); w.until(lambda: '\nentry ' in '\n' + shown()); w.types('gg', .5); plain, was = w.picture()
        w.types('J', .1); w.until(lambda: w.picture()[1]); w.types('j', .1); w.until(lambda: len(w.picture()[1]) > 1); im, bold = w.picture(); a = np.asarray(im).astype(int); ground = (a == (50, 34, 77)).all(axis=2); rows = {y for y in range(ROWS) if ground[y * CH:(y + 1) * CH].sum() > 200}
        looks = np.asarray(S.Shader().run(im, w.pal)).astype(int); left = int(((np.abs(looks - (50, 34, 77)).max(axis=2) < 3) & ground).sum())
        out = [('nothing is selected: no row is bold', not was, was), ('something is selected', len(rows) > 1, rows), ('each row with something selected is bold, and no other', rows == bold, (rows, bold)), (f'the shader draws its look on all of it ({left} of {ground.sum()} pixels are not)', ground.sum() > 5000 and left < ground.sum() / 200, left)]
        if len(sys.argv) > 1:
            both = Image.new('RGB', (im.width * 2 + 20, im.height), '#555'); both.paste(im, (0, 0)); both.paste(Image.fromarray(looks.astype('uint8')), (im.width + 20, 0)); both.save(sys.argv[1])
    finally: w.close()
    for name, good, more in out: print('ok  ' if good else 'FAIL', name, '' if good else more)
    print('failed:', ', '.join(o[0] for o in out if not o[1]) or 'none'); sys.exit(not out or any(not o[1] for o in out))
if __name__ == '__main__': main()

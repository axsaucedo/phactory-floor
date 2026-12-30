#!/usr/bin/env python3
"""After an answer the list stays where it was, and the mark is on the card that has moved up into the place, or on the one above it if it was the last. By mouse and by
key. A card that comes or changes meanwhile moves nothing, also not for somebody who has scrolled away from the mark."""
import os, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand
until = hand.until; bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
class Floor:
    def __init__(self, name, ids, blocks=()):
        d = self.d = hand.TMP / f'mark-{name}' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); (d / '.wide').write_text('0123'); (d / '.view').write_text('cards')
        for id in ids: self.add(id, *(['--blocks'] if id in blocks else []))
        self.h = hand.Hand(d, 65, 47); self.st = self.h.state; until(self.h, lambda: self.st().get('entries') == str(len(ids))); self.h.does('g', 400)
    def add(self, id, *a, title=None): r = hand.store(self.d, 'add', id, '--project', 'shop', '--title', title or f'What becomes of {id}?', '--kind', 'permission', '--yes', 'It is done.', '--no', 'It is not.', '--summary', 'The shop has room for one more, for an hour of work.', *a); assert not r.returncode, r.stderr
    def at(self): return self.st().get('id'), int(self.st().get('list') or 0)
    def to(self, id): self.h.to(id, whole=True)
    def key(self, id): self.to(id); was = self.at(); self.h.does('\r', 700); until(self.h, lambda: self.st().get('screen') == 'entry'); self.h.does('\x01y', 900); until(self.h, lambda: self.st().get('screen') == 'overview'); return was
    def nos(self):
        """The No of each card on the screen, from the top: where its red letters are."""
        f = hand.TMP / f'mark-{os.getpid()}.png'; self.h.settle(500); self.h.shot(f); from PIL import Image; i = Image.open(f).convert('RGB'); w = i.size[0]; out = []; last = -99
        for y in range(120, i.size[1] - 90):
            if any((p := i.getpixel((x, y)))[0] > 200 and 60 < p[1] < 140 and 90 < p[2] < 180 for x in range(w - 180, w - 90)):
                if y - last > 30: out.append(y)
                last = y
        return [(w - 120, y + 8) for y in out]
    def click(self, k): x, y = self.nos()[k]; self.h.does(f'\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m', 900); return x, y
    def said(self): return {e['id'] for e in hand.entries(self.d) if ((e.get('answer') or {}).get('yes') or {}).get('sent')}
    def answered(self, n): return until(self.h, lambda: len(self.said()) == n)
MANY = [f'c{i:02}' for i in range(14)]
def example():
    f = Floor('example', ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'], blocks=('h',)); f.key('e'); f.answered(1); f.h.settle(1500); ok('the card that moves up into the Top 5 has the mark, also from below what is blocking', until(f.h, lambda: f.at()[0] == 'f', 5), f.at()); f.h.kill()
def middle_key():
    f = Floor('middle-key', MANY); was = f.key('c07'); f.answered(1); f.h.settle(1500); ok('by key, in the middle: the next card has the mark, and the list stays', f.at() == ('c08', was[1]), (was, f.at())); f.h.kill()
def last_key():
    f = Floor('last-key', MANY); f.key('c13'); f.answered(1); f.h.settle(1500); a = f.at(); ok('by key, the last one: the card above has the mark, and the list is not at its top', a[0] == 'c12' and a[1] > 5, a); f.h.kill()
def middle_mouse():
    f = Floor('middle-mouse', MANY); f.h.send('\x1b[<65;300;700M' * 6); until(f.h, lambda: f.at()[1] == 6); f.h.settle(700); was = f.at()[1]; f.click(2); f.answered(1); f.h.settle(1500); no = min(f.said()); after = f'c{int(no[1:]) + 1:02}'
    ok('by mouse, after scrolling: the next card has the mark, and the list stays', was > 0 and f.at() == (after, was), (was, no, f.at())); f.h.kill()
def last_mouse():
    f = Floor('last-mouse', MANY); f.h.does('G', 700); f.click(-1); f.answered(1); f.h.settle(1500); no = min(f.said()); a = f.at(); ok('by mouse, the last one: the card above has the mark, and the list is not at its top', no == 'c13' and a[0] == 'c12' and a[1] > 5, (no, a)); f.h.kill()
def one_comes():
    f = Floor('one-comes', MANY); f.to('c09'); was = f.at(); time.sleep(11); f.add('new', '--place', '12'); until(f.h, lambda: f.st().get('entries') == '15'); f.h.settle(1200); ok('a card that comes when nobody has pressed a key for a while leaves the mark and the list', f.at() == was and was[1] > 0, (was, f.at()))
    f.h.does('g', 400); f.h.send('\x1b[<65;300;700M' * 8); f.h.settle(700); was = f.at(); f.add('c13', title='And what becomes of c13 now?'); f.h.settle(2500); ok('and who has scrolled away from the mark stays there', was[1] > 5 and f.at() == was, (was, f.at())); f.h.kill()
def laid_out_anew():
    f = Floor('laid-out-anew', MANY); f.h.send('\x1b[<65;300;700M' * 6); until(f.h, lambda: f.at()[1] == 6); f.h.settle(700); was = f.at(); os.kill(f.h.pid, signal.SIGWINCH); f.h.settle(1500); ok('who has scrolled away stays there also when the screen is laid out anew, as for metrics that fail late', was[1] == 6 and f.at() == was, (was, f.at())); f.h.kill()
def leaves_top():
    f = Floor('leaves-top', MANY); was = f.key('c02'); f.answered(1); f.h.settle(1500); ok('one that leaves the Top 5: the next one has the mark in its place', f.at() == ('c03', was[1]), (was, f.at())); f.h.kill()
CASES = {f.__name__: f for f in (example, middle_key, last_key, middle_mouse, last_mouse, one_comes, laid_out_anew, leaves_top)}
if __name__ == '__main__':
    if case := os.environ.get('CASE'): CASES[case](); sys.exit(bool(bad))
    def one(c): r = subprocess.run([sys.executable, __file__], env={**os.environ, 'CASE': c}, capture_output=True, text=True); print((r.stdout + r.stderr[-900:]).strip(), flush=True); return c if r.returncode else None
    with ThreadPoolExecutor(4) as ex: bad = [c for c in ex.map(one, CASES) if c]
    print('failed:', ', '.join(bad) if bad else 'none'); sys.exit(bool(bad))

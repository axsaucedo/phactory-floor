#!/usr/bin/env python3
"""Two floors on the same made-up cards take turns on one card: every word is there once, and goes out once."""
import collections, os, re, sys, time
import hand
from kept import Play, LAMP
real, n = os.getpid, 0
def floor(p):   # each with a state file of its own
    global n; n += 1; os.getpid = lambda k=n: real() * 10 + k
    try: return hand.Hand(p.d, 100, 40, pictures=False, **p.more)
    finally: os.getpid = real
p = Play('two-away', floor='cat >> GOT; echo typed'); p.h.kill(); a, b = floor(p), floor(p); bad = []
def on(h): h.to('logo'); h.does('\r', 700); assert hand.until(h, lambda: h.state().get('screen') == 'entry'), h.state()
def pause(secs=3):   # both go on drawing meanwhile; the known limit is about a second
    end = time.time() + secs
    while time.time() < end: [h.take(150, quiet=150) for h in (a, b) if h]
def write(h, t): h.does('C', 400); h.does(t, 200); h.does('\r', 600); pause()
def back(h): h.does('\x7f', 1200); pause()
def look(what, want):
    c = lambda: collections.Counter(t for t, _ in p.words('logo')); good = hand.until(a, lambda: c() == collections.Counter(want), 8); pause(1); good = good and c() == collections.Counter(want)
    print('ok  ' if good else 'FAIL', what, '' if good else (want, dict(c())), flush=True); good or bad.append(what)
got = lambda: collections.Counter(re.findall(r'\bz\d+q\b', p.got.read_text() + ((p.d.parent / 'notes').read_text() if (p.d.parent / 'notes').is_file() else '')))
def out(what, want):
    good = hand.until(a, lambda: got() == collections.Counter(want), 15); print('ok  ' if good else 'FAIL', what, '' if good else (want, dict(got())), flush=True); good or bad.append(what)
def away(h): h.does('g', 300); [h.does('j', 300) for _ in range(5)]; assert h.state().get('id') != 'logo', h.state(); pause()
all = []
for i in range(1, 3):   # one writes while the other stands on another card; that one comes back, looks, and writes itself
    w, o = (a, b) if i % 2 else (b, a); away(o); on(w); write(w, f'z{2 * i - 1}q'); back(w); all.append(f'z{2 * i - 1}q'); look(f'round {i}: one writes while the other is away', all)
    o.to('logo'); pause(); look(f'round {i}: the other comes back to the card', all); on(o); pause(); look(f'round {i}: and opens it', all); write(o, f'z{2 * i}q'); all.append(f'z{2 * i}q'); look(f'round {i}: and writes', all); back(o)
on(a); a.does('\x01\r', 900); out('a sends all, once each', all)
a.kill(); b.kill(); print('failed:', '; '.join(bad) or 'none'); sys.exit(bool(bad))

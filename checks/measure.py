#!/usr/bin/env python3
"""How quick a board is, measured from outside in a terminal of our own: a key is written, and the time runs until
the end of the next picture is read back. That is the program's part only: ph and Ghostty are not in it.

  measure.py                              the board on the made-up entries, 100 by 55
  measure.py --keys FILE -- COMMAND ...   another board, side by side: its own keys, the same clock

FILE is JSON: {"sets": [{"name": "overview", "before": "keys that lead there", "keys": ["j", "k", ...]}, ...]},
and COMMAND gets FLOOR_DIR. --end is what ends a picture (default: the end of a synchronised update).
Before each key what is still coming is read away, so a picture that comes late is not counted for the next key.
Not through ph heavy: that would make the times wrong."""
import argparse, json, os, select, shutil, statistics, subprocess, sys, time
import hand

def cpu(pid):
    t = subprocess.run(['ps', '-o', 'cputime=', '-p', str(pid)], capture_output=True, text=True).stdout.strip().replace('-', ':').split(':')
    return sum(float(x) * 60 ** i for i, x in enumerate(reversed(t)))
def rss(pid): return int(subprocess.run(['ps', '-o', 'rss=', '-p', str(pid)], capture_output=True, text=True).stdout or 0) / 1024

def drain(h, quiet):
    n = 0
    while select.select([h.fd], [], [], quiet)[0]:
        n += len(os.read(h.fd, 1 << 16))
    return n

def key(h, k, end, quiet):
    drain(h, quiet)
    t, got = time.perf_counter(), b''
    os.write(h.fd, k.encode())
    while end not in got:
        if not select.select([h.fd], [], [], 1.0)[0]: return None
        got += os.read(h.fd, 1 << 16)
    return (time.perf_counter() - t) * 1000

def default_sets(d):
    es = hand.entries(d)
    size = lambda e, p: (d / p['file']).stat().st_size
    e, p = max(((e, p) for e in es for p in e['parts']), key=lambda x: size(*x))
    to = 'g' + 'j' * [x['id'] for x in es].index(e['id']) + '\r'
    words = 'this is a comment of one hundred letters that is typed to see how long each of them takes to show up, ok'
    return [
        {'name': 'overview: the mark moves', 'before': '', 'keys': ['j', 'k'] * 50},
        {'name': 'moving in a page, line by line', 'before': to, 'keys': ['j'] * 50 + ['k'] * 50},
        {'name': 'scrolling, half a page', 'before': '', 'keys': (['\x04'] * 5 + ['\x15'] * 5) * 10},
        {'name': 'typing a comment', 'before': 'jj\r', 'keys': list(words[:100]), 'after': '\r'},
        {'name': 'an entry opens, and goes back', 'before': '\x1b[27ug', 'keys': ['\r', '\x1b[27u', 'j'] * 7 + ['\r', '\x1b[27u', 'k'] * 7},
        {'name': 'a comment on the whole, and sent: the next one comes', 'before': '\x1b[27ug\r', 'keys': ['C', 'o', 'k', '\r', '\x01O'] * 7},
    ], f'{e["id"]}, part {p["file"]} ({size(e, p)} bytes)'

if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--cols', type=int, default=100); a.add_argument('--rows', type=int, default=55)
    a.add_argument('--keys'); a.add_argument('--brief', action='store_true', help='without the 20 s at rest'); a.add_argument('--name', default='the board'); a.add_argument('--end', default='\x1b[?2026l')
    a.add_argument('--quiet', type=float, default=0.3); a.add_argument('command', nargs='*')
    a = a.parse_args()
    d = hand.TMP / 'measure' / 'entries'; shutil.rmtree(d.parent, ignore_errors=True); d.parent.mkdir(parents=True)
    subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True)
    sets, on = (json.load(open(a.keys))['sets'], 'its own keys') if a.keys else default_sets(d)
    load = os.getloadavg()[0]
    h = hand.Hand(d, a.cols, a.rows, command=a.command or None, pictures=False)
    print(f'{a.name}: {a.cols} by {a.rows}, on {on}. Load of the Mac at the start: {load:.0f}')
    print('| | middle | 95 of 100 | slowest | over 16 ms | no picture |\n|---|---|---|---|---|---|')
    for s in sets:
        if s.get('before'): os.write(h.fd, s['before'].encode()); drain(h, 0.8)
        ts = [key(h, k, a.end.encode(), a.quiet) for k in s['keys']]
        ok = sorted(t for t in ts if t is not None)
        if s.get('after'): os.write(h.fd, s['after'].encode()); drain(h, 0.5)
        if ok: print(f'| {s["name"]}, {len(ts)} keys | {statistics.median(ok):.2f} ms | {ok[int(len(ok) * .95) - 1]:.2f} ms | {ok[-1]:.1f} ms | {sum(t > 16 for t in ok)} | {len(ts) - len(ok)} |')
        else: print(f'| {s["name"]} | no key gave a picture | | | | {len(ts)} |')
    if a.brief: h.kill(); sys.exit()
    drain(h, 3.0)
    c, t = cpu(h.pid), time.time(); wrote = drain(h, 20.0); c2 = cpu(h.pid)
    print(f'\nAt rest for {time.time() - t:.0f} s: {c2 - c:.2f} s of processor, {wrote} bytes drawn. Memory: {rss(h.pid):.0f} MB. Load at the end: {os.getloadavg()[0]:.0f}')
    h.close()

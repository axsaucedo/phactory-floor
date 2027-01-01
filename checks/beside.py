#!/usr/bin/env python3
"""The board where ph itself puts it: beside the phantom, in a ph of our own, with a stand-in for Claude Code that never thinks. PH=/path/of/a/ph
beside.py takes another ph than the one in PATH. A comment goes on the board with real keys, and has to stand in the file that ph hands to the phantom."""
import json, os, subprocess, sys, time
import hand, house
house.PH = os.environ.get('PH', house.PH); P = house.P; bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more)
    if not good: bad.append(what)
d = P / 'phantom/board'
class Ours(house.House):
    """The phantom is on here, and what it runs is the stand-in."""
    def before(self):
        self.env['PH_TERMINAL'] = house.me()   # ph hands our letters over only after a key of a person
        (P / 'settings.json').write_text(json.dumps({'phantom': 'claude', 'panel': str(hand.BOARD)}))
        subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True)
H = Ours(169, 51)
try:
    panes = lambda: json.loads(H.ph('ls', '--json').stdout)
    H.types('\x01g', 4); H.window(5); ps = panes(); names = [(p['pane'], p.get('program')) for p in ps]
    b = next((p['pane'] for p in ps if p.get('program') == 'board'), None); ok('ph opens the board beside the phantom', b is not None, (names, H.ph('phantom').stdout, H.ph('phantom', 'panel').stdout))
    if b:
        H.ph('focus', b); n = H.window(1); shown = lambda: (d / '.shown.txt').read_text() if (d / '.shown.txt').exists() else ''; line = lambda: next((l for l in shown().split('\n') if l.startswith('at ')), '')
        def then(keys, there):   # the next key only once the board says that this one is done
            H.types(keys, .4); end = time.time() + 20
            while not there() and time.time() < end: H.window(.1)
        at = hand.ROOT / 'target/release/board.at'; at = at.read_text().strip() if at.exists() else 'nothing'; ok('its first line names the commit that it was built from', not at or f' at {at} of ' in shown().split('\n')[0], (at, shown()[:120]))
        then('j\r', lambda: '\nentry ' in shown()); H.window(1); was = line(); then('j', lambda: line() != was); then('\r', lambda: 'a comment is open' in shown()); H.types('from the board', 1); then('\r', lambda: ', not sent' in shown() and 'a comment is open' not in shown()); f = P / 'phantom/page-comments.txt'; H.window(1); then('\x01\r', lambda: f.exists() and 'from the board' in f.read_text())
        t = f.read_text() if f.exists() else ''; ok('a comment typed there is in the file for the phantom', 'from the board' in t and 'The three spikes are finished' in t, t)
        H.types('\x1b[27u', 1); H.types('q', 1.5); front = [p['pane'] for p in panes() if p.get('focused')]; ok('q goes over to the phantom, and the board stays', front == ['phantom'] and any(p.get('program') == 'board' for p in panes()), front)
        H.types('\x01z', 1.5); H.types('\x01z', 1.5); H.ph('close', b); H.window(2.5); ok('it cannot be closed', any(p.get('program') == 'board' for p in panes()), panes() and [(p['pane'], p.get('program')) for p in panes()])
finally: H.close()
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

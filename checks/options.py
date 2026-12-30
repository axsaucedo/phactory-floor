#!/usr/bin/env python3
"""What a session asks at its start is a card with Yes and No, as every card. After a restart Claude Code asks how it goes on: Yes is the summary, which it recommends,
and No the whole session. The same question in several sessions is one card. Where every answer changes a setting for good there is no Yes and no No: Enter goes to its tab.
options.py FILE writes pictures beside FILE."""
import base64, json, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand
until = hand.until; A = '\x01'; bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
WORDS = [('Resume from summary (instant, recommended)', True, False), ('Resume full session as-is', False, False), ("Don't ask again", False, True)]
def asks(code, name, age, size, words=WORDS, same='resume', text=None):
    lines = '\n'.join(f'  {"\u276f" if i == 0 else " "} {i + 1}. {w[0]}' for i, w in enumerate(words)); text = text or f'  This session is {age} old and {size}.\n\n  Resuming the full session uses a lot of your usage limits.'
    return {'code': code, 'pane': name, 'name': name, 'kind': 'dialog', 'agent': 'claude', 'about': '', 'folder': f'/{name}', 'asks': 'a question at its start', 'yes': '', 'no': '', 'since': 1000 + ord(code[0]), 'text': f'{text}\n\n{lines}\n\n  enter to confirm', 'same': same, 'age': age, 'size': size,
            'options': [{'n': i + 1, 'words': w, 'marked': i == 0, 'recommended': r, 'lasting': l} for i, (w, r, l) in enumerate(words)]}
FOUR = [asks('a1', 'docs', '11h', '692.4k tokens'), asks('b2', 'shop', '3h', '210k tokens'), asks('c3', 'bakery', '26h', '1.1m tokens'), asks('d4', 'harbour', '2h', '96k tokens')]
class Floor:
    def __init__(self, name, all, **more):
        d = self.d = hand.TMP / f'options-{name}' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); s = d.parent / 's'; s = s if len(str(s)) < 100 else hand.pathlib.Path(f'/tmp/floor-options-{os.getpid()}.s')
        self.f = d.parent / 'asks.json'; self.put(all); self.ph = hand.Ph(s); self.h = hand.Hand(d, 65, 47, PH_ASKS=str(self.f), PH_SOCK=str(s), **more); self.st = self.h.state; until(self.h, lambda: self.st().get('entries', '0') != '0')
    def put(self, all): n = self.f.with_suffix('.new'); n.write_text(json.dumps(all)); n.replace(self.f)
    def got(self): return [g[1] for g in self.ph.got if g[1].get('op') == 'answer' and g[1].get('text') != 'ready']
    def opens(self): self.h.does('g', 200); self.h.does('\r', 700); return until(self.h, lambda: self.st().get('screen') == 'entry')
    def shows(self): return (self.d / '.shown.txt').read_text()
    def look(self, what): len(sys.argv) > 1 and self.h.shot(sys.argv[1] + f'-{what}.png')
right = lambda g, a, n: (g['name'], g['text'], base64.b64decode(g['data']).decode()) == (a['code'], str(n), a['text'])

def all_of_them():
    f = Floor('all', FOUR); h = f.h; ok('the same question in four sessions is one card', f.st().get('entries') == '1' and '4 sessions: go on from a summary?' in f.shows(), (f.st(), f.shows()[:400])); f.opens(); f.look('four')
    for k in ('1', '2', 'y', 'n', A + '1', A + '3'): h.does(k, 300)
    ok('no number answers, and no plain key', not f.got() and f.st().get('screen') == 'entry', (f.got(), f.st())); h.does(A, 400); f.look('lit'); keys = f.st().get('keys', ''); ok('with C-a there are only yes and no', 'y_send_yes' in keys and 'n_send_no' in keys and '1_' not in keys, keys); h.does('x', 200)
    h.does(A + 'y', 900); until(h, lambda: len(f.got()) == 4); g = f.got(); ok('yes is the summary, for each with its own code and its own words', len(g) == 4 and all(right(x, a, 1) for x, a in zip(g, FOUR)) and not any('yes' in x for x in g), g)
    ok('and the list is there', until(h, lambda: f.st().get('screen') == 'overview'), f.st()); f.put([]); ok('from which it goes', until(h, lambda: 'go on from a summary' not in f.shows()), f.shows()[:300]); h.kill()
def a_no():
    f = Floor('no', FOUR[:1]); h = f.h; ok('one session has its name in the title', 'docs: go on from a summary?' in f.shows(), f.shows()[:300]); f.opens(); f.look('alone'); h.does(A + 'n', 900); until(h, f.got); g = f.got(); ok('no is the whole session', len(g) == 1 and right(g[0], FOUR[0], 2), g)
    f.put([]); until(h, lambda: 'go on from' not in f.shows()); late = asks('z9', 'harbour', '5h', '90k tokens'); f.put([late]); until(h, lambda: 'harbour: go on from' in f.shows()); f.opens(); h.does(A + 'y', 900); ok('another session that asks later gets its own answer', until(h, lambda: len(f.got()) == 2) and right(f.got()[1], late, 1), f.got()); h.kill()
def alone():
    f = Floor('alone', FOUR[:1]); h = f.h; f.opens(); f.put(FOUR[:2]); ok('while one reads a second session may come to the same card', until(h, lambda: '2 sessions' in f.shows()) and f.st().get('screen') == 'entry', (f.st(), f.shows()[:300]))
    f.ph.reply = {'ok': False, 'err': 'the question has changed'}; h.does('\x7f', 500); f.opens(); h.does(A + 'y', 900); ok('what ph refuses is said, and stays', until(h, lambda: 'not sent' in f.shows()), f.shows()[:300]); h.kill()
def others():
    trust = [('Use this and all future servers', False, True), ('Use this server', False, True), ('Continue without', False, True)]; went = hand.TMP / 'options-went'; went.unlink(missing_ok=True); cli = hand.TMP / 'options-ph'; cli.write_text(f'#!/bin/sh\n[ "$1" = focus ] && echo "$2" >> {went}\nexit 0\n'); cli.chmod(0o755)
    new = {**asks('e5', 'garden', '', '', trust, 'servers', '  New server found in this project: lamps'), 'options': [], 'same': ''}; # so ph gives it, and a login too
    f = Floor('others', [*FOUR[:2], new, {**new, 'code': 'f6', 'pane': 'till', 'name': 'till'}], PH_BIN=str(cli)); h = f.h; ok('what no yes or no answers is a card for each session', f.st().get('entries') == '3', f.shows()[:500])
    h.does('g', 200); [h.does('j', 200) for _ in range(4) if 'e5' not in f.st().get('id', '')]; f.look('servers'); ok('it has no yes and no no', 'e5' in f.st().get('id', ''), f.st())
    for k in ('y', 'n', A + 'y', A + 'n'): h.does(k, 300)
    ok('no key answers it', not f.got(), f.got()); h.calm(); h.send('\r'); h.settle(700); ok('Enter goes to its tab', until(h, went.exists) and went.read_text().split() == ['garden'] and f.st().get('screen') == 'overview' and not f.got(), (went.exists() and went.read_text(), f.st(), f.got())); h.kill()
CASES = {'all': all_of_them, 'no': a_no, 'alone': alone, 'others': others}
if __name__ == '__main__':
    if case := os.environ.get('CASE'): CASES[case](); sys.exit(bool(bad))
    def one(c): r = subprocess.run([sys.executable, __file__, *sys.argv[1:]], env={**os.environ, 'CASE': c}, capture_output=True, text=True); print((r.stdout + r.stderr[-900:]).strip(), flush=True); return c if r.returncode else None
    with ThreadPoolExecutor(3) as ex: bad = [c for c in ex.map(one, CASES) if c]
    print('failed:', ', '.join(bad) if bad else 'none'); sys.exit(bool(bad))

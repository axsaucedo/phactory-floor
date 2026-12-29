#!/usr/bin/env python3
"""The question of a session with numbered answers, as Claude Code asks it after a restart. The same question in several sessions is one card. A number answers
only behind C-a, for all of them or for the one that is chosen. What changes a setting for good goes to one session, and by a second press.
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
    f = Floor('all', FOUR); h = f.h; ok('the same question in four sessions is one card', f.st().get('entries') == '1' and '4 sessions: how do they go on?' in f.shows(), (f.st(), f.shows()[:400])); f.look('list')
    h.does('1', 400); h.does(A + '1', 400); ok('in the list no number answers', not f.got() and f.st().get('screen') == 'overview', (f.got(), f.st())); f.opens(); f.look('four')
    for k in '123yno': h.does(k, 250)
    ok('a plain number answers nothing', not f.got() and f.st().get('screen') == 'entry' and 'C-a' in f.st().get('bar', ''), (f.got(), f.st())); h.does(A, 400); f.look('lit'); keys = f.st().get('keys', '')
    ok('with C-a the keys say what each number does', '1_Resume_from_summary' in keys and '2_Resume_full' in keys and 'y_send' not in keys, keys); h.does('y', 400); ok('there is no yes to it', not f.got(), f.got())
    h.does(A + '1', 900); until(h, lambda: len(f.got()) == 4); g = f.got(); ok('C-a 1 answers each with its own code and its own words', len(g) == 4 and all(right(x, a, 1) for x, a in zip(g, FOUR)) and not any('yes' in x for x in g), g)
    ok('and the list is there', until(h, lambda: f.st().get('screen') == 'overview'), f.st()); f.put([]); ok('from which it goes', until(h, lambda: 'how do they go on' not in f.shows()), f.shows()[:300]); h.kill()
def one_of_them():
    f = Floor('one', FOUR); h = f.h; f.opens(); h.does('\x1b[C', 300); h.does('\x1b[B', 300); f.look('one'); ok('the arrows choose a session', f.st().get('at') == 'yes1', f.st()); ok('and the line of keys does not promise a yes by Enter', 'enter_' not in f.st().get('keys', '') and 'C-a' in f.st().get('keys', ''), f.st()); h.does('\r', 300); ok('Enter answers nothing there', not f.got(), f.got()); h.does(A + '2', 700); until(h, f.got); g = f.got()
    ok('C-a 2 then answers that one alone', len(g) == 1 and right(g[0], FOUR[1], 2), g); f.put([FOUR[0], *FOUR[2:]]); ok('the others stay on the card', until(h, lambda: '3 sessions: how do they go on?' in f.shows()), (f.st(), f.shows()[:600])); h.does(A + '1', 200) if f.st().get('screen') == 'entry' else (f.opens(), h.does('\x1b[A', 200), h.does(A + '1', 200))
    until(h, lambda: len(f.got()) > 1); ok('and nobody who has moved on is asked again', all(x['name'] != 'b2' for x in f.got()[1:]) and len(f.got()) > 1, f.got()); h.kill()
def lasting():
    f = Floor('lasting', FOUR); h = f.h; f.opens(); h.does(A + '3', 500); h.does(A + '3', 500); ok('what lasts never goes to several', not f.got() and f.st().get('screen') == 'entry' and 'one_session' in f.st().get('bar', ''), (f.got(), f.st())); h.does('\x1b[C', 300)
    h.does(A + '3', 500); ok('one press on one session says what it changes, and sends nothing', not f.got() and 'for_good' in f.st().get('bar', ''), (f.got(), f.st())); f.look('lasting'); h.does('\x1b[B', 300); h.does(A + '3', 500); ok('the second press on another session is a first one there', not f.got(), f.got())
    h.does(A + '3', 700); until(h, f.got); g = f.got(); ok('the same once more does it, for that one, and says twice', len(g) == 1 and right(g[0], FOUR[1], 3) and g[0].get('yes') == 'twice', g); h.kill()
def alone():
    f = Floor('alone', FOUR[:1]); h = f.h; ok('one session has its name in the title', 'docs: how does it go on?' in f.shows(), f.shows()[:300]); f.opens(); f.look('alone'); f.put(FOUR[:2]); ok('while one reads a second session may come to the same card', until(h, lambda: '2 sessions' in f.shows()) and f.st().get('screen') == 'entry', (f.st(), f.shows()[:300]))
    f.ph.reply = {'ok': False, 'err': 'the question has changed'}; h.does('\x7f', 500); f.opens(); h.does(A + '1', 900); ok('what ph refuses is said, and stays', until(h, lambda: 'not sent' in f.shows()), f.shows()[:300]); h.kill()
def others():
    trust = [('Use this and all future servers', False, True), ('Use this server', False, True), ('Continue without', False, True)]
    f = Floor('others', [*FOUR[:2], asks('e5', 'garden', '', '', trust, 'servers', '  New server found in this project: lamps'), asks('f6', 'till', '', '', WORDS[:2])]); h = f.h; ok('another question, or other answers to it, is a card of its own', f.st().get('entries') == '3', f.shows()[:500])
    h.kill(); f = Floor('servers', [asks('e5', 'garden', '', '', trust, 'servers', '  New server found in this project: lamps')]); h = f.h; f.opens(); f.look('servers'); h.does(A + '2', 500); n = len(f.got()); h.does(A + '2', 700); ok('where all of them last, each takes the second press', n == 0 and until(h, lambda: [g.get('yes') for g in f.got()] == ['twice']), f.got()); h.kill()
def two():   # what the card looks like, plain and with C-a
    f = Floor('two', FOUR[:2]); f.opens(); f.look('two'); f.h.does(A, 400); ok('two sessions, and the numbers glow with C-a', f.st().get('lit') == '1' and '2 sessions' in f.shows(), f.st()); f.look('two-lit'); f.h.kill()
CASES = {'two': two, 'all': all_of_them, 'one': one_of_them, 'lasting': lasting, 'alone': alone, 'others': others}
if __name__ == '__main__':
    if case := os.environ.get('CASE'): CASES[case](); sys.exit(bool(bad))
    def one(c): r = subprocess.run([sys.executable, __file__, *sys.argv[1:]], env={**os.environ, 'CASE': c}, capture_output=True, text=True); print((r.stdout + r.stderr[-900:]).strip(), flush=True); return c if r.returncode else None
    with ThreadPoolExecutor(3) as ex: bad = [c for c in ex.map(one, CASES) if c]
    print('failed:', ', '.join(bad) if bad else 'none'); sys.exit(bool(bad))

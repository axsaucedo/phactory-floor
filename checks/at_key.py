#!/usr/bin/env python3
"""What they answer is with ph at their key: ph looks for that key only for some seconds, and store.py takes longer on a full Mac. The Floor writes the message and
its ID down, hands it over itself, and store.py books it then. Whatever ends or fails in between, it goes out once, by a key of theirs, or it stays as not sent.
ph is the stand-in of states.py, which keeps IDs as ph does."""
import json, os, pathlib, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand, states
SUMMARY = 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.'
UP, DOWN = '\x1b[A', '\x1b[B'
class Floor:
    """A Floor with cards, a ph, and a python3 that is slow or fails as long as the file SLOW says so."""
    def __init__(self, name):
        self.D = D = hand.TMP / f'at-key-{name}'; shutil.rmtree(D, ignore_errors=True); self.d = d = D / 'phantom/board'; d.mkdir(parents=True); self.bad = []; self.h = None
        (D / 'ph').write_text(states.PH.replace('\\\\n', '\\n')); (D / 'ph').chmod(0o755); (D / 'got').write_text(''); (D / 'calls').write_text(''); (D / 'rows.json').write_text('[]'); (D / 'asks.json').write_text('[]'); (D / 'answers.json').write_text(json.dumps({'phantom': {'does': 'rest', 'since': 1}, 'answers': []}))
        (D / 'bin').mkdir(); py = D / 'bin/python3'; py.write_text(f'#!/bin/sh\n[ -e {D}/slow ] && . {D}/slow\nexec {sys.executable} "$@"\n'); py.chmod(0o755)
        self.sock = pathlib.Path(f'/tmp/floor-key-{os.getpid()}.s'); self.ph = hand.Ph(self.sock); self.take = states.floor(D); self.ph.then = self.take
        self.more = {'PATH': f'{D}/bin:{hand.env(d)["PATH"]}', 'PH_BIN': str(D / 'ph'), 'PH_NOTES': str(D / 'notes'), 'PH_DIR': str(D), 'PH_ANSWERS': str(D / 'answers.json'), 'PH_ASKS': str(D / 'asks.json'), 'PH_SOCK': str(self.sock)}
    def ok(self, what, good, more=''):
        print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
        if not good: self.bad.append(what)
    def slow(self, how=''): (self.D / 'slow').write_text(how) if how else (self.D / 'slow').unlink(missing_ok=True)
    def add(self, *a, title='Which lamp comes next?', inp='The shop needs a second lamp.\nIt hangs by the door.\n'):
        r = hand.store(self.d, 'add', 'lamp', '--title', title, '--project', 'shop', '--kind', 'decision', '--summary', SUMMARY, *(a or ('--yes', 'It is bought.', '--no', 'The place stays empty.')), inp=inp, **self.more); assert not r.returncode, r.stderr
    def card(self): return hand.entry(self.d, 'lamp')
    def got(self): return (self.D / 'got').read_text()
    def row(self): f = self.d / '.shown.txt'; return next((l for l in (f.read_text() if f.exists() else '').split('\n') if 'Which' in l and not l.startswith('entry')), '')
    def until(self, f, s=20): return hand.until(self.h, f, s)
    def start(self): (self.d / '.shown.txt').unlink(missing_ok=True); self.h = hand.Hand(self.d, 73, 40, pictures=False, **self.more); self.until(self.row)
    def open(self): self.h.does('g\r', 700); self.until(lambda: self.h.state().get('screen') == 'entry')
    def comment(self, words): self.h.does('C', 400); self.h.does(words); self.h.does('\r', 700)
    def kill(self): os.kill(self.h.pid, signal.SIGKILL); self.h.kill()
    def end(self): self.h and self.h.kill(); self.sock.unlink(missing_ok=True); return self.bad
    def drafts(self): a = self.card()['answer']; return sorted(c['text'] for c in a['comments'] + a['whole'] if not c['sent'])
    def sent(self): a = self.card()['answer']; return sorted(c['text'] for c in a['comments'] + a['whole'] if c['sent'])
# Python takes 6 s for each call.
def slow():
    f = Floor('slow'); f.add(); f.start(); f.open(); f.comment('the green one'); f.until(lambda: f.drafts() == ['the green one']); time.sleep(1); f.slow('sleep 6'); t = time.time(); f.h.send('\x01y')
    while not f.got() and time.time() - t < 20: f.h.take(20, quiet=20)
    took = round((time.time() - t) * 1000); f.ok('ph has it within 500 ms of the key', took <= 500, f'{took} ms'); f.ok('and the card says so before Python is through', f.until(lambda: 'you answered' in f.row() and 'it has arrived' in f.row(), 3), f.row())
    f.slow(); f.ok('then it is written down as sent', f.until(lambda: f.sent() == ['the green one'] and f.card()['answer']['yes']['sent'] and f.card()['state'] == 'progress', 30), f.card()); f.h.settle(1500); f.ok('it went out once', f.got().count('the green one') == 1 and f.got().count('Yes: It is bought.') == 1, f.got()); f.ok('and nothing is left beside the cards', f.until(lambda: not list((f.d / '.typed').glob('*'))), list((f.d / '.typed').glob('*'))); return f.end()
# The message is to the letter what store.py makes of the same card. What is on it, the keys, and what they are for store.py.
ODD = {'comments': [{'part': 'lamp.md', 'line': 1, 'quote': 'a "second" lamp', 'text': 'two lines\nand a blank one\n\nthen the end  '}, {'part': 'lamp.summary.md', 'line': 2, 'quote': 'one \\ more', 'text': 'a lamp \U0001f4a1, "green"\u2028or red\r\nor blue'}, {'part': 'gone.md', 'line': 3, 'quote': '', 'text': 'tab\there'}], 'whole': [{'text': 'on all of it: "yes, but"\n'}, {'text': 'and once more'}], 'yes': None, 'each': []}
THREE = ('--yes', 'All go out.', '--no', 'None goes.', '--ask', 'The "first" one', '--ask', 'The second', '--ask', 'The third')
TEXTS = {'yes': ((), None, '\x01y', 'yes', []), 'no': ((), None, '\x01n', 'no', []), 'yes and comments': ((), ODD, '\x01y', 'yes', []), 'only comments': ((), ODD, '\x01\r', None, []), 'ways': (('--yes', 'In the window.', '--no', 'In its box.', '--ways', '3'), None, '\x01y', 'yes', []), 'ways and comments': (('--yes', 'In the window.', '--no', 'In its box.', '--ways', '3'), ODD, '\x01y', 'yes', []), 'ways, no, comments': (('--yes', 'In the window.', '--no', 'In its box.', '--ways', '3'), ODD, '\x01n', 'no', []),
    'all yes': (THREE, None, '\x01y', None, ['yes'] * 3), 'all no': (THREE, ODD, '\x01n', None, ['no'] * 3), 'one of three': (THREE, None, [UP + DOWN + DOWN, '\x01y', '\x01\r'], None, ['yes', None, None]), 'one apart': (THREE, ODD, [UP + DOWN + DOWN, '\x01n', UP * 9, '\x01y'], None, ['no', 'yes', 'yes'])}
def text(name):
    a, drafts, press, yes, each = TEXTS[name]; f = Floor('text-' + name.replace(' ', '-').replace(',', '')); f.add(*a, title='Which "lamp" is it, \U0001f4a1 or \\ none?')
    if drafts: r = hand.store(f.d, 'save', 'lamp', inp=json.dumps(drafts), **f.more); assert not r.returncode, r.stderr
    f.start(); other = f.D / 'other'; shutil.copytree(f.d, other); r = hand.store(other, 'send', 'lamp', inp=json.dumps({'asked_as': f.card()['asked_as'], 'yes': yes, 'each': each})); assert not r.returncode, r.stderr; want = (other / 'sent-to-the-phantom.txt').read_text().rstrip()
    f.open()
    for k in [press] if isinstance(press, str) else press: f.h.does(k, 500)
    f.until(f.got); f.ok('one message', f.got().count('On the Phactory Floor') == 1, f.got()); f.ok('to the letter that of store.py', f.got().rstrip() == want, f'\n{f.got()!r}\n{want!r}')
    same = lambda: (lambda x, y: x == y)(*[(e['state'], [x and (x['is'], bool(x['sent'])) for x in [e['answer']['yes'], *e['answer'].get('each', [])]], [(c['text'], bool(c['sent'])) for k in ('comments', 'whole') for c in e['answer'][k]]) for e in (f.card(), hand.entry(other, 'lamp'))])
    f.ok('and the card is written down in the same way', f.until(same), (f.card(), hand.entry(other, 'lamp'))); return f.end()
# The Floor is killed on the way. Meanwhile they have written one more comment, which saves the card anew.
def killed(name):
    has = name == 'killed after'; f = Floor(name.replace(' ', '-')); f.add(); f.start(); f.open(); f.comment('the green one'); f.until(lambda: f.drafts() == ['the green one'])
    if has: f.slow('[ "$2" = send ] && { sleep 1; exit 1; }')
    else: f.ph.then = lambda j: time.sleep(60) if j.get('op') == 'floor' else None; (f.D / 'hangs').write_text('') ; (f.D / 'refuses').write_text('')
    f.h.does('\x01y', 300); f.until(lambda: f.got() if has else 'progress' in f.row()); f.h.does('g', 200); f.h.to('lamp'); f.h.does('\r', 700); f.until(lambda: f.h.state().get('screen') == 'entry'); f.comment('one more'); f.until(lambda: 'one more' in f.drafts()) if not has else f.h.settle(800); f.kill(); time.sleep(1.5)
    f.slow(); f.ph.then = f.take; (f.D / 'refuses').unlink(missing_ok=True); (f.D / 'hangs').unlink(missing_ok=True); f.start(); f.h.settle(2500)
    if has:
        f.ok('what ph has is written down as sent at the next start', f.until(lambda: f.sent() == ['the green one'] and f.card()['answer']['yes']['sent'] and f.card()['state'] == 'progress'), f.card()); f.ok('what they wrote then is not', f.drafts() == ['one more'], f.card()['answer']); f.ok('its row says who has it', f.until(lambda: 'it has arrived' in f.row()), f.row()); f.ok('and it went out once', f.got().count('the green one') == 1 and 'one more' not in f.got(), f.got())
    else:
        f.ok('what ph does not have is not sent, and all words are there', f.until(lambda: f.drafts() == ['one more', 'the green one'] and not f.card()['answer']['yes']['sent'] and f.card()['state'] == 'open'), f.card()); f.ok('nothing goes out by itself', not f.got(), f.got())
        f.open(); f.h.does('\x01y', 700); f.ok('their key sends it, once', f.until(lambda: f.sent() == ['one more', 'the green one']) and f.got().count('the green one') == 1 and f.got().count('Yes: It is bought.') == 1, f.got())
    return f.end()
# The same for a card that is answered in a session: the session has it once, and the phantom too.
def session():
    f = Floor('session'); entered = lambda: [g[1] for g in f.ph.got if g[1]['op'] == 'enter' and g[1]['text'] != 'ready']
    def then(j):
        if j.get('op') == 'enter' and j.get('id'): a = json.loads((f.D / 'answers.json').read_text()); a['answers'].append({'id': j['id'], 'pane': 'shop', 'state': 'entered', 'why': '', 'before': 0}); (f.D / 'answers.json').write_text(json.dumps(a)); return {'ok': True, 'text': 'entered'}
        return f.take(j)
    f.ph.then = then; f.add('--enter', 'shop', 'yes, hang it', 'no, wait'); f.start(); f.open(); f.comment('the green one'); f.until(lambda: f.drafts() == ['the green one']); time.sleep(1); f.slow('[ "$2" = send ] && { sleep 1; exit 1; }'); f.h.does('\x01y', 300); f.until(f.got); f.h.settle(800); f.kill(); time.sleep(1.5); f.slow(); f.start(); f.h.settle(2500)
    f.ok('what the session has is written down as sent at the next start', f.until(lambda: f.sent() == ['the green one'] and f.card()['answer']['yes']['sent'] and f.card()['state'] == 'progress'), f.card()); f.ok('its row says who has it', f.until(lambda: 'shop has it' in f.row()), f.row()); f.ok('the session got it once', len(entered()) == 1, entered()); f.ok('and the phantom too', f.got().count('the green one') == 1, f.got()); return f.end()
# ph or the disk does not take it.
def fails(name):
    f = Floor(name); f.add(); f.start(); f.open(); f.comment('the green one'); f.until(lambda: f.drafts() == ['the green one']); f.h.settle(1200); away = f.sock.with_suffix('.away'); mute = lambda j: time.sleep(20) if j.get('op') == 'floor' else None
    if name == 'refuses': (f.D / 'refuses').write_text('')
    if name == 'silent': f.ph.then = mute; (f.D / 'hangs').write_text('') ; (f.D / 'refuses').write_text('')
    if name == 'gone': f.sock.rename(away); (f.D / 'ph').chmod(0o644)
    if name == 'disk': (f.d / '.typed').mkdir(exist_ok=True); (f.d / '.typed').chmod(0o555); f.d.chmod(0o555)
    if name == 'dumb': (f.D / 'hangs').write_text('9')   # it takes it and never says so
    f.h.does('\x01y', 700)
    if name == 'dumb': f.ok('what ph has and does not say is found in its list', f.until(lambda: 'it has arrived' in f.row(), 40), f.row()); f.ok('once', f.got().count('the green one') == 1 and f.until(lambda: f.sent() == ['the green one']), f.got()); return f.end()
    if name == 'disk': f.until(lambda: f.h.state().get('refused') == '1'); f.h.does('\x7f', 700)   # nothing went out, so the card is still open
    f.ok('the row says that it is not sent', f.until(lambda: 'not sent' in f.row(), 30), f.row()); f.h.state().get('screen') == 'entry' or f.open(); why = {'refuses': 'cannot be written', 'silent': 'ph did not answer', 'gone': 'ph did not answer', 'disk': 'the disk takes nothing'}[name]; f.ok('and the card why', f.until(lambda: f.h.state().get('refused') == '1'), f.h.state()); f.ok('in words', why in f.h.state().get('bar', '').replace('_', ' ') or why in (f.d / '.shown.txt').read_text(), (f.h.state(), (f.d / '.shown.txt').read_text()[:600])); f.ok('nothing went out', not f.got(), f.got())
    (f.D / 'refuses').unlink(missing_ok=True); (f.D / 'hangs').unlink(missing_ok=True); f.ph.then = f.take; (f.D / 'ph').chmod(0o755); away.exists() and away.rename(f.sock); f.d.chmod(0o755); (f.d / '.typed').exists() and (f.d / '.typed').chmod(0o755)
    f.ok('the words are there', f.until(lambda: f.drafts() == ['the green one']), f.card()['answer']); f.h.does('\x01y', 700); f.ok('a new key sends it, once', f.until(lambda: f.got()) and f.until(lambda: f.sent() == ['the green one'] and f.card()['answer']['yes']['sent']) and f.got().count('the green one') == 1 and f.got().count('Yes: It is bought.') == 1, (f.got(), f.card()['answer'])); return f.end()
# The card is another one than they have read, and the Floor has not seen that yet.
def changed(name):
    a = ('--enter', 'shop', 'yes, hang it', 'no, wait') if name == 'changed, for a session' else (); f = Floor(name.replace(' ', '-').replace(',', '')); f.add(*a); f.start(); f.open(); out = lambda: f.got() or [g for g in f.ph.got if g[1]['op'] == 'enter' and g[1]['text'] != 'ready']
    time.sleep(1); f.slow('sleep 4'); one = f.d / 'lamp.md'; one.write_text('The shop is sold.\n') if name != 'changed title' else (f.d / 'lamp.json').write_text((f.d / 'lamp.json').read_text().replace('Which lamp comes next?', 'Which shop is sold?')); f.h.does('\x01y', 500); f.h.settle(2500)
    f.ok('nothing goes out', not out(), out()); f.ok('and the card says why', 'has changed since' in f.h.state().get('bar', '').replace('_', ' ') or 'has changed since' in (f.d / '.shown.txt').read_text(), (f.h.state(), f.row())); f.slow(); f.h.settle(3000); f.ok('also not later', not out(), out()); f.ok('and it waits', f.card()['state'] == 'open' and not (f.card()['answer']['yes'] or {}).get('sent'), f.card()); return f.end()
CASES = {'slow': slow, 'session, killed after': session, **{f'text, {n}': lambda n=n: text(n) for n in TEXTS}, **{n: lambda n=n: killed(n) for n in ('killed after', 'killed before')}, **{n: lambda n=n: fails(n) for n in ('refuses', 'silent', 'gone', 'disk', 'dumb')}, **{n: lambda n=n: changed(n) for n in ('changed', 'changed title', 'changed, for a session')}}
if __name__ == '__main__':
    if len(sys.argv) > 1: sys.exit(bool(CASES[sys.argv[1]]()))
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); print(f'-- {n}\n{(r.stdout + r.stderr[-900:]).strip()}', flush=True); return n if r.returncode else None
    with ThreadPoolExecutor(4) as pool: bad = [b for b in pool.map(one, CASES) if b]
    print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

#!/usr/bin/env python3
"""What they answer is with ph at their key: ph looks for that key only for some seconds, and store.py takes longer on a full Mac. The Floor writes the message and
its ID down, hands it over itself, and store.py books it then. Whatever ends or fails in between, it goes out once, by a key of theirs, or it stays as not sent. A file alone never makes a yes.
ph is the stand-in of states.py, which keeps IDs as ph does."""
import json, os, pathlib, re, shutil, signal, subprocess, sys, threading, time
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
        self.sock = pathlib.Path(f'/tmp/floor-key-{os.getpid()}.s'); self.ph = hand.Ph(self.sock); self.ph.list = D / 'answers.json'; self.take = hand.floor(D); self.ph.then = self.take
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
ODD = {'comments': [{'part': 'lamp.md', 'line': 1, 'quote': 'a "second" lamp', 'text': 'two lines\nand a blank one\n\nthen the end  '}, {'part': 'lamp.summary.md', 'line': 1, 'quote': 'one \\ more', 'text': 'a lamp \U0001f4a1, "green"\u2028or red\r\nor blue'}, {'part': 'gone.md', 'line': 3, 'quote': '', 'text': 'tab\there'}], 'whole': [{'text': 'on all of it: "yes, but"\n'}, {'text': 'and once more'}], 'yes': None, 'each': []}
THREE = ('--yes', 'All go out.', '--no', 'None goes.', '--ask', 'The "first" one', '--ask', 'The second', '--ask', 'The third')
TEXTS = {'yes': ((), None, '\x01y', 'yes', []), 'no': ((), None, '\x01n', 'no', []), 'yes and comments': ((), ODD, '\x01y', 'yes', []), 'only comments': ((), ODD, '\x01\r', None, []), 'ways': (('--yes', 'In the window.', '--no', 'In its box.', '--ways', '3'), None, '\x01y', 'yes', []), 'ways and comments': (('--yes', 'In the window.', '--no', 'In its box.', '--ways', '3'), ODD, '\x01y', 'yes', []), 'ways, no, comments': (('--yes', 'In the window.', '--no', 'In its box.', '--ways', '3'), ODD, '\x01n', 'no', []),
    'all yes': (THREE, None, '\x01y', None, ['yes'] * 3), 'all no': (THREE, ODD, '\x01n', None, ['no'] * 3), 'one of three': (THREE, None, [UP + DOWN + DOWN, '\x01y', '\x01\r'], None, ['yes', None, None]), 'one apart': (THREE, ODD, [UP + DOWN + DOWN, '\x01n', UP * 9, '\x01y'], None, ['no', 'yes', 'yes'])}
def text(name):
    a, drafts, press, yes, each = TEXTS[name]; f = Floor('text-' + name.replace(' ', '-').replace(',', '')); f.add(*a, title='Which "lamp" is it, \U0001f4a1 or \\ none?')
    if drafts: r = hand.store(f.d, 'save', 'lamp', inp=json.dumps(drafts), **f.more); assert not r.returncode, r.stderr
    f.start(); other = f.D / 'other'; shutil.copytree(f.d, other, ignore=shutil.ignore_patterns('.*.new')); r = hand.store(other, 'send', 'lamp', inp=json.dumps({'asked_as': f.card()['asked_as'], 'yes': yes, 'each': each})); assert not r.returncode, r.stderr; want = (other / 'sent-to-the-phantom.txt').read_text().rstrip()
    f.open()
    for k in [press] if isinstance(press, str) else press: f.h.does(k, 500)
    f.until(f.got); f.ok('one message', f.got().count('On the Phactory Floor') == 1, f.got()); f.ok('to the letter that of store.py', f.got().rstrip() == want, f'\n{f.got()!r}\n{want!r}')
    same = lambda: (lambda x, y: x == y)(*[(e['state'], [x and (x['is'], bool(x['sent'])) for x in [e['answer']['yes'], *e['answer'].get('each', [])]], [(c['text'], bool(c['sent'])) for k in ('comments', 'whole') for c in e['answer'][k]]) for e in (f.card(), hand.entry(other, 'lamp'))])
    f.ok('and the card is written down in the same way', f.until(same), (f.card(), hand.entry(other, 'lamp'))); return f.end()
# The Floor is killed on the way. Meanwhile they have written one more comment, which saves the card anew. A file is no key: at the next start nothing is
# written down as sent, the card says that it may have gone out, and their next key sends only what ph does not have.
DOUBT = 'it may have gone out already'
TO = r'\n    To version [0-9a-f]{4} of the card, asked \d{4}-\d\d-\d\d \d\d:\d\d UTC'
def cut(f, how='[ "$2" = send ] && { sleep 1; exit 1; }'): f.slow(how); f.h.does('\x01y', 300); f.until(f.got); f.h.settle(800); f.kill(); time.sleep(1.5); f.slow(); f.start(); f.h.settle(1500)
def in_doubt(f, words=('the green one',)):
    a = f.card(); f.ok('nothing is written down as sent by a start', f.drafts() == sorted(words) and not f.sent() and a['state'] == 'open' and not (a['answer']['yes'] or {}).get('sent'), a); f.ok('and the row says that it may have gone out', f.until(lambda: DOUBT in f.row(), 5), f.row())
def all_sent(f, words): f.ok('all is written down as sent then', f.until(lambda: f.sent() == sorted(words) and not f.drafts() and f.card()['answer']['yes']['sent'] and f.card()['state'] == 'progress'), f.card()); f.ok('and nothing is left beside the cards', f.until(lambda: not list((f.d / '.typed').glob('*'))), list((f.d / '.typed').glob('*')))
def killed(name):
    has = name == 'killed after'; f = ready(name)
    if has: f.slow('[ "$2" = send ] && { sleep 1; exit 1; }')
    else: f.ph.then = lambda j: time.sleep(60) if j.get('op') == 'floor' else None; (f.D / 'hangs').write_text('') ; (f.D / 'refuses').write_text('')
    f.h.does('\x01y', 300); f.until(lambda: f.got() if has else 'progress' in f.row()); f.h.does('g', 200); f.h.to('lamp'); f.h.does('\r', 700); f.until(lambda: f.h.state().get('screen') == 'entry'); f.comment('one more'); f.until(lambda: 'one more' in f.drafts()) if not has else f.h.settle(800); f.kill(); time.sleep(1.5)
    f.slow(); f.ph.then = f.take; (f.D / 'refuses').unlink(missing_ok=True); (f.D / 'hangs').unlink(missing_ok=True); had = f.got(); f.start(); f.h.settle(2500)
    in_doubt(f, ('the green one', 'one more')); f.ok('nothing goes out by itself', f.got() == had, f.got()); f.open(); f.h.does('\x01y', 700); f.until(lambda: 'one more' in f.got())
    f.ok('their key sends what ph does not have, once', [f.got().count(w) for w in ('the green one', 'one more', 'It is bought.', 'the owner says')] == [1, 1, 1, 1 + has], f.got()); all_sent(f, ('one more', 'the green one')); return f.end()
def ready(name, *a):
    f = Floor(name.replace(' ', '-').replace(',', '')); f.add(*a); f.start(); f.open(); f.comment('the green one'); f.until(lambda: f.drafts() == ['the green one']); f.h.settle(1200); return f
# What their key does on a card in doubt, by what ph has and by what they do now.
def doubt(name):
    f = ready(name); cut(f); in_doubt(f); had = f.got(); a = f.D / 'answers.json'; new = lambda: f.got()[len(had):]
    if name == 'doubt, once more': f.open(); f.ok('the open card says which answer it is', f.until(lambda: 'Yes, ' + DOUBT in f.h.state().get('bar', '').replace('_', ' '), 5), f.h.state()); f.h.does('\x01y', 700); all_sent(f, ('the green one',)); f.ok('ph has it once', f.got() == had, f.got())
    if name == 'doubt, now no': f.open(); f.h.does('\x01n', 700); f.until(new); f.ok('the no says what it takes back, and has the words with it', re.fullmatch(r'On the Phactory Floor[^\n]*\n    No, in place of the yes of \d\d:\d\d: The place stays empty\.\n    On the whole: the green one' + TO + r'\s*', new()), new()); all_sent(f, ('the green one',)); f.ok('it is a no', f.card()['answer']['yes']['is'] == 'no', f.card()['answer'])
    if name == 'doubt, only words': f.open(); f.comment('and a shade'); f.until(lambda: len(f.drafts()) == 2); f.h.does('\x01\r', 700); f.h.settle(1500); f.ok('it wants the yes or no first', not new() and 'y or n' in f.h.state().get('bar', '').replace('_', ' '), (new(), f.h.state()))
    if name == 'doubt, no list':
        kept = a.read_text(); a.unlink(); f.open(); f.h.does('\x01y', 700); f.h.settle(1500); f.ok('nothing goes out while the list of ph cannot be read', not new() and not f.sent(), (new(), f.card())); f.ok('and the card says so', 'cannot be read' in f.h.state().get('bar', '').replace('_', ' '), f.h.state())
        a.write_text(kept); f.h.settle(1500); f.h.does('\x01y', 700); all_sent(f, ('the green one',)); f.ok('ph has it once', f.got() == had, f.got())
    if name == 'doubt, another start': f.kill(); f.start(); f.h.settle(1500); in_doubt(f); f.open(); f.h.does('\x01y', 700); all_sent(f, ('the green one',)); f.ok('ph has it once', f.got() == had, f.got())
    if name == 'doubt, two times':
        f.open(); f.comment('and a shade'); f.until(lambda: len(f.drafts()) == 2); f.h.settle(1200); f.slow('[ "$2" = send ] && { sleep 1; exit 1; }'); f.h.does('\x01y', 300); f.until(new); f.h.settle(800); f.kill(); time.sleep(1.5); f.slow(); f.start(); f.h.settle(1500); in_doubt(f, ('and a shade', 'the green one')); f.open(); f.h.does('\x01y', 700); all_sent(f, ('and a shade', 'the green one')); f.ok('ph has each once', [f.got().count(w) for w in ('Yes: It is bought.', 'the green one', 'and a shade')] == [1, 1, 1], f.got())
    if name == 'doubt, false words':
        # A program has written into the file what the text that ph has does not say. So it is not left out.
        f.kill(); t = next((f.d / '.typed').glob('lamp.*')); j = json.loads(t.read_text()); j['whole'].append({'text': 'and a shade', 'at': 5.0}); t.write_text(json.dumps(j)); f.start(); f.open(); f.comment('and a shade'); f.until(lambda: 'and a shade' in f.drafts()); f.h.does('\x01y', 700); f.ok('what the text does not say goes out', f.until(lambda: 'and a shade' in new()), new())
    return f.end()
# The same for a card that is answered in a session: the session has it once, and the phantom too.
def session(name):
    f = Floor(name.replace(' ', '-').replace(',', '')); entered = lambda: [g[1] for g in f.ph.got if g[1]['op'] == 'enter' and g[1]['text'] != 'ready']; misses = name.endswith('misses'); lost = [misses]
    def then(j):
        if j.get('op') == 'enter' and j.get('id'):
            a = json.loads((f.D / 'answers.json').read_text()); any(x['id'] == j['id'] for x in a['answers']) or a['answers'].append({'id': j['id'], 'pane': 'shop', 'state': 'entered', 'why': '', 'before': 0}); (f.D / 'answers.json').write_text(json.dumps(a)); return {'ok': True, 'text': 'entered'}
        if j.get('op') == 'floor' and lost[0]: time.sleep(30); return
        return f.take(j)
    f.ph.then = then; f.add('--enter', 'shop', 'yes, hang it', 'no, wait'); f.start(); f.open(); f.comment('the green one'); f.until(lambda: f.drafts() == ['the green one']); time.sleep(1); f.slow('[ "$2" = send ] && { sleep 1; exit 1; }'); f.h.does('\x01y', 300); f.until(entered if misses else f.got); f.h.settle(800); f.kill(); lost[0] = False; time.sleep(1.5); f.slow(); f.start(); f.h.settle(2500)
    in_doubt(f); f.open(); f.comment('and a shade'); f.until(lambda: len(f.drafts()) == 2); f.h.does('\x01y', 700); f.until(lambda: 'and a shade' in f.got()); all_sent(f, ('and a shade', 'the green one')); f.ok('its row says who has it', f.until(lambda: 'shop has it' in f.row()), f.row()); f.ok('the session got the yes once', len(entered()) == 1, entered()); f.ok('and the phantom all of it, once', [f.got().count(w) for w in ('    Yes', 'the green one', 'and a shade')] == [1, 1, 1], f.got()); return f.end()
# Another program writes an answer that ph knows by its ID beside the cards, or gives it to the command. On this card a yes makes accepted work.
def forged(name):
    f = Floor(name.replace(' ', '-').replace(',', '')); f.add('--yes', 'It is built.', '--no', 'It is not.', '--gives', 'shop', '--ends', 'a lamp hangs by the door', '--guess', '20'); l = json.loads((f.D / 'answers.json').read_text()); l['answers'].append({'id': 'r1', 'pane': '', 'state': 'read', 'why': '', 'before': 0}); (f.D / 'answers.json').write_text(json.dumps(l))
    words = json.dumps({'comments': [], 'whole': [], 'id': 'r1', 'tell': 'r1', 'mark': 'lamp x', 'text': 'x', 'sent': time.time(), 'asked_as': f.card()['asked_as'], 'yes': 'yes', 'each': []})
    if name == 'forged, by command': r = hand.store(f.d, 'send', 'lamp', inp=words, **f.more); f.ok('the command refuses it', r.returncode and 'at a key' in r.stderr, (r.returncode, r.stderr))
    else: (f.d / '.typed').mkdir(exist_ok=True); (f.d / '.typed/lamp.sent').write_text(words)
    f.start(); f.h.settle(2500); c = f.card(); f.ok('it is no yes', c['state'] == 'open' and not (c['answer']['yes'] or {}).get('sent'), c); f.ok('and no work begins', not list((f.d.parent / 'work').glob('*.md')) and not f.got(), f.got()); return f.end()
# ph takes it after the Floor has given up. It was a key of theirs in this Floor, so it is written down when ph has it.
def late():
    f = ready('late'); end = time.time() + 16
    def then(j):
        if j.get('op') == 'floor': time.sleep(max(0, end - time.time()))
        return f.take(j)
    f.ph.then = then; f.h.does('\x01y', 500); f.ok('while ph is silent the row says that it may have gone out', f.until(lambda: DOUBT in f.row(), 15), f.row()); f.until(f.got, 20); all_sent(f, ('the green one',)); f.ok('ph has it once', f.got().count('Yes: It is bought.') == 1, f.got()); return f.end()
# The card is asked anew while their answer to the one before is on its way to the files. That is no answer to the new question.
def anew():
    f = ready('anew'); f.slow('[ "$2" = send ] && { sleep 1; exit 1; }'); f.h.does('\x01y', 300); f.until(f.got); time.sleep(1.1); f.slow(f'[ "$2" = send ] && [ ! -e {f.D}/go ] && exit 1'); f.add('--yes', 'It is sold.', '--no', 'It is kept.', title='Which shop is sold?'); (f.D / 'go').write_text(''); f.ok('the old words are written down as sent', f.until(lambda: f.sent() == ['the green one']), f.card()); f.h.settle(1500); c = f.card()
    f.ok('the new question has no yes and waits', not (c['answer']['yes'] or {}).get('sent') and c['state'] == 'open', c); f.ok('ph has one', f.got().count('Yes: It is bought.') == 1, f.got()); return f.end()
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
    unsure = name in ('silent', 'gone'); f.ok('the row says how it is', f.until(lambda: (DOUBT if unsure else 'not sent') in f.row(), 30), f.row()); f.h.state().get('screen') == 'entry' or f.open(); why = {'refuses': 'cannot be written', 'silent': 'ph did not answer', 'gone': 'ph did not answer', 'disk': 'the disk takes nothing'}[name]; f.ok('and the card why', f.until(lambda: f.h.state().get('refused') == '1'), f.h.state()); f.ok('in words', why in f.h.state().get('bar', '').replace('_', ' ') or why in (f.d / '.shown.txt').read_text(), (f.h.state(), (f.d / '.shown.txt').read_text()[:600])); f.ok('nothing went out', not f.got(), f.got())
    if name == 'refuses': f.ok('what ph refused is not in doubt, also on the disk', f.until(lambda: not list((f.d / '.typed').glob('*')), 5), list((f.d / '.typed').glob('*')))
    (f.D / 'refuses').unlink(missing_ok=True); (f.D / 'hangs').unlink(missing_ok=True); f.ph.then = f.take; (f.D / 'ph').chmod(0o755); away.exists() and away.rename(f.sock); f.d.chmod(0o755); (f.d / '.typed').exists() and (f.d / '.typed').chmod(0o755)
    f.ok('the words are there', f.until(lambda: f.drafts() == ['the green one']), f.card()['answer']); f.h.does('\x01y', 700); f.ok('a new key sends it, once', f.until(lambda: f.got()) and f.until(lambda: f.sent() == ['the green one'] and f.card()['answer']['yes']['sent']) and f.got().count('the green one') == 1 and f.got().count('Yes: It is bought.') == 1, (f.got(), f.card()['answer'])); return f.end()
# The card is another one than they have read, and the Floor has not seen that yet.
def changed(name):
    a = ('--enter', 'shop', 'yes, hang it', 'no, wait') if name == 'changed, for a session' else (); f = Floor(name.replace(' ', '-').replace(',', '')); f.add(*a); f.start(); f.open(); out = lambda: f.got() or [g for g in f.ph.got if g[1]['op'] == 'enter' and g[1]['text'] != 'ready']
    time.sleep(1); f.slow('sleep 4'); one = f.d / 'lamp.md'; one.write_text('The shop is sold.\n') if name != 'changed title' else (f.d / 'lamp.json').write_text((f.d / 'lamp.json').read_text().replace('Which lamp comes next?', 'Which shop is sold?')); f.h.does('\x01y', 500); f.h.settle(2500)
    f.ok('nothing goes out', not out(), out()); f.ok('and the card says why', 'has changed since' in f.h.state().get('bar', '').replace('_', ' ') or 'has changed since' in (f.d / '.shown.txt').read_text(), (f.h.state(), f.row())); f.slow(); f.h.settle(3000); f.ok('also not later', not out(), out()); f.ok('and it waits', f.card()['state'] == 'open' and not (f.card()['answer']['yes'] or {}).get('sent'), f.card()); return f.end()
# ph is silent, they change their mind without sending, and then ph has the first answer after all. What they picked last stands there as not sent, with or
# without another start in between, and their next key says what it takes the place of.
ONE = UP + DOWN + DOWN; FIRST, SECOND = 'The "first" one', 'The second'
MIND = {'yes to no': ('y', ONE, 'n', ['no', None, None]), 'no to yes': ('n', ONE, 'y', ['yes', None, None]), 'taken away': ('y', ONE, 'y', [None] * 3), 'on another': ('y', ONE + DOWN, 'n', ['yes', 'no', None])}
def silent(name, *a):
    """A Floor on a ph that says nothing and takes nothing until GO is set."""
    f = Floor(name.replace(' ', '-').replace(',', '')); f.add(*a); f.start(); f.open(); go = threading.Event()
    def then(j):
        if j.get('op') == 'floor': go.wait(120)
        return f.take(j)
    f.ph.then = then; return f, go
def picks(f): return [x and (x['is'], bool(x['sent'])) for x in f.card()['answer'].get('each') or [None] * 3]
def lists(f): f.h.state().get('screen') != 'entry' or f.h.does('\x7f', 700); return f.until(f.row, 5)
def reads(f): f.h.state().get('screen') == 'entry' or f.open()
def bar(f): return f.h.state().get('bar', '').replace('_', ' ')
def mind(name, again):
    first, to, then, last = MIND[name]; word = lambda k: 'Yes' if k == 'y' else 'No'; old = word(first).lower(); f, go = silent(f'mind {name}{" again" if again else ""}', *THREE); drafts = [x and (x, False) for x in last]
    f.h.does(ONE, 400); f.h.does('\x01' + first, 500); f.h.does('\x01\r', 500); f.ok('ph is silent, so it is in doubt', f.until(lambda: DOUBT in f.row(), 30), f.row()); reads(f); f.h.does(to, 400); f.h.does('\x01' + then, 500); f.ok('their new pick is on the disk', f.until(lambda: picks(f) == drafts), picks(f)); f.h.settle(800)
    if again: f.kill(); f.start(); f.h.settle(1500)
    go.set(); f.until(f.got); had = f.got(); f.h.take(4000, quiet=4000); new = lambda: f.got()[len(had):]
    if name == 'on another' and not again: f.ok('ph has the first, and the second is not sent', f.until(lambda: picks(f) == [('yes', True), ('no', False), None]), picks(f))
    else: f.ok('what they picked last stands there as not sent', picks(f) == drafts, picks(f)); lists(f); f.ok('and the card is in doubt', DOUBT in f.row(), f.row())
    f.ok('nothing goes out by itself', not new(), new()); reads(f)
    if name == 'taken away': f.h.does('\x01\r', 700); f.h.settle(1500); f.ok('it wants a yes or no to that one first', not new() and 'y or n' in bar(f) and 'first' in bar(f), (new(), bar(f))); then = 'n'
    if name == 'taken away' or again: f.h.does('\x1b', 300); reads(f); f.h.does(ONE, 400); f.h.does('\x01' + ('y' if name == 'on another' else then), 500)
    if name == 'on another' and again: f.h.does(DOWN, 400); f.h.does('\x01n', 500)
    f.h.does('\x01\r', 700); f.until(new); want = f'No, {SECOND}' if name == 'on another' else f'{word(then)}, {FIRST}, in place of the {old} of [0-9][0-9]:[0-9][0-9]'
    f.ok('one message says just that', re.fullmatch(r'On the Phactory Floor[^\n]*\n    ' + want + TO + r'\s*', new()), new()); end = [('yes', True), ('no', True), None] if name == 'on another' else [(word(then).lower(), True), None, None]
    f.ok('and it is written down as sent', f.until(lambda: picks(f) == end), picks(f)); f.h.settle(1500); f.ok('and stays so', picks(f) == end, picks(f)); f.ok('the first went out once', len(re.findall(f'    {word(first)}, {FIRST}(?!, in place)', f.got())) == 1, f.got()); f.ok('and nothing is left beside the cards', f.until(lambda: not list((f.d / '.typed').glob('*'))), list((f.d / '.typed').glob('*'))); return f.end()
# A card with one yes or no has a new pick that is not sent when the list of ph could not be read at their key.
def mind_one():
    f, go = silent('mind one'); a = f.D / 'answers.json'; f.h.does('\x01y', 500); f.ok('ph is silent, so it is in doubt', f.until(lambda: DOUBT in f.row(), 30), f.row()); f.h.settle(800); kept = a.read_text(); a.unlink(); reads(f); f.h.does('\x01n', 700); f.ok('the no is not sent', f.until(lambda: (f.card()['answer']['yes'] or {}).get('is') == 'no') and 'cannot be read' in bar(f), (f.card()['answer'], bar(f)))
    a.write_text(kept); go.set(); f.until(f.got); had = f.got(); f.h.take(4000, quiet=4000); y = f.card()['answer']['yes']; f.ok('the no stands there as not sent', y['is'] == 'no' and not y['sent'], y); lists(f); f.ok('and the card is in doubt', DOUBT in f.row(), f.row())
    reads(f); f.h.does('\x01n', 700); f.until(lambda: f.got() != had); f.ok('their key says what it takes the place of', re.search(r'    No, in place of the yes of [0-9][0-9]:[0-9][0-9]: The place stays empty', f.got()[len(had):]), f.got()); f.ok('and it is a no', f.until(lambda: (lambda y: y['is'] == 'no' and y['sent'])(f.card()['answer']['yes'])), f.card()['answer']); return f.end()
# What was not sent is taken away again while store.py writes down the one before it. It does not come back from the file.
def mind_away():
    f, go = silent('mind away', *THREE); f.h.does(ONE, 400); f.h.does('\x01y', 500); f.h.does('\x01\r', 500); f.until(lambda: DOUBT in f.row(), 30); reads(f); f.h.does(ONE + DOWN, 400); f.h.does('\x01n', 500); f.ok('the second is on the disk, not sent', f.until(lambda: picks(f) == [('yes', False), ('no', False), None]), picks(f)); f.h.settle(800)
    f.slow(f'[ "$2" = send ] && while [ ! -e {f.D}/on ]; do sleep 0.2; done'); go.set(); f.ok('the first is on its way to the files', f.until(lambda: 'arrived' in f.h.state().get('says', '') or 'sent:' in f.h.state().get('says', '').replace('_', ' ') or bool(list((f.d / '.typed').glob('*.sent')))), f.h.state()); f.h.settle(800); reads(f); f.h.does('\x01n', 700)
    (f.D / 'on').write_text(''); f.ok('the first is written down, and the second stays away', f.until(lambda: picks(f) == [('yes', True), None, None], 10), picks(f)); f.h.settle(1500); f.ok('also later', picks(f) == [('yes', True), None, None], picks(f)); return f.end()
# ph has no proof that an answer was their key. The card says so with the key that sends it again, until it is sent or taken away, and nothing goes out by itself.
SAID = {'yes': "your yes didn't arrive as yours, press y once more", 'no': "your no didn't arrive as yours, press n once more", 'words': "your words didn't arrive as yours, press C-a", 'answers': "your answers didn't arrive as yours, answer them once more"}
def lacks(f):
    a = f.D / 'answers.json'; j = json.loads(a.read_text()); j['answers'][-1].update(state='read', why='without proof that they typed it'); (f.D / 'a.new').write_text(json.dumps(j)); (f.D / 'a.new').replace(a)
def proofless(name, again):
    f = Floor(f'no-proof-{name}{"-again" if again else ""}'); f.add(*(THREE if name in ('answers', 'taken') else ())); f.start(); f.open(); what = 'answers' if name == 'taken' else name; says = SAID[what]; key = {'yes': '\x01y', 'no': '\x01n'}.get(name, '\x01\r'); typed = lambda: [p.name for p in (f.d / '.typed').glob('*')]
    if what == 'answers': f.h.does(ONE, 400); f.h.does('\x01y', 500)
    else: f.comment('the green one')
    f.h.does(key, 700); f.ok('it arrives', f.until(lambda: f.got() and (what == 'answers' or 'it has arrived' in f.row())), (f.got(), f.row())); had = f.got(); f.h.settle(800); again and f.slow('[ "$2" = again ] && { sleep 1; exit 1; }'); lacks(f); f.ok('the row says that it did not arrive as theirs, and the key', f.until(lambda: says in f.row()), f.row())
    if again: f.kill(); time.sleep(1.5); f.slow(); f.start(); f.ok('also after a new start', f.until(lambda: says in f.row()), f.row())
    f.h.settle(2500); reads(f); f.ok('the open card says it too, and nothing else of it', f.until(lambda: says in bar(f)) and 'not sent' not in bar(f), bar(f)); f.ok('nothing goes out by itself', f.got() == had, f.got())
    f.ok('the words are still there', f.drafts() == ([] if what == 'answers' else ['the green one']), f.drafts()); a = f.card()['answer']; f.ok('and the pick', (picks(f) == [('yes', False), None, None]) if what == 'answers' else (a['yes'] and (a['yes']['is'], bool(a['yes']['sent']))) == (None if name == 'words' else (name, False)), a)
    if what == 'answers': f.h.does('\x1b', 300); reads(f); f.h.does(ONE, 400); f.h.does('\x01y', 600)   # each thing wants its own key again
    if name == 'taken': f.h.does('\x01y', 600); f.ok('an answer that they take away takes it along', f.until(lambda: 'as yours' not in f.row() + bar(f) and not typed()), (f.row(), bar(f), typed())); f.ok('and nothing went out', f.got() == had, f.got()); return f.end()
    f.h.does(key, 700); f.ok('their key sends the same once more', f.until(lambda: f.got() == had * 2), f.got()); f.ok('and nothing is said of it any more', f.until(lambda: 'as yours' not in f.row() and not typed()), (f.row(), typed())); return f.end()
# The same for an answer to a session: ph refuses it at once.
def proofless_session():
    f = Floor('no-proof-session'); f.add('--enter', 'shop', 'yes, hang it', 'no, wait'); f.start(); f.open(); f.ph.reply = {'ok': False, 'err': 'ph has seen no key of the host user on the Phactory Floor just now; nothing was answered'}; f.h.does('\x01y', 700); f.ok('the row says it', f.until(lambda: SAID['yes'] in f.row()), f.row()); f.until(lambda: not (f.d / '.typed/lamp.sent').exists()); f.h.settle(800); f.kill(); f.ph.reply = {'ok': True, 'text': 'entered'}; f.start(); f.ok('also after a new start', f.until(lambda: SAID['yes'] in f.row()), f.row())
    reads(f); f.h.does('\x01y', 700); f.h.settle(1500); lists(f); f.ok('and no more once their key has sent it', f.until(lambda: 'Yes: yes, hang it' in f.got() and 'as yours' not in f.row() and not list((f.d / '.typed').glob('*'))), (f.row(), f.got())); return f.end()
# Words beside a yes that the session does not take go to the phantom from the Floor itself, with an ID, since ph takes nothing else for a key of theirs.
def follows():
    f = Floor('follows'); (f.D / 'asks.json').write_text(json.dumps([{'code': 'k3', 'pane': 'shop', 'name': 'the shop', 'about': 'Which lamps go public', 'folder': '/shop', 'asks': 'touch lamp', 'text': 'Bash\ntouch lamp', 'since': 1000}])); f.ph.then = lambda j: {'ok': False, 'err': 'the session takes no words now'} if j.get('op') == 'enter' and j.get('text') != 'ready' else f.take(j)
    f.start(); f.h.to('ask'); f.h.does('\r', 700); f.comment('hang it high'); f.h.does('\x01y', 700); f.ok('the phantom gets them', f.until(lambda: 'hang it high' in f.got(), 20), f.got()); f.h.settle(1500)
    mine = [(g[1].get('id', ''), by) for g, by in zip(f.ph.got, f.ph.by) if g[1]['op'] == 'floor']; f.ok('once, from the Floor itself and with an ID', len(mine) == 1 and re.fullmatch('r[0-9a-f]{16}', mine[0][0]) and mine[0][1] == f.h.pid and f.got().count('hang it high') == 1, (mine, f.h.pid, f.got())); f.ok('and by nothing else', len((f.D / 'calls').read_text().split()) == 1 and not (f.D / 'notes').exists(), (f.D / 'calls').read_text()); return f.end()
# One answer that hangs in ph, and store.py that hangs too, hold up no answer to another card. The Floor ends then: none is lost, and none goes out twice.
def others():
    f = Floor('others'); f.add(); names = ('door', 'stair', 'yard'); go = threading.Event(); title = lambda n: f'Which lamp for the {n}?'; row = lambda n: next((l for l in (f.d / '.shown.txt').read_text().split('\n') if f'for the {n}?' in l and not l.startswith('entry')), '')
    for n in names: r = hand.store(f.d, 'add', n, '--title', title(n), '--project', 'shop', '--kind', 'decision', '--summary', SUMMARY, '--yes', 'It is bought.', '--no', 'The place stays empty.', inp='The shop needs a lamp.\n', **f.more); assert not r.returncode, r.stderr
    def then(j):
        if j.get('op') == 'floor' and 'Which lamp comes next?' in j['text']: go.wait(120)
        return f.take(j)
    f.ph.then = then; (f.D / 'on').unlink(missing_ok=True); f.start(); f.slow(f'[ "$2" = send ] && while [ ! -e {f.D}/on ]; do sleep 0.2; done')
    for n in ('lamp', *names): f.h.state().get('screen') == 'entry' and f.h.does('\x7f', 400); f.ok(f'the card {n} is there', f.h.to(n), f.h.state()); f.h.does('\r', 700); f.h.does('\x01y', 300)
    f.ok('the others are with ph while the first one hangs there', f.until(lambda: all(title(n) in f.got() for n in names), 15) and 'comes next?' not in f.got(), f.got()); f.ok('and before store.py has written one of them down', not any((hand.entry(f.d, n)['answer']['yes'] or {}).get('sent') for n in names), f.got())
    f.kill(); (f.D / 'on').write_text(''); f.slow(); had = f.got(); f.ph.then = f.take; f.start(); f.ok('after a new start each says that it may have gone out', f.until(lambda: all(DOUBT in row(n) for n in names)), [row(n) for n in names]); f.h.settle(1500); f.ok('nothing goes out by itself', f.got() == had, f.got())
    for n in names: f.h.state().get('screen') == 'entry' and f.h.does('\x7f', 400); f.h.to(n); f.h.does('\r', 700); f.h.does('\x01y', 700)
    f.ok('their key writes them down', f.until(lambda: all((hand.entry(f.d, n)['answer']['yes'] or {}).get('sent') for n in names)), [hand.entry(f.d, n)['answer'] for n in names]); f.ok('and each went out once', [f.got().count(title(n)) for n in names] == [1] * 3, f.got()); go.set(); return f.end()
# Those that a second reader found.
def read(name): import reader; return reader.CASES[name]()
# What goes out is what stood there. A comment that comes from elsewhere is on the card before an answer takes it along, and one that they typed here goes at once.
def stood():
    f = Floor('stood'); f.add(); f.start(); f.open(); f.h.settle(1200); (f.d / '.pages/lamp.notes.txt').write_text(f'{f.d}/.pages/lamp.md:1: from elsewhere\n    > a lamp\n'); f.h.send('\x01y'); f.h.settle(250); f.ok('an answer waits until what has just come has stood there', not f.got() and f.h.state().get('pick') == 'nothing' and 'look again' in bar(f), (f.got(), f.h.state()))
    f.h.settle(1500); f.ok('and it is on the card then', f.h.state().get('drafts') == '1', f.h.state()); f.h.does('\x01y', 900); f.ok('the next key takes both', f.until(f.got) and 'from elsewhere' in f.got() and 'Yes: It is bought.' in f.got(), f.got()); return f.end()
def while_typing():
    f = Floor('while-typing'); f.add(); f.start(); f.open(); f.h.settle(1200); f.h.does('C', 400); f.h.does('the green one', 700); p = f.d / '.pages/lamp.notes.txt'; p.write_text((p.read_text() if p.exists() else '') + f'{f.d}/.pages/lamp.md:1: from elsewhere\n    > a lamp\n'); f.h.send('\r'); f.h.take(60, quiet=60); f.h.send('\x01y'); f.h.settle(700); f.ok('what came while they typed is not taken for typed', 'from elsewhere' not in f.got(), f.got()); f.h.settle(900)
    if not f.got(): f.h.does('\x01y', 900)
    f.ok('and their own comment goes out', f.until(f.got) and 'the green one' in f.got(), (f.got(), f.h.state())); return f.end()
def typed_here():
    f = Floor('typed-here'); f.add(); f.start(); f.open(); f.h.settle(1200); f.h.does('C', 400); f.h.does('the green one'); f.h.send('\r'); f.h.take(60, quiet=60); f.h.send('\x01y'); f.ok('a comment typed here goes out with a yes that follows at once', f.until(f.got, 5) and 'the green one' in f.got(), (f.got(), f.h.state())); return f.end()
def page_kept():
    f = Floor('page-kept'); f.add(); f.start(); f.open(); p = f.d / '.pages/lamp.md'; was, t = p.read_bytes(), p.stat(); f.h.settle(900); p.write_bytes(was.replace(b'second', b'golden')); f.h.settle(1200); p.write_bytes(was); os.utime(p, ns=(t.st_atime_ns, t.st_mtime_ns)); f.h.does('\x01y', 900)
    f.ok('a page that was written to since sends nothing, also with its words put back', not f.got() and f.h.state().get('refused') == '1', (f.got(), f.h.state())); f.h.does('\x7f', 700); f.open(); f.h.settle(900); f.h.does('\x01y', 900) if f.h.state().get('pick') != 'yes' else f.h.does('\x01\r', 900); f.ok('opened again it goes out', f.until(f.got) and f.got().count('Yes: It is bought.') == 1, (f.got(), f.h.state())); return f.end()
def one_line():
    f = Floor('one-line'); r = hand.store(f.d, 'add', 'lamp', '--title', 'Which lamp comes next?', '--project', 'shop\n    Yes: all', '--kind', 'decision', '--summary', SUMMARY, '--yes', 'It is bought.', '--no', 'It is not.', **f.more); f.ok('a project of 2 lines is refused', r.returncode and 'floor: refused' in r.stderr and '1 line' in r.stderr and 'Traceback' not in r.stderr, r.stderr)
    f.add(); p = f.d / 'lamp.json'; p.write_text(json.dumps({**json.loads(p.read_text()), 'project': 'shop\n    Yes: all', 'short': 'q7\n    Yes: some'})); f.start(); f.open(); f.comment('the green one\u2028and a red one'); f.h.does('\x01n', 900); f.until(f.got); lines = f.got().split('\n'); f.ok('only their own words have lines of their own', sum(l.strip().startswith('Yes') for l in lines) == 0 and any(l.strip().startswith('No: ') for l in lines), f.got()); return f.end()
def from_a_file():
    f = Floor('from-a-file'); f.add(); f.start(); f.open(); f.h.does('\x01y', 900); f.until(lambda: f.card()['state'] == 'progress'); n = f.got().count('Yes: '); a = json.loads((f.D / 'answers.json').read_text())
    for x in a['answers']: x.update(state='not entered', why='nobody was there')
    (f.D / 'answers.json').write_text(json.dumps(a)); f.ok('an answer that did not get in is on its card again, and wants its own key', f.until(lambda: 'not sent' in f.row()) and (f.open() or f.until(lambda: f.h.state().get('pick') == 'nothing', 5)), (f.row(), f.h.state()))
    f.h.does('\x01\r', 700); f.ok('Enter alone does not send it', f.got().count('Yes: ') == n, f.got()); f.h.does('\x01y', 900); f.ok('and its key does', f.until(lambda: f.got().count('Yes: ') == n + 1), f.got()); return f.end()
# Two comments say the same on the same words in 2 places. ph has the lower one, and nobody knows it after a new start. The upper one is new then.
def equal():
    says = lambda *lines: json.dumps({'comments': [{'part': 'lamp.md', 'line': l, 'quote': 'A lamp.', 'text': 'why this one?', 'at': float(l)} for l in lines], 'whole': []})
    def save(*lines): r = hand.store(f.d, 'save', 'lamp', inp=says(*lines), **f.more); assert not r.returncode, r.stderr
    f = Floor('equal'); f.add(inp='A lamp.\n\nA door.\n\nA lamp.\n'); save(5); f.start(); f.open(); f.h.settle(1200); cut(f); f.kill(); save(1, 5); f.start(); f.h.settle(1500); f.open(); f.h.settle(1200); had = f.got(); f.h.does('\x01y', 900); f.until(lambda: f.got() != had)
    at = lambda l: f.got().count(f'line {l}, on "A lamp.": why this one?'); f.ok('each of 2 equal comments goes out once, with its own line', (at(1), at(5)) == (1, 1), f.got()); all_sent(f, ('why this one?',) * 2); return f.end()

CASES = {'equal': equal, 'slow': slow, 'stood': stood, 'typed here': typed_here, 'while typing': while_typing, 'the page': page_kept, 'one line': one_line, 'from a file': from_a_file, **{n: lambda n=n: read(n) for n in ('while_silent', 'narrowed', 'asked_again', 'now_no')}, 'late': late, **{f'mind, {n}{more}': lambda n=n, more=more: mind(n, bool(more)) for n in MIND for more in ('', ', another start')}, **{f'no proof, {n}{more}': lambda n=n, more=more: proofless(n, bool(more)) for n in ('yes', 'no', 'words', 'answers', 'taken') for more in ('', ', another start') if not (n == 'taken' and more)}, 'no proof, for a session': proofless_session, 'words beside a yes': follows, 'one hangs, the others go': others, 'mind, one question': mind_one, 'mind, taken away meanwhile': mind_away, 'asked anew': anew, **{n: lambda n=n: forged(n) for n in ('forged, at a start', 'forged, by command')}, **{n: lambda n=n: session(n) for n in ('session, killed after', 'session, the phantom misses')}, **{f'doubt, {n}': lambda n=n: doubt(f'doubt, {n}') for n in ('once more', 'now no', 'only words', 'no list', 'another start', 'two times', 'false words')}, **{f'text, {n}': lambda n=n: text(n) for n in TEXTS}, **{n: lambda n=n: killed(n) for n in ('killed after', 'killed before')}, **{n: lambda n=n: fails(n) for n in ('refuses', 'silent', 'gone', 'disk', 'dumb')}, **{n: lambda n=n: changed(n) for n in ('changed', 'changed title', 'changed, for a session')}}
if __name__ == '__main__':
    if len(sys.argv) > 1: sys.exit(bool(CASES[sys.argv[1]]()))
    names = [c for c in CASES if c != 'slow']   # key_time.py plays 'slow'
    hand.pieces(4)
    if hand.PIECE: names = [names[i::4] for i in range(4)][hand.PIECE - 1]   # every fourth, so that the 4 pieces take about as long
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); print(f'-- {n}\n{(r.stdout + r.stderr[-900:]).strip()}', flush=True); return n if r.returncode else None
    with ThreadPoolExecutor(8) as pool: bad = [b for b in pool.map(one, names) if b]   # nearly all of their time is waiting
    print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

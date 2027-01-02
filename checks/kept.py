#!/usr/bin/env python3
"""No word that somebody wrote is lost, and none is said to have arrived that did not: when the disk takes nothing for a moment, when the phantom ends
the card, and when the Floor is ended in the middle. Each case has a board, a ph and a session of its own, all made up. `kept.py CASE` plays one."""
import atexit, base64, fcntl, json, os, pathlib, shutil, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import hand
TEXT = 'hang it high'
class Play:
    def __init__(self, name, floor='echo typed', rows=(), **more):
        self.d = d = hand.TMP / name / 'board'; d.exists() and d.chmod(0o755); shutil.rmtree(d.parent, ignore_errors=True); subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True)
        base = d.parent; self.got = base / 'got'; self.got.write_text(''); self.rows = base / 'rows.json'; self.ls = base / 'ls.json'; self.waits(*rows)
        cli = base / 'ph'; cli.write_text(f'#!/bin/sh\ncase "$1" in floor) {floor.replace("GOT", str(self.got))};; waiting) cat {self.rows};; ls) cat {self.ls};; esac\nexit 0\n'); cli.chmod(0o755)
        self.more = {'PH_BIN': str(cli), 'PH_NOTES': str(base / 'notes'), 'PH_DIR': str(base), **more}; self.bad = []
        if 'PH_ANSWERS' in more and 'PH_SOCK' not in more: s = pathlib.Path(f'/tmp/floor-kept-{os.getpid()}.s'); hand.Ph(s).then = hand.floor(base); self.more['PH_SOCK'] = str(s); atexit.register(s.unlink, missing_ok=True)
        self.start()
    def waits(self, *q, since=100.0): self.rows.write_text(json.dumps([{'n': 1, 'pane': 'docs', 'who': 'docs', 'state': 'blocked', 'message': m, 'kind': 'needs', 'group': 'holds', 'waiting_since': since, 'about': 'the sign'} for m in q])); self.ls.write_text(json.dumps([{'pane': 'docs', 'state': 'blocked', 'needs': m, 'message': m} for m in q]))
    def start(self): self.h = hand.Hand(self.d, 100, 40, pictures=False, **self.more)
    def again(self): self.h.kill(); self.start()
    def row(self, title): return next((l for l in (self.d / '.shown.txt').read_text().split('\n') if title in l and not l.startswith('entry')), '') if (self.d / '.shown.txt').exists() else ''
    def until(self, f, secs=12): return hand.until(self.h, f, secs)
    def on(self, id): self.h.to(id); self.h.does('\r', 700); assert self.until(lambda: self.h.state().get('screen') == 'entry'), self.h.state()
    def write(self, text=TEXT): self.h.does('C', 400); self.h.does(text, 200); self.h.does('\r', 600)
    def card(self, id, title): new = self.d / f'{id}.new'; new.write_text(json.dumps({**json.loads((self.d / 'logo.json').read_text()), 'id': id, 'title': title, 'state': 'open', 'asked': time.time()})); new.rename(self.d / f'{id}.json')
    def ok(self, what, good, more=''): print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True); self.bad += [] if good else [what]
    def state(self, id): return json.loads((self.d / f'{id}.json').read_text())['state']
    def words(self, id): f = self.d / f'{id}.answer.json'; a = json.loads(f.read_text()) if f.exists() else {}; return [(c['text'], bool(c['sent'])) for k in ('comments', 'whole') for c in a.get(k, [])]
LAMP, NAIL, NEXT = 'Which lantern', 'Red or green?', 'Shall I bring the ladder?'
def full():
    p = Play('full'); p.on('logo'); p.d.chmod(0o555)
    try: p.write(); p.h.does('\x7f', 1500)
    finally: p.d.chmod(0o755)
    p.card('late', 'Who brings the ladder?'); p.until(lambda: p.row('ladder')); p.h.settle(1200)
    p.ok('words that the disk did not take are still there after the next list', '1 not sent' in p.row(LAMP), p.row(LAMP)); p.ok('and are written once the disk takes them', p.until(lambda: p.words('logo') == [(TEXT, False)]), p.words('logo')); return p
def ended():
    p = Play('ended'); p.on('logo'); p.write(); p.h.does('\x7f', 900); p.until(lambda: p.words('logo')); hand.store(p.d, 'end', 'logo', 'bought'); hand.store(p.d, 'end', 'done', 'read'); p.until(lambda: not p.row('three spikes')); p.h.settle(1200)
    p.ok('a card that is ended stays while words on it are not sent', '1 not sent' in p.row(LAMP) and 'It is settled' in p.row(LAMP), p.row(LAMP)); p.ok('and one without words goes', not p.row('three spikes')); p.again(); p.ok('it is there after a start too', p.until(lambda: '1 not sent' in p.row(LAMP)), p.row(LAMP))
    if not p.row(LAMP): return p
    p.on('logo'); p.h.does('\x01y', 700); p.ok('it takes no yes', not hand.store(p.d, 'cards').stdout.count('"is": "yes"') and p.words('logo') == [(TEXT, False)], p.words('logo')); p.h.does('\x01\r', 900); p.ok('and its words are sent', p.until(lambda: p.words('logo') == [(TEXT, True)]), p.words('logo'))
    p.ok('then it goes', p.until(lambda: not p.row(LAMP)), p.row(LAMP)); p.h.settle(1500); p.again(); p.until(lambda: p.row('How is the board')); p.ok('and stays away, as the phantom ended it', not p.row(LAMP) and p.state('logo') == 'done', (p.row(LAMP), p.state('logo'))); return p
def ended_place():
    p = Play('ended-place'); [p.card(f'c{n}', f'What becomes of box {n}?') for n in range(1, 4)]; p.until(lambda: p.row('box 3')); p.on('logo'); p.write(); p.h.does('\x7f', 900); p.until(lambda: p.words('logo')); hand.store(p.d, 'end', 'logo', 'bought'); p.until(lambda: 'It is settled' in p.row(LAMP)); p.h.settle(1200)
    def lines(): all = (p.d / '.shown.txt').read_text().split('\n'); at = lambda t: next((n for n, l in enumerate(all) if t in l), -1); return at(LAMP), [at(f'box {n}') for n in range(1, 4)]
    own, others = lines(); p.ok('a settled card is not in the Top 5', 'Top 5' not in p.row(LAMP) and 'Top 5' in p.row('box 3'), p.row(LAMP)); p.ok('and stands behind all open ones', own > max(others) and min(others) >= 0, (own, others)); p.card('c4', 'What becomes of box 4?'); p.ok('also behind one that comes later', p.until(lambda: 'Top 5' in p.row('box 4')) and 'Top 5' not in p.row(LAMP), (p.row('box 4'), p.row(LAMP))); return p
def ended_back():
    f = hand.TMP / 'ended-back' / 'answers.json'; says = lambda *a: (f.with_suffix('.new').write_text(json.dumps({'phantom': {'does': 'rest', 'since': 1}, 'answers': list(a)})), f.with_suffix('.new').rename(f))
    p = Play('ended-back', floor='cat > /dev/null; echo "$3" >> GOT; echo typed', PH_ANSWERS=str(f)); says(); p.on('logo'); p.write(); p.h.does('\x7f', 900); p.until(lambda: p.words('logo')); hand.store(p.d, 'end', 'logo', 'bought'); p.until(lambda: 'It is settled' in p.row(LAMP))
    p.on('logo'); p.h.does('\x01\r', 900); p.until(lambda: p.got.read_text().strip()); p.ok('a settled card goes with its answer', p.until(lambda: not p.row(LAMP)), p.row(LAMP)); says({'id': p.got.read_text().split()[-1], 'pane': '', 'state': 'not entered', 'why': 'the phantom was gone', 'before': 0})
    p.ok('and is back with its words when ph says later that they did not get in', p.until(lambda: 'It is settled' in p.row(LAMP) and '1 not sent' in p.row(LAMP)) and p.words('logo') == [(TEXT, False)], (p.row(LAMP), p.words('logo'))); p.ok('as settled as before', p.state('logo') == 'done', p.state('logo')); return p
def row_typed():
    p = Play('row-typed', floor='cat >> GOT; echo typed', rows=[NAIL]); p.until(lambda: p.row(NAIL)); p.on('wait-docs'); p.write(); p.again()
    p.ok('words on the question of a session are there after a start', p.until(lambda: 'Waits for you' in p.row(NAIL) and '1 not sent' in p.row(NAIL)), p.row(NAIL)); p.ok('and nothing went out', not p.got.read_text())
    p.on('wait-docs'); p.h.does('\x01\r', 900); p.ok('they are sent then', p.until(lambda: p.got.read_text().count(TEXT) == 1), p.got.read_text()); p.until(lambda: 'you answered' in p.row(NAIL)); p.again(); p.ok('and are no draft after the next start', p.until(lambda: 'you answered' in p.row(NAIL)) and '0 not sent' in p.row(NAIL), p.row(NAIL))
    p.on('wait-docs'); p.write('and red'); p.again(); p.ok('words after an answer are there too, and the answer still counts', p.until(lambda: '1 not sent' in p.row(NAIL) and 'you answered' in p.row(NAIL)), p.row(NAIL)); return p
def row_sent():
    p = Play('row-sent', floor='sleep 5; cat >> GOT; echo typed', rows=[NAIL]); p.until(lambda: p.row(NAIL)); p.on('wait-docs'); p.write(); p.h.does('\x01\r', 400); p.h.kill(); p.start(); p.until(lambda: p.row(NAIL)); p.h.settle(1500)
    p.ok('a row does not say answered for words that ph never took', 'you answered' not in p.row(NAIL) and '1 not sent' in p.row(NAIL), p.row(NAIL)); return p
def row_full():
    p = Play('row-full', rows=[NAIL]); p.until(lambda: p.row(NAIL)); p.on('wait-docs'); p.d.chmod(0o555)
    try: p.write(); p.h.does('\x7f', 1500)
    finally: p.d.chmod(0o755)
    f = p.d / '.typed' / 'wait-docs.json'; p.ok('words on the question of a session are written too once the disk takes them', p.until(lambda: f.exists() and TEXT in f.read_text())); p.again(); p.ok('and are there after a start', p.until(lambda: '1 not sent' in p.row(NAIL)), p.row(NAIL)); return p
def refused():
    hold = hand.TMP / 'refused' / 'hold'; p = Play('refused', floor=f'sleep 1; n=0; while [ -e {hold} ] && [ $n -lt 300 ]; do sleep 0.05; n=$((n+1)); done; echo no; exit 1', PH_ANSWERS=str(hand.TMP / 'refused' / 'answers.json')); p.on('logo')   # ph says no only once `hold` is gone, so what is written meanwhile is written while the answer is on its way
    p.d.chmod(0o555)
    try: p.write(); p.until(lambda: 'not written' in p.h.state().get('bar', '').replace('_', ' '), 5); first = time.time()
    finally: p.d.chmod(0o755)
    with open(p.d / '.lock', 'w') as lock:   # the store waits here, so the words are due to be written again while the answer is on its way
        fcntl.flock(lock, fcntl.LOCK_EX); p.h.does('\x01\r', 400); p.until(lambda: time.time() - first > 7, 9); fcntl.flock(lock, fcntl.LOCK_UN)
    p.until(lambda: 'not sent, send it again' in p.row(LAMP), 25); p.h.settle(1500); p.ok('words that ph refuses are on the card again', '1 not sent' in p.row(LAMP), p.row(LAMP)); p.ok('and in its file', p.until(lambda: p.words('logo') == [(TEXT, False)]), p.words('logo'))
    p.on('logo'); hold.touch(); p.h.does('\x01\r', 100); p.until(lambda: 'sending' in p.row(LAMP), 3); p.on('logo'); p.write('and a red one'); hold.unlink(); p.h.does('\x7f', 900); both = [(TEXT, False), ('and a red one', False)]
    p.until(lambda: 'not sent, send it again' in p.row(LAMP), 25); p.h.settle(1500); p.ok('so are those that were written while it was on its way', p.until(lambda: sorted(p.words('logo')) == sorted(both)) and '2 not sent' in p.row(LAMP), (p.row(LAMP), p.words('logo'))); p.again(); p.ok('both are there after a start', p.until(lambda: '2 not sent' in p.row(LAMP)), p.row(LAMP))
    p.on('logo'); hold.touch(); p.h.does('\x01\r', 100); p.until(lambda: 'sending' in p.row(LAMP), 3); p.on('logo'); sent = p.h.state().get('drafts'); p.h.does('C', 400); p.h.does('and a blue one', 200); hold.unlink(); p.until(lambda: p.h.state().get('refused') == '1', 30); p.h.does('\r', 600); p.h.does('\x7f', 900); all = both + [('and a blue one', False)]
    p.ok('and those that ph refuses while the next are typed', sent == '0' and p.until(lambda: sorted(p.words('logo')) == sorted(all)) and '3 not sent' in p.row(LAMP), (sent, p.row(LAMP), p.words('logo'))); return p
def twice():
    bad = []
    for when in ('after', 'during'):
        p = Play(f'twice-{when}', floor='sleep 3; echo no; exit 1', PH_ANSWERS=str(hand.TMP / f'twice-{when}' / 'answers.json')); p.on('logo'); p.write(); p.h.does('\x7f', 900); p.until(lambda: p.words('logo') == [(TEXT, False)]); p.on('logo'); p.h.does('\x01\r', 100); away = p.until(lambda: 'sending' in p.row(LAMP), 10); p.on('logo'); refused = lambda: p.until(lambda: p.h.state().get('refused') == '1', 30)
        if when == 'during': p.h.does('C', 400); p.h.does(TEXT, 200); no = refused(); p.h.does('\r', 600)
        else: no = refused(); p.write()
        p.write('red'); p.write('blue'); p.h.does('\x7f', 900); all = sorted([(TEXT, False), (TEXT, False), ('red', False), ('blue', False)])
        p.ok(f'words typed again {when} a refusal are another comment, and none is doubled by the next', away and no and p.until(lambda: sorted(p.words('logo')) == all) and '4 not sent' in p.row(LAMP), (away, no, p.row(LAMP), p.words('logo'))); p.bad += bad; bad = p.bad; when == 'after' and p.h.kill()
    return p
def row_next():
    sock = pathlib.Path(f'/tmp/floor-kept-{os.getpid()}.s'); ph = hand.Ph(sock); asks = hand.TMP / 'row-next.asks.json'; hand.TMP.mkdir(parents=True, exist_ok=True); asks.write_text('[]'); p = Play('row-next', rows=[NAIL], PH_ASKS=str(asks), PH_SOCK=str(sock)); entered = lambda: [base64.b64decode(g[1]['data']).decode() for g in ph.got if g[1].get('op') == 'enter' and g[1]['text'] != 'ready']
    page = lambda: (p.d / '.pages' / 'wait-docs.notes.txt').read_text(); marked = f'On your earlier question "{NAIL}": {TEXT}'
    def opens(title): p.until(lambda: '1 not sent' in p.row(title), 20); p.h.settle(1200); p.on('wait-docs'); said = page(); p.h.does('\x7f', 900); return said
    p.until(lambda: p.row(NAIL)); p.on('wait-docs'); p.write(); p.h.does('\x7f', 900); p.waits(NEXT); p.until(lambda: p.row(NEXT)); said = opens(NEXT); p.ok('words on a question say so when its session asks the next one', marked in said, said)
    p.again(); said = opens(NEXT); p.ok('also after a start', marked in said, said); p.waits(NAIL); p.until(lambda: p.row(NAIL)); said = opens(NAIL); p.ok('and are as they were written when it asks the same again', TEXT in said and 'earlier' not in said, said); p.waits(NEXT); opens(NEXT)
    p.on('wait-docs'); p.write('mind the cat'); p.h.does('\x01y', 900); p.until(entered); p.ok('a yes to the next one goes out with them, last and with their question', len(entered()) == 1 and entered()[0].endswith(f'mind the cat; {marked}') and entered()[0].startswith('yes'), entered())
    p.until(lambda: 'you answered' in p.row(NEXT)); p.again(); p.ok('and no words are left to send after a start', p.until(lambda: 'you answered' in p.row(NEXT)) and '0 not sent' in p.row(NEXT), p.row(NEXT))
    p.waits(NAIL); p.until(lambda: 'Waits for you' in p.row(NAIL)); p.on('wait-docs'); p.write(); p.h.does('\x7f', 900); asks.write_text(json.dumps([{'code': 'k1', 'pane': 'docs', 'name': 'docs', 'about': 'the sign', 'folder': '/docs', 'asks': 'approve: ls', 'text': 'tool: Bash\nfolder: /docs\ncommand: ls', 'since': int(time.time()), 'kind': 'held', 'yes': 'x', 'no': 'd', 'says': 'Count the nails'}])); p.until(lambda: p.row('Count the nails')); p.h.settle(1500)
    p.ok('words on a question stay when its session asks something in a dialog', '1 not sent' in p.row(NAIL), p.row(NAIL)); asks.write_text('[]'); p.ok('and when that is over', p.until(lambda: not p.row('Count the nails') and 'Waits for you' in p.row(NAIL)) and '1 not sent' in p.row(NAIL), p.row(NAIL)); sock.unlink(missing_ok=True); return p
def row_late():
    sock = pathlib.Path(f'/tmp/floor-kept-{os.getpid()}.s'); ph = hand.Ph(sock); asks = hand.TMP / 'row-late.asks.json'; hand.TMP.mkdir(parents=True, exist_ok=True); asks.write_text('[]'); p = Play('row-late', rows=[NAIL], PH_ASKS=str(asks), PH_SOCK=str(sock)); bar = lambda: p.h.state().get('bar', '').replace('_', ' ')
    p.until(lambda: p.row(NAIL)); p.on('wait-docs'); there = threading.Event(); ph.then = lambda j: j.get('op') == 'enter' and j.get('text') != 'ready' and there.wait(8); p.h.does('\x01y', 300); p.waits(NEXT);   # the reply waits for the list, which is slow on a busy Mac
    p.ok('the next question is there before ph has said that the yes arrived', p.until(lambda: p.row(NEXT), 7) and 'has it' not in bar(), (p.row(NEXT), bar())); there.set(); p.until(lambda: 'has it' in bar()); ph.then = None; p.h.settle(2500)
    p.ok('it waits, and does not say that it was answered', p.until(lambda: 'Waits for you' in p.row(NEXT)) and 'you answered' not in p.row(NEXT), p.row(NEXT)); p.waits(NAIL); p.ok('the one that was answered says so', p.until(lambda: 'you answered' in p.row(NAIL)), p.row(NAIL)); sock.unlink(missing_ok=True); return p
def row_yes():
    sock = pathlib.Path(f'/tmp/floor-kept-{os.getpid()}.s'); ph = hand.Ph(sock); asks = hand.TMP / 'row-yes.asks.json'; hand.TMP.mkdir(parents=True, exist_ok=True); asks.write_text('[]'); says = hand.TMP / 'row-yes.answers.json'; says.write_text(json.dumps({'phantom': {'does': 'rest', 'since': 1}, 'answers': []})); ph.then = hand.floor(hand.TMP / 'row-yes'); p = Play('row-yes', floor='cat >> GOT; echo typed', rows=[NAIL], PH_ASKS=str(asks), PH_SOCK=str(sock), PH_ANSWERS=str(says)); entered = lambda: list({g[1]['id']: base64.b64decode(g[1]['data']).decode() for g in ph.got if g[1].get('op') == 'enter' and g[1]['text'] != 'ready'}.values())   # ph takes each ID only once
    foot = lambda: (p.h.state().get('bar', '').replace('_', ' '), p.h.state().get('drafts')); p.until(lambda: p.row(NAIL)); p.on('wait-docs')
    with open(p.d / '.lock', 'w') as lock: fcntl.flock(lock, fcntl.LOCK_EX); p.h.does('\x01y', 900); p.until(entered); there = [bool(p.h.take(200) or p.row(NAIL)) for _ in range(15)]; fcntl.flock(lock, fcntl.LOCK_UN)   # no new list for a moment
    p.ok('its row is there all the time', all(there), there); p.until(lambda: 'you answered' in p.row(NAIL)); p.h.settle(1500); p.ok('a yes that is sent is not counted as not sent', '0 not sent' in p.row(NAIL) and entered() == ['yes'], (p.row(NAIL), entered()))
    p.on('wait-docs'); p.ok('its page says that it is sent, and offers nothing to send', foot()[0].startswith('Yes, sent') and foot()[1] == '0', foot()); p.write('mind the cat'); p.ok('a comment after it is what is to be sent', foot() == ('1 not sent yet', '1'), foot()); p.h.does('\x01\r', 900)
    p.ok('the comment goes out', p.until(lambda: p.got.read_text().count('mind the cat') == 1) and 'answered with yes' in p.got.read_text(), p.got.read_text()); p.until(lambda: '0 not sent' in p.row(NAIL)); p.h.settle(1500); p.ok('and the yes not a second time', entered() == ['yes'] and '0 not sent' in p.row(NAIL), (entered(), p.row(NAIL)))
    p.waits(NAIL, since=200.0); p.until(lambda: 'Waits for you' in p.row(NAIL)); p.on('wait-docs'); p.h.does('\x01y', 900); p.ok('the same question asked once more takes another yes', p.until(lambda: len(entered()) == 2), (entered(), p.row(NAIL)))
    def back(n, what, start): p.until(lambda: 'you answered' in p.row(NAIL)); done = hand.store(p.d, 'back', 'docs', **p.more); start and p.again(); p.until(lambda: 'Waits for you' in p.row(NAIL)); p.on('wait-docs'); p.h.does('\x01y', 900); p.ok(what, done.returncode == 0 and p.until(lambda: len(entered()) == n), (done.stderr, entered(), p.row(NAIL)))
    back(3, 'and so does one that the phantom brings back', False); back(4, 'also after a new start', True); p.until(lambda: 'you answered' in p.row(NAIL)); hand.store(p.d, 'back', 'docs', **p.more); p.ok('what waits already is not brought back', hand.store(p.d, 'back', 'docs', **p.more).returncode != 0); sock.unlink(missing_ok=True); return p
CASES = {'full': full, 'ended': ended, 'ended-back': ended_back, 'ended-place': ended_place, 'refused': refused, 'twice': twice, 'row-typed': row_typed, 'row-sent': row_sent, 'row-full': row_full, 'row-next': row_next, 'row-late': row_late, 'row-yes': row_yes}
if __name__ == '__main__':
    if len(sys.argv) > 1: p = CASES[sys.argv[1]](); p.h.kill(); sys.exit(bool(p.bad))
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); print(f'-- {n}\n{(r.stdout + r.stderr[-700:]).strip()}', flush=True); return n if r.returncode else None
    with ThreadPoolExecutor(4) as pool: bad = [b for b in pool.map(one, CASES) if b]
    print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

#!/usr/bin/env python3
"""What the host user wrote and did not send is never lost: with a second floor, when its card is settled, after a new start, and while nothing can be written."""
import json, os, pathlib, shutil, sys, time
import hand
bad = []; S = 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.'
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
def floor(name, *ids):
    d = hand.TMP / name / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True)
    for id in ids: r = hand.store(d, 'add', id, '--project', 'shop', '--title', f'What becomes of the {id}?', '--kind', 'decision', '--summary', S, '--yes', 'It is bought.', '--no', 'It stays.'); assert not r.returncode, r.stderr
    return d
def words(d, id):
    try: return [c['text'] for k in ('comments', 'whole') for c in json.loads((d / f'{id}.answer.json').read_text())[k] if not c['sent']]
    except (OSError, ValueError): return []
def write(h, text): h.does('C', 300); h.does(text); h.does('\r', 300)
def to(h, id):
    h.does('g', 300)
    for _ in range(9):
        if h.state().get('id') == id: return
        h.does('j', 200)

# The second has other cards ready before the comment, and gets this one ready after it, when its cursor comes back.
d = floor('two', 'lamp', 'bell', 'door', 'step'); one, two = hand.Hand(d, 100, 40, pictures=False), hand.Hand(d, 100, 40, pictures=False); two.settle(1200); [two.does('j', 300) for _ in range(3)]
one.does('\r', 900); write(one, 'a green one'); hand.until(one, lambda: words(d, 'lamp') == ['a green one']); two.settle(2500); [two.does('k', 300) for _ in range(3)]; two.does('\r', 700); one.does('j', 500); one.settle(1000)
ok('a comment in one floor stays when another comes to the same card', words(d, 'lamp') == ['a green one'], words(d, 'lamp')); write(two, 'and a small one'); hand.until(two, lambda: 'and a small one' in words(d, 'lamp')); one.settle(1000)
ok('and when it gets one there too', sorted(words(d, 'lamp')) == ['a green one', 'and a small one'], words(d, 'lamp')); one.kill(); two.kill()

d = floor('settled', 'lamp', 'bell'); h = hand.Hand(d, 100, 40, pictures=False); h.does('\r', 900); write(h, 'only a brass one'); hand.until(h, lambda: words(d, 'lamp')); h.does('\x7f', 900); h.does('j', 300); hand.store(d, 'end', 'lamp', 'bought')
row = lambda: next((l for l in (d / '.shown.txt').read_text().split('\n') if 'the lamp?' in l), ''); h.settle(3000)
ok('a card that is settled in the list stays for the words on it that are not sent', 'not sent' in row(), (d / '.shown.txt').read_text()); hand.until(h, lambda: False, 2); ok('and does so for longer than a moment', 'not sent' in row(), row()); h.kill()

d = floor('full', 'lamp', 'bell'); h = hand.Hand(d, 100, 40, pictures=False); h.does('\r', 900); d.chmod(0o555)
try: write(h, 'one of glass'); h.does('\x7f', 900); os.utime(d / 'bell.json'); h.settle(3000); there = h.state().get('id'), row()
finally: d.chmod(0o755); free = time.time()
ok('while the floor cannot write, it goes on showing the comment', '1 not sent' in there[1], there); ok('and the card says that it is only in memory', 'only in memory' in there[1], there)
ok('and writes it down once it can', hand.until(h, lambda: words(d, 'lamp') == ['one of glass']), words(d, 'lamp')); took = time.time() - free; ok('within 3 seconds, so that an end of the floor soon after loses nothing', took < 3, took)
ok('then the card no longer says so', hand.until(h, lambda: '1 not sent' in row() and 'only in memory' not in row()), row()); h.kill()

# The answer of a card cannot be read, somebody writes on that card, and the floor ends before the file is put right. The next floor hands over what was typed.
d = floor('unread', 'lamp', 'bell'); f = d / 'lamp.answer.json'; notes = d.parent / 'notes.txt'; notes.write_text(''); old = {'comments': [], 'whole': [{'text': 'the old one of tin', 'at': 5.5}], 'yes': False, 'each': []}; hand.store(d, 'save', 'lamp', inp=json.dumps(old)); good = f.read_bytes(); f.write_bytes(b'\xff' + good)
start = lambda: hand.Hand(d, 100, 40, pictures=len(sys.argv) > 1, PH_NOTES=str(notes)); shown = lambda: (d / '.shown.txt').read_text(); typed = d / '.typed' / 'lamp.json'
h = start(); ok('the list says that the marks on a card cannot be read', 'cannot be read' in shown() and 'the bell?' in shown(), shown()); h.to('lamp'); h.does('\r', 900); write(h, 'a new one of silk'); h.settle(2500); ok('what is typed there stays on the screen and on the disk', h.state().get('drafts') == '1' and typed.exists() and 'a new one of silk' in typed.read_text() and f.read_bytes() == b'\xff' + good, h.state()); h.kill(); (d / '.shown.txt').unlink()
f.write_bytes(good); h = start(); aside = d / 'lamp.answer.before-1'; ok('put right before a new start: the new words are on the card, and the old file is beside it whole', hand.until(h, lambda: words(d, 'lamp') == ['a new one of silk']) and aside.exists() and aside.read_bytes() == good and not typed.exists(), words(d, 'lamp'))
h.to('lamp'); h.does('\r', 900); h.does('\x01\r', 900); hand.until(h, lambda: 'send it again' in shown()); h.does('\x7f', 600) if h.state().get('screen') == 'entry' else None; h.to('lamp'); h.does('\r', 900); ok('sent, it is refused: the floor says so, and the words stay', (h.state().get('refused'), h.state().get('drafts')) == ('1', '1') and words(d, 'lamp') == ['a new one of silk'] and not notes.read_text(), (h.state(), shown(), notes.read_text())); h.shot(sys.argv[1]) if len(sys.argv) > 1 else None
aside.rename(d.parent / 'looked'); h.does('\x01\r', 900); ok('once somebody has looked and moved the old file away, it goes out', hand.until(h, lambda: 'a new one of silk' in notes.read_text()) and 'of tin' not in notes.read_text(), notes.read_text()); h.kill()
# The same with a ph that knows the answers by their IDs: there the floor hands it over itself at the key, so it has to refuse it itself.
f.write_bytes(good); typed.parent.mkdir(exist_ok=True); aside.write_bytes(good); sock = pathlib.Path(f'/tmp/floor-words-{os.getpid()}.s'); srv = hand.Ph(sock); srv.reply = {'ok': True, 'text': 'typed'}; answers = d.parent / 'answers.json'; answers.write_text('{"phantom": {"does": "rest"}, "answers": []}')
went = lambda: [g[1]['text'] for g in srv.got if g[1].get('op') == 'floor']; h = hand.Hand(d, 100, 40, pictures=False, PH_NOTES=str(notes), PH_SOCK=str(sock), PH_ANSWERS=str(answers)); h.to('lamp'); h.does('\r', 900); write(h, 'one of paper'); h.does('\x01\r', 900)
ok('with older words beside it nothing goes to ph at the key either, and the words stay', hand.until(h, lambda: h.state().get('refused') == '1') and not went() and 'one of paper' in words(d, 'lamp'), (went(), h.state())); aside.unlink()
now = f.read_bytes(); f.write_bytes(b'\xff' + now); h.does('\x01\r', 700); ok('nor while the file of its answer is broken', not went(), went()); f.write_bytes(now); hand.until(h, lambda: 'cannot be read' not in shown()); h.settle(1500); h.does('\x01\r', 900)
ok('and once they are moved away it goes out', hand.until(h, lambda: any('one of paper' in t for t in went())), went()); h.kill(); sock.unlink(missing_ok=True)

d = floor('again', 'lamp'); rows, ls, ph = d.parent / 'rows.json', d.parent / 'ls.json', d.parent / 'ph'; ls.write_text('[]'); ph.write_text(f'#!/bin/sh\n[ "$1" = waiting ] && cat {rows}; [ "$1" = ls ] && cat {ls}; exit 0\n'); ph.chmod(0o755)
ask = lambda text: rows.write_text(json.dumps([{'n': 1, 'pane': 'docs', 'who': 'docs', 'state': 'blocked', 'message': text, 'kind': 'phantom', 'group': 'holds', 'waiting_since': 1000}])); ask('Is the old sign to go?')
def begin(): h = hand.Hand(d, 100, 40, pictures=False, PH_NOTES=str(d.parent / 'notes.txt'), PH_BIN=str(ph)); hand.until(h, lambda: 'old sign' in (d / '.shown.txt').read_text() or 'new sign' in (d / '.shown.txt').read_text()); h.settle(1500); to(h, 'wait-docs'); h.does('\r', 1500); return h
h = begin(); write(h, 'not before noon'); h.settle(800); drafts = h.state().get('drafts'); h.kill(); (d / '.shown.txt').unlink(); h = begin()
ok('a comment on the question of a session is there after a new start', (drafts, h.state().get('drafts')) == ('1', '1'), h.state()); h.kill(); (d / '.shown.txt').unlink(); ask('Is the new sign to go?'); h = begin()
page = (d / '.pages' / 'wait-docs.notes.txt').read_text(); ok('and on its next question it says which one it was written on', h.state().get('id') == 'wait-docs' and 'On your earlier question "Is the old sign to go?": not before noon' in page, (h.state(), page)); h.kill()
# Each letter is a draft that is written down. A stand-in for Python notes what the floor asks of store.py.
d = floor('letters', 'lamp', 'bell'); b = d.parent / 'bin'; b.mkdir(); log = d.parent / 'asked'; log.write_text(''); (b / 'python3').write_text(f'#!/bin/sh\necho "$2" >> {log}\nexec {sys.executable} "$@"\n'); (b / 'python3').chmod(0o755)
asked = lambda what: log.read_text().split('\n').count(what)
h = hand.Hand(d, 100, 40, pictures=False, PATH=f'{b}:{hand.TMP}/bin:{os.environ["PATH"]}'); h.does('\r', 900); h.does('C', 300); h.settle(3000); lists = asked('cards')
for c in 'a lamp that is seen from across the street': h.does(c, 150)
h.settle(2500); lists, saves = asked('cards') - lists, asked('save'); print(f'     {lists} readings of the list, {saves} savings'); h.does('\r', 300); h.kill()
ok('what is typed here brings no new reading of the list', lists == 0 and saves > 2, (lists, saves))
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

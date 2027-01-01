#!/usr/bin/env python3
"""What the host user wrote and did not send is never lost: with a second floor, when its card is settled, after a new start, and while nothing can be written. FLOOR_PIECE=1 plays a piece."""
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
def two():
    d = floor('two', 'lamp', 'bell', 'door', 'step'); one, two = hand.Hand(d, 100, 40, pictures=False), hand.Hand(d, 100, 40, pictures=False); two.settle(1200); [two.does('j', 300) for _ in range(3)]
    one.does('\r', 900); write(one, 'a green one'); hand.until(one, lambda: words(d, 'lamp') == ['a green one']); two.settle(2500); [two.does('k', 300) for _ in range(3)]; two.does('\r', 700); one.does('j', 500); one.settle(1000)
    ok('a comment in one floor stays when another comes to the same card', words(d, 'lamp') == ['a green one'], words(d, 'lamp')); write(two, 'and a small one'); hand.until(two, lambda: 'and a small one' in words(d, 'lamp')); one.settle(1000)
    ok('and when it gets one there too', sorted(words(d, 'lamp')) == ['a green one', 'and a small one'], words(d, 'lamp')); one.kill(); two.kill()

def row(d): return next((l for l in (d / '.shown.txt').read_text().split('\n') if 'the lamp?' in l), '')

def settled():
    d = floor('settled', 'lamp', 'bell'); h = hand.Hand(d, 100, 40, pictures=False); h.does('\r', 900); write(h, 'only a brass one'); hand.until(h, lambda: words(d, 'lamp')); h.does('\x7f', 900); h.does('j', 300); hand.store(d, 'end', 'lamp', 'bought')
    h.settle(3000)
    ok('a card that is settled in the list stays for the words on it that are not sent', 'not sent' in row(d), (d / '.shown.txt').read_text()); hand.until(h, lambda: False, 2); ok('and does so for longer than a moment', 'not sent' in row(d), row(d)); h.kill()

def full():
    d = floor('full', 'lamp', 'bell'); h = hand.Hand(d, 100, 40, pictures=False); h.does('\r', 900); d.chmod(0o555)
    try: write(h, 'one of glass'); h.does('\x7f', 900); os.utime(d / 'bell.json'); h.settle(3000); there = h.state().get('id'), row(d)
    finally: d.chmod(0o755); free = time.time()
    ok('while the floor cannot write, it goes on showing the comment', '1 not sent' in there[1], there); ok('and the card says that it is only in memory', 'only in memory' in there[1], there)
    ok('and writes it down once it can', hand.until(h, lambda: words(d, 'lamp') == ['one of glass']), words(d, 'lamp')); took = time.time() - free; ok('within 3 seconds, so that an end of the floor soon after loses nothing', took < 3, took)
    ok('then the card no longer says so', hand.until(h, lambda: '1 not sent' in row(d) and 'only in memory' not in row(d)), row(d)); h.kill()

# The answer of a card cannot be read, somebody writes on that card, and the floor ends before the file is put right. The next floor hands over what was typed.
def unread():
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

def again():
    d = floor('again', 'lamp'); rows, ls, ph = d.parent / 'rows.json', d.parent / 'ls.json', d.parent / 'ph'; ls.write_text('[]'); ph.write_text(f'#!/bin/sh\n[ "$1" = waiting ] && cat {rows}; [ "$1" = ls ] && cat {ls}; exit 0\n'); ph.chmod(0o755)
    ask = lambda text: rows.write_text(json.dumps([{'n': 1, 'pane': 'docs', 'who': 'docs', 'state': 'blocked', 'message': text, 'kind': 'phantom', 'group': 'holds', 'waiting_since': 1000}])); ask('Is the old sign to go?')
    def begin(): h = hand.Hand(d, 100, 40, pictures=False, PH_NOTES=str(d.parent / 'notes.txt'), PH_BIN=str(ph)); hand.until(h, lambda: 'old sign' in (d / '.shown.txt').read_text() or 'new sign' in (d / '.shown.txt').read_text()); h.settle(1500); to(h, 'wait-docs'); h.does('\r', 1500); return h
    h = begin(); write(h, 'not before noon'); h.settle(800); drafts = h.state().get('drafts'); h.kill(); (d / '.shown.txt').unlink(); h = begin()
    ok('a comment on the question of a session is there after a new start', (drafts, h.state().get('drafts')) == ('1', '1'), h.state()); h.kill(); (d / '.shown.txt').unlink(); ask('Is the new sign to go?'); h = begin()
    page = (d / '.pages' / 'wait-docs.notes.txt').read_text(); ok('and on its next question it says which one it was written on', h.state().get('id') == 'wait-docs' and 'On your earlier question "Is the old sign to go?": not before noon' in page, (h.state(), page)); h.kill()

# 2 Floors on the question of a session, which has no file but .typed/ID.json. Each has a state file of its own.
def pair(name, *panes):
    d = floor(name); rows, ph = d.parent / 'rows.json', d.parent / 'ph'; ph.write_text(f'#!/bin/sh\n[ "$1" = waiting ] && cat {rows}; [ "$1" = ls ] && echo "[]"; exit 0\n'); ph.chmod(0o755)
    rows.write_text(json.dumps([{'n': 1, 'pane': p, 'who': p, 'state': 'blocked', 'message': f'May the {p} go?', 'kind': 'phantom', 'group': 'holds', 'waiting_since': 1000 + i} for i, p in enumerate(panes)])); real, two = os.getpid, []
    for n in (1, 2):
        os.getpid = lambda n=n: real() * 10 + n
        try: two.append(hand.Hand(d, 100, 40, pictures=False, PH_NOTES=str(d.parent / 'notes.txt'), PH_BIN=str(ph)))
        finally: os.getpid = real
    for h in two: assert hand.until(h, lambda: all(h.to(f'wait-{p}') for p in panes)), (d / '.shown.txt').read_text()
    return d, *two
def kept(d, id):
    try: j = json.loads((d / '.typed' / f'{id}.json').read_text()); return sorted(c['text'] for k in ('comments', 'whole') for c in j[k])
    except (OSError, ValueError): return []
def both(a, b, secs=2.5):   # each looks at the file of the reader twice a second
    end = time.time() + secs
    while time.time() < end: [h.take(100, quiet=100) for h in (a, b)]
def opened(h, id): assert h.to(id), h.state(); h.does('\r', 900); assert hand.until(h, lambda: h.state().get('screen') == 'entry' and h.state().get('id') == id), h.state()
drafts = lambda h: h.state().get('drafts')
L = 'wait-lamp'; far = ('lamp', 'bell', 'door', 'step', 'rope')
went = lambda d, t: (d.parent / 'notes.txt').read_text().count(t) if (d.parent / 'notes.txt').exists() else 0
def anew(h, before='wait-rope'):   # the page is made anew only if that of another card was made in between
    h.to(before); h.settle(1500); h.to(L); h.settle(1500)

def row_open():
    d, a, b = pair('row-open', *far); b.to('wait-rope'); opened(a, L); write(a, 'a green one'); both(a, b); ok('a comment on the question of a session is on the disk', kept(d, L) == ['a green one'], kept(d, L))
    opened(b, L); both(a, b); ok('a second floor opens the same question: the comment stays on the disk', kept(d, L) == ['a green one'], kept(d, L)); ok('and on the card of the first', drafts(a) == '1', a.state()); ok('and is on the card of the second', drafts(b) == '1', b.state())
    write(b, 'and a small one'); both(a, b); ok('one that is written in the second is in both, beside the first', kept(d, L) == ['a green one', 'and a small one'] and (drafts(a), drafts(b)) == ('2', '2'), (kept(d, L), a.state(), b.state())); a.kill(); b.kill()

def row_ahead():
    d, a, b = pair('row-ahead', *far); b.to('wait-rope'); opened(a, L); write(a, 'a green one'); both(a, b); b.to(L); both(a, b)
    ok('a second floor that only has its mark on the question takes nothing away', kept(d, L) == ['a green one'] and drafts(a) == '1', (kept(d, L), a.state())); a.does('\x7f', 900); both(a, b); opened(a, L); both(a, b); ok('nor when the first comes to it again', kept(d, L) == ['a green one'] and drafts(a) == '1', (kept(d, L), a.state()))
    a.does('\x7f', 900); a.to('wait-rope'); opened(b, L); both(a, b); b.does(']c', 500); b.does('d', 300); b.does('d', 900); both(a, b); ok('a comment that is deleted in the second is off the disk', kept(d, L) == [], (kept(d, L), b.state())); opened(a, L); both(a, b); ok('and does not come back from the first', kept(d, L) == [] and (drafts(a), drafts(b)) == ('0', '0'), (kept(d, L), a.state(), b.state())); a.kill(); b.kill()

def row_sent():
    d, a, b = pair('row-sent', *far); b.to('wait-rope'); opened(a, L); write(a, 'a green one'); both(a, b); opened(b, L); both(a, b); had = drafts(b); a.does('\x01\r', 900); there = hand.until(a, lambda: went(d, 'a green one') == 1 and kept(d, L) == []); both(a, b)
    ok('one floor sends a comment while the other has the page open', there and had == '1', (went(d, 'a green one'), kept(d, L), a.state(), b.state())); b.does('\x01\r', 900); both(a, b); ok('sent in the second too, it does not go out twice', went(d, 'a green one') == 1, (d.parent / 'notes.txt').read_text())
    opened(b, L) if b.state().get('screen') != 'entry' else None; write(b, 'a green one'); both(a, b); ok('the same words written again are a new comment', kept(d, L) == ['a green one'], (kept(d, L), b.state())); a.does('\x7f', 900) if a.state().get('screen') == 'entry' else None
    anew(a); both(a, b); ok('which the first floor does not take away', kept(d, L) == ['a green one'] and drafts(b) == '1', (kept(d, L), b.state())); opened(a, L); both(a, b); ok('and it is on the card of the first', drafts(a) == '1', a.state())
    b.does('\x01\r', 900); ok('and goes out, once', hand.until(b, lambda: went(d, 'a green one') == 2 and kept(d, L) == []), (went(d, 'a green one'), kept(d, L))); a.kill(); b.kill()

# The same with 1 Floor alone.
def row_one():
    d, a, b = pair('row-one', *far); b.kill(); opened(a, L); write(a, 'a green one'); a.settle(1500); a.does('\x01\r', 900); there = hand.until(a, lambda: went(d, 'a green one') == 1 and kept(d, L) == []); a.settle(1500)
    opened(a, L) if a.state().get('screen') != 'entry' else None; write(a, 'a green one'); a.settle(1500); ok('with 1 floor alone the same words written again are a new comment', there and kept(d, L) == ['a green one'] and drafts(a) == '1', (there, kept(d, L), a.state()))
    a.does('\x7f', 900); anew(a); opened(a, L); ok('which stays on the card and on the disk', kept(d, L) == ['a green one'] and drafts(a) == '1', (kept(d, L), a.state())); a.does('\x01\r', 900); ok('and goes out, once more and no more', hand.until(a, lambda: went(d, 'a green one') == 2 and kept(d, L) == []), (went(d, 'a green one'), kept(d, L))); a.kill()

def row_types():
    d, a, b = pair('row-types', *far); b.to('wait-rope'); opened(a, L); write(a, 'a green one'); both(a, b); opened(b, L); both(a, b); a.does('\x01\r', 900); there = hand.until(a, lambda: went(d, 'a green one') == 1 and kept(d, L) == []); both(a, b)
    b.does('C', 300); [b.does(x, 500) for x in ('and ', 'a small ', 'one')]; b.does('\r', 500); both(a, b); ok('somebody types in the second after the first has sent: only the new comment is not sent', there and kept(d, L) == ['and a small one'] and drafts(b) == '1', (there, kept(d, L), b.state()))
    b.does('\x01\r', 900); ok('and only that one goes out', hand.until(b, lambda: went(d, 'and a small one') == 1) and went(d, 'a green one') == 1, (d.parent / 'notes.txt').read_text()); a.kill(); b.kill()

# Each letter is a draft that is written down. A stand-in for Python notes what the floor asks of store.py.
def letters():
    d = floor('letters', 'lamp', 'bell'); b = d.parent / 'bin'; b.mkdir(); log = d.parent / 'asked'; log.write_text(''); (b / 'python3').write_text(f'#!/bin/sh\necho "$2" >> {log}\nexec {sys.executable} "$@"\n'); (b / 'python3').chmod(0o755)
    asked = lambda what: log.read_text().split('\n').count(what)
    h = hand.Hand(d, 100, 40, pictures=False, PATH=f'{b}:{hand.TMP}/bin:{os.environ["PATH"]}'); h.does('\r', 900); h.does('C', 300); h.settle(3000); lists = asked('cards')
    for c in 'a lamp that is seen from across the street': h.does(c, 150)
    h.settle(2500); lists, saves = asked('cards') - lists, asked('save'); print(f'     {lists} readings of the list, {saves} savings'); h.does('\r', 300); h.kill()
    ok('what is typed here brings no new reading of the list', lists == 0 and saves > 2, (lists, saves))

# The pieces, each about 2 minutes. Without a number all of them play.
PIECES = [(two, settled, full, letters), (unread, again), (row_open, row_one), (row_ahead, row_types), (row_sent,)]
ALL = (two, settled, full, unread, again, row_open, row_ahead, row_sent, row_one, row_types, letters); assert {*ALL} == {c for p in PIECES for c in p}, 'a part is in no piece, or only in a piece'
hand.pieces(len(PIECES))
for part in PIECES[hand.PIECE - 1] if hand.PIECE else ALL: part()
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

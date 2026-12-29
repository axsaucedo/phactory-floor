#!/usr/bin/env python3
"""Nothing answers without C-a. Then the buttons Send, Yes and No show Enter, y and n and glow, and the next key answers. Above all: whoever begins to
write with nothing chosen answers nothing. guard.py FILE writes the pictures of the buttons beside FILE."""
import base64, json, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand
until = hand.until; A = '\x01'; bad = []
WORDS = ('oh no, only now do you know why you do not say yes to any of my own yellow lanterns', 'yes', 'no', 'you only need one, not nine', 'You Now Own Nothing')
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
def floor(name, **more):
    d = hand.TMP / f'guard-{name}' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True)
    def add(id, title, *a): r = hand.store(d, 'add', id, '--project', 'shop', '--title', title, '--kind', 'decision', '--yes', 'It is bought.', '--no', 'It is not.', '--summary', 'The shop has room for one more, for an hour of work.\n\nIt is red.', *a); assert not r.returncode, r.stderr
    add('lamp', 'Shall the lamp be bought?'); add('three', 'Which of the three?', '--ask', 'The lamp', '--ask', 'The sign', '--ask', 'The door'); add('bell', 'Shall the bell be bought?')
    h = hand.Hand(d, 65, 47, **more); until(h, lambda: h.state().get('entries') == '3'); h.does('g', 300); return h, d
def given(d):
    """All that stands as an answer or went out: nothing of it may come from a plain key."""
    out = []
    for f in sorted(d.glob('*.answer.json')):
        a = json.loads(f.read_text()); out += [(f.name, x.get('is')) for x in [a.get('yes'), *(a.get('each') or [])] if x] + [(f.name, 'sent') for x in a.get('comments', []) + a.get('whole', []) if x.get('sent')]
    return out + [f.name for f in d.glob('sent*')]
def opens(h, id):
    for _ in range(9):
        if h.state().get('screen') == 'overview': break
        h.does('\x7f', 400)
    h.does('g', 200)
    for _ in range(4):
        if h.state().get('id') != id: h.does('j', 200)
    h.does('\r', 600); return until(h, lambda: h.state().get('screen') == 'entry' and h.state().get('id') == id)
def buttons(h):
    """The buttons of the head as a picture, and how much of the bright blue is in them."""
    f = hand.TMP / f'guard-buttons-{os.getpid()}.png'; h.settle(300); h.shot(f); from PIL import Image; i = Image.open(f).convert('RGB').crop((620, 40, 1040, 97)); return i, sum(p[2] > 220 and p[0] < 60 and 140 < p[1] < 215 for p in i.getdata())
lit = lambda h: h.state().get('lit') == '1'

def look():   # 1 and 2
    h, d = floor('look'); opens(h, 'lamp'); h.does('\r', 300); until(h, lambda: h.state().get('editing') == '1'); h.does('why red?', 200); h.does('\r', 500); before, blue = buttons(h)
    h.does(A, 300); was = until(h, lambda: lit(h), 4); keys = h.state().get('keys', ''); on, more = buttons(h); ok('1: C-a changes the buttons, and they glow', was and more > blue + 900 and on.tobytes() != before.tobytes(), (blue, more, h.state()))
    ok('1: the line of keys says what each does', all(k in keys for k in ('y_send_yes', 'n_send_no', 'enter_send')), keys)
    if len(sys.argv) > 1: both = __import__('PIL.Image').Image.new('RGB', (420, 118)); both.paste(before, (0, 0)); both.paste(on, (0, 61)); both.resize((1260, 354)).save(sys.argv[1] + '-buttons.png')
    until(h, lambda: not lit(h), 9); after, _ = buttons(h); ok('2: after a while without a key they read as before', not lit(h) and after.tobytes() == before.tobytes() and not given(d), (h.state(), given(d))); h.does('y', 500); ok('2: and a y then answers nothing', not given(d), given(d))
    for k in ('x', '\x1b', A, 'j', 'o'): h.does(A, 250); h.does(k, 250); h.does('y', 400); ok(f'2: {k!r} ends it, and a y behind it answers nothing', not lit(h) and not given(d) and h.state().get('screen') == 'entry', (h.state(), given(d)))
    h.does(A + '\r', 900); ok('2: C-a Enter sends the comment alone', until(h, lambda: given(d) == [('lamp.answer.json', 'sent'), 'sent-to-the-phantom.txt']), given(d)); h.kill()
def each_answers():   # 2
    h, d = floor('answers'); opens(h, 'lamp'); h.does(A + 'y', 900); ok('2: C-a y answers yes', until(h, lambda: ('lamp.answer.json', 'yes') in given(d)), given(d)); opens(h, 'bell'); h.does(A, 300); h.does('n', 900); ok('2: C-a n answers no', until(h, lambda: ('bell.answer.json', 'no') in given(d)), given(d))
    n = len(given(d)); h.does('yynnoo', 900); ok('3: the same keys again are for no other card', len(given(d)) == n, given(d)); h.kill()
def plain():   # 3 and 6
    h, d = floor('plain')
    for k in 'ynoO': h.does(k, 500); ok(f'3: a plain {k} in the list answers nothing and opens nothing', not given(d) and h.state().get('screen') == 'overview', (h.state(), given(d)))
    for k in 'yno': h.does(A + k, 500); ok(f'6: C-a {k} in the list answers nothing either', not given(d) and h.state().get('screen') == 'overview', (h.state(), given(d)))
    opens(h, 'lamp')
    for k in 'ynoO': h.does(k, 500); ok(f'3: a plain {k} on a card answers nothing, and the line says what to press', not given(d) and h.state().get('screen') == 'entry' and 'C-a' in h.state().get('bar', ''), (h.state(), given(d)))
    opens(h, 'three'); h.does('\x1b[C', 300); h.does('\x1b[B', 300); h.does('\x1b[B', 300)
    for k in 'yno': h.does(k, 500); ok(f'3: a plain {k} marks none of several questions', not given(d) and h.state().get('screen') == 'entry', (h.state(), given(d)))
    h.kill()
def writes(where):   # 4
    h, d = floor('writes-' + where.replace(' ', '-'))
    for w in WORDS:
        if where != 'in the list': opens(h, 'lamp')
        if where == 'after a comment': h.does('\r', 300); until(h, lambda: h.state().get('editing') == '1'); h.does('red', 200); h.does('\r', 60)
        for c in w: h.send(c); h.take(35, quiet=35)
        h.settle(700); ok(f'4: whoever writes "{w[:24]}" {where} answers nothing', not given(d), (given(d), h.state()))
        for _ in range(3): h.does('\x1b', 200)   # out of whatever a letter of it began
    h.kill()
def comment():   # 5
    h, d = floor('comment'); opens(h, 'lamp'); h.does('\r', 300); until(h, lambda: h.state().get('editing') == '1'); h.does(WORDS[0], 300); h.does('\r', 700)
    ok('5: a comment keeps all its letters', until(h, lambda: [c['text'] for c in hand.entry(d, 'lamp')['answer']['comments']] == [WORDS[0]]) and not given(d), hand.entry(d, 'lamp')['answer']); h.kill()
def session():   # 3, in the question of a session
    d = hand.TMP / 'guard-session' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); sock = d.parent / 's'; sock = sock if len(str(sock)) < 100 else hand.pathlib.Path(f'/tmp/floor-guard-{os.getpid()}.s'); f = d.parent / 'asks.json'; ph = hand.Ph(sock)
    f.write_text(json.dumps([{'code': 'k3', 'pane': 'shop', 'name': 'the shop', 'about': 'The lamps go public', 'folder': '/shop', 'asks': 'gh repo edit shop/lamps', 'text': 'Bash\n\tgh repo edit shop/lamps', 'since': 1000}])); ph.reply = {'ok': True, 'text': ''}
    h = hand.Hand(d, 65, 40, PH_ASKS=str(f), PH_SOCK=str(sock)); until(h, lambda: h.state().get('entries') == '1'); sent = lambda: [g[1] for g in ph.got if g[1].get('text') in ('yes', 'no')]
    for k in 'yno': h.does(k, 400)
    h.does('\r', 700); until(h, lambda: h.state().get('screen') == 'entry')
    for k in 'yno': h.does(k, 400)
    ok('3: no plain key answers the question of a session', not sent() and h.state().get('screen') == 'entry', (sent(), h.state())); h.does(A + 'y', 900); ok('2: C-a y does', until(h, lambda: [g['text'] for g in sent()] == ['yes']), sent()); h.kill()
def one():   # the ph of the next version: it hands over the letters that we name, by signs of its own
    d = hand.TMP / 'guard-one' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); sock = d.parent / 's'; sock = sock if len(str(sock)) < 100 else hand.pathlib.Path(f'/tmp/floor-guard-{os.getpid()}.s'); f = d.parent / 'asks.json'; f.write_text('[]'); ph = hand.Ph(sock); ph.slow = 1.5   # its word comes after the card is drawn
    sign = lambda n: f'\x1b[9{n:03}~'; ph.then = lambda j: ph.reply.update(text=base64.b64decode(j.get('data', '')).decode())
    named = lambda: [base64.b64decode(g[1]['data']).decode() for g in ph.named]
    r = hand.store(d, 'add', 'lamp', '--project', 'shop', '--title', 'Shall the lamp be bought?', '--kind', 'decision', '--yes', 'It is bought.', '--no', 'It is not.', '--summary', 'The shop has room for one more, for an hour of work.'); assert not r.returncode, r.stderr
    h = hand.Hand(d, 65, 47, PH_ASKS=str(f), PH_SOCK=str(sock)); until(h, lambda: h.state().get('entries') == '1'); ok('one C-a: the list names no letters', not any(named()), named()); opens(h, 'lamp'); ok('one C-a: an open card names its letters', until(h, lambda: named()[-1:] == ['yn\r']), named())
    ok('one C-a: the line says C-a once', until(h, lambda: 'C-a_answer' in h.state().get('keys', '') and 'C-a_C-a' not in h.state().get('keys', '')), h.state())
    for k in (A + 'y', A + A + 'y', 'y', 'n', 'o'): h.does(k, 300)
    ok('one C-a: no key alone answers, only what ph hands over', not given(d) and h.state().get('screen') == 'entry', (given(d), h.state())); h.does(sign(1), 300); ok('one C-a: the sign of ph lights the buttons', until(h, lambda: lit(h)), h.state()); time.sleep(5.5); h.settle(200); ok('one C-a: ph counts the time and not the board', lit(h), h.state())
    h.does('y', 300); ok('one C-a: also then a plain y answers nothing', not given(d), given(d)); h.does(sign(0), 300); ok('one C-a: and the other sign turns them dark', until(h, lambda: not lit(h)) and not given(d), h.state()); h.does(sign(1), 200); h.does(sign(ord('y')), 900)
    ok('one C-a: the y that ph hands over answers', until(h, lambda: ('lamp.answer.json', 'yes') in given(d)), given(d)); ok('one C-a: and the list has no letters again', until(h, lambda: named()[-1:] == ['']), named()); h.kill()
def prompt():   # an answer is with ph at once, also when the one before it has set work in motion and the phantom is busy
    d = hand.TMP / 'guard-prompt' / 'phantom' / 'board'; shutil.rmtree(d.parent.parent, ignore_errors=True); d.mkdir(parents=True); came = d.parent / 'came'; ph = d.parent / 'ph'
    ph.write_text(f'#!/bin/sh\ncase "$1" in floor) date +%s >> {came}; cat > /dev/null; echo typed;; tell) sleep 25; echo taken;; ls) echo "[]";; esac\n'); ph.chmod(0o755); X = {'PH_BIN': str(ph), 'PH_NOTES': str(d.parent / 'notes'), 'PH_DIR': str(d.parent.parent)}
    for id in ('lamp', 'bell'): r = hand.store(d, 'add', id, '--project', 'shop', '--title', f'Shall the {id} be bought?', '--kind', 'decision', '--yes', 'It is bought.', '--no', 'It is not.', '--summary', 'The shop has room for one more, for an hour of work.', '--gives', 'painter', '--ends', 'It hangs', '--guess', '20', **{**X, 'PH_BIN': str(d.parent / 'ls')}) if (d.parent / 'ls').write_text('#!/bin/sh\necho \'[{"pane":"painter","state":"idle","needs":""}]\'\n') and (d.parent / 'ls').chmod(0o755) is None else None; assert not r.returncode, r.stderr
    h = hand.Hand(d, 65, 47, **X); until(h, lambda: h.state().get('entries') == '2'); times = lambda: [int(x) for x in came.read_text().split()] if came.exists() else []
    opens(h, 'lamp'); h.does(A + 'y', 600); until(h, lambda: len(times()) == 1); opens(h, 'bell'); t = time.time(); h.does(A + 'y', 300); until(h, lambda: len(times()) == 2, 60); late = times()[-1] - t if len(times()) == 2 else 99
    ok('an answer reaches ph within seconds, also behind one that sets work in motion', late < 6, f'{late:.0f} s'); h.kill()
CASES = {'prompt': prompt, 'look': look, 'one': one, 'answers': each_answers, 'plain': plain, 'on a card with nothing chosen': writes, 'in the list': writes, 'after a comment': writes, 'comment': comment, 'session': session}
if __name__ == '__main__':
    if case := os.environ.get('CASE'): f = CASES[case]; f(case) if f is writes else f(); sys.exit(bool(bad))
    def one(c): r = subprocess.run([sys.executable, __file__, *sys.argv[1:]], env={**os.environ, 'CASE': c}, capture_output=True, text=True); print((r.stdout + r.stderr[-900:]).strip(), flush=True); return c if r.returncode else None
    with ThreadPoolExecutor(4) as ex: bad = [c for c in ex.map(one, CASES) if c]
    print('failed:', ', '.join(bad) if bad else 'none'); sys.exit(bool(bad))

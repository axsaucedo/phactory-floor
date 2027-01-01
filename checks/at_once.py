#!/usr/bin/env python3
"""Each key of the board, and a click on its answers, changes something on the screen, also while ph does not answer. The time is from the key to the first letter that comes
back. Here it is red only if nothing comes: whether keys got slower is judged by make slower, which plays this with two commits on the same Mac, since a limit in
milliseconds says more about the machine."""
import base64, json, os, pathlib, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand
LIMIT = 2000   # then nothing has come, as in slower.py
TRIES = 1 if hand.TIMES else 3
# What was pressed before, and the key that is measured.
KEYS = {'down in the list': ([], 'j'), 'open a card': ([], '\r'), 'yes in the list': ([], 'y'), 'no in the list': ([], 'n'), 'send in the list': (['\r', '\r', 'ab', '\r', '\x7f'], 'o'), 'all that is in progress': (['G'], '\t'), 'lines for cards': ([], 'v'), 'the work': ([], 'w'),
    'down on a card': (['\r'], 'j'), 'half a page down': (['\r'], '\x04'), 'Tab on a card': (['\r'], '\t'), 'the buttons light': (['\r'], '\x01'), 'yes on a card': (['\r'], '\x01y'), 'a comment begins': (['\r'], '\r'), 'a letter of a comment': (['\r', '\r', 'ab'], 'c'), 'a comment ends': (['\r', '\r', 'ab'], '\r'),
    'yes with a comment': (['\r', '\r', 'ab', '\r'], '\x01y'), 'send a comment': (['\r', '\r', 'ab', '\r'], '\x01\r'), 'send and the next one': (['\r', '\r', 'ab', '\r'], '\x01O'), 'back to the list': (['\r'], '\x7f'), 'a search begins': (['\r'], '/'), 'a click on a card': ([], '\x1b[<0;500;160M\x1b[<0;500;160m')}
def first(h, key):
    """ms from the key to the first thing that comes back."""
    while hand.select.select([h.fd], [], [], 0.45)[0]: os.read(h.fd, 1 << 16)
    t = time.time(); h.send(key); r = hand.select.select([h.fd], [], [], 5)[0]; return round((time.time() - t) * 1000) if r else 5000
def board(name): d = hand.TMP / 'at-once' / name / 'board'; shutil.rmtree(d.parent, ignore_errors=True); subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True); return d
def plain(name):
    before, key = KEYS[name]; took = []
    for i in range(TRIES):
        d = board(f'{list(KEYS).index(name)}')
        if name == 'all that is in progress':   # Tab is there for more than five of them
            for n in range(8): (d / f'more{n}.json').write_text(json.dumps({**json.loads((d / 'logo.json').read_text()), 'id': f'more{n}', 'state': 'progress'}))
        h = hand.Hand(d, 100, 40, pictures=False)
        for k in before: h.does(k, 300)
        took.append(first(h, key)); h.settle(200); s = h.state(); h.kill()
        if 'look_again' in s.get('bar', ''): return f'it was held back, so this is no time of what it does: {s}'
        if took[-1] <= LIMIT: break
    return min(took)
# An answer as it is given in ph, which hands over C-a and the letter behind it by signs of its own, and by a click on Yes and No. Where it comes from, and what it says.
# Each has to go out too, or the time would be that of a click beside the button.
ANSWERS = {**{f"C-a {k[0]} by ph's own signs": ('signs', k) for k in ('yes', 'no')}, **{f'a click on {k} {where}': (where, k) for where in ('in the list', 'on a card') for k in ('yes', 'no')}}
def button(h, word):
    """Where that answer stands on the first card of the list: its letters are green or red, at the right."""
    from PIL import Image
    f = hand.TMP / f'button-{os.getpid()}.png'; h.settle(300); h.shot(f); i = Image.open(f).convert('RGB'); w, ink = i.size[0], {'yes': (104, 222, 150), 'no': (255, 94, 135)}[word]
    return next(((x, y + 6) for y in range(33, 600) for x in range(w - 420, w - 60) if sum(abs(a - b) for a, b in zip(i.getpixel((x, y)), ink)) < 60), (0, 0))
def answer(name):
    where, word = ANSWERS[name]; took = []
    for i in range(TRIES):
        d = board(f'answer-{list(ANSWERS).index(name)}'); more = {}; sock = pathlib.Path(f'/tmp/floor-once-{os.getpid()}.s')
        if where == 'signs': asks = d.parent / 'asks.json'; asks.write_text('[]'); ph = hand.Ph(sock); ph.then = lambda j: ph.reply.update(text=base64.b64decode(j.get('data', '')).decode()); more = {'PH_ASKS': str(asks), 'PH_SOCK': str(sock)}
        h = hand.Hand(d, 100, 40, pictures=where == 'in the list', **more); h.does('g', 300)
        if where != 'in the list': h.does('\r', 700); hand.until(h, lambda: h.state().get('screen') == 'entry')
        if where == 'signs':
            sign = lambda n: f'\x1b[9{n:03}~'; hand.until(h, lambda: 'C-a_answer' in h.state().get('keys', '') and 'C-a_C-a' not in h.state().get('keys', '')); h.settle(400)
            took.append(max(first(h, sign(1)), first(h, sign(ord(word[0])))))
        else:   # the pointer goes there first and rests, as that of a person
            x, y = button(h, word) if where == 'in the list' else (1600 - (166 if word == 'yes' else 90), 72); h.does(f'\x1b[<35;{x};{y}M', 1100); took.append(first(h, f'\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m'))
        said = lambda: hand.entry(d, 'logo')['answer']['yes'] or {}; went = hand.until(h, lambda: said().get('is') == word and said().get('sent')); s = h.state(); h.kill()
        if where == 'signs': ph.s.close(); sock.unlink(missing_ok=True)
        if not went: return f'that {word} did not go out: {said()} {s}'
        if took[-1] <= LIMIT: break
    return min(took)
# The way of an answer is broken, each time for the question of an agent, a card that is answered in a session, and a comment to the phantom.
# The board goes on at once, says in a sentence what became of it, keeps the words, and in the end exactly one has arrived.
def way(name):
    what, how = name.split(', '); d = board('way-' + re.sub(r'\W', '-', name)); base = d.parent; sock = pathlib.Path(f'/tmp/floor-once-{os.getpid()}.s'); ph = hand.Ph(sock); asks, floor, hang, away = base / 'asks.json', base / 'floor', base / 'hang', base / 'away'; asks.write_text('[]'); floor.write_text('')
    cli = base / 'ph'; cli.write_text(f'#!/bin/sh\n[ "$1" = ls ] && echo \'[{{"pane":"shop","state":"blocked","needs":"x"}}]\' && exit\n[ "$1" = waiting ] && echo "[]" && exit\n[ "$1" = floor ] && {{ [ -e {away} ] && {{ echo "ph does not run" >&2; exit 1; }}; [ -e {hang} ] && exec sleep 20; cat >> {floor}; echo typed; }}\nexit 0\n'); cli.chmod(0o755)
    more = {'PH_SOCK': str(sock), 'PH_ASKS': str(asks), 'PH_BIN': str(cli), 'PH_NOTES': str(base / 'notes'), 'PH_DIR': str(base)}
    if name == 'a comment, gone': (base / 'answers.json').write_text('{"phantom": {"does": "rest"}, "answers": []}'); more['PH_ANSWERS'] = str(base / 'answers.json')   # without IDs it goes into the notes, and has arrived
    if what == 'a question': asks.write_text(json.dumps([{'code': 's1', 'pane': 'shop', 'name': 'the shop', 'kind': 'held', 'asks': 'approve Bash: ls', 'text': 'tool: Bash\nfolder: /shop\ncommand: gh repo edit x/lamps --visibility public', 'since': int(time.time()) - 60, 'yes': '', 'no': '', 'about': '', 'why': '', 'says': '', 'gone': False, 'cut': False, 'lasting': False}]))
    if what == 'a card': r = hand.store(d, 'add', 'sign', '--title', 'Shall the sign be hung?', '--project', 'shop', '--kind', 'permission', '--enter', 'shop', 'yes, hang it', 'no, wait', '--summary', 'The shop has a new sign. A yes costs an hour, a no costs nothing.', inp='The sign is there, and the hooks too.', **more); assert not r.returncode, r.stderr; hand.store(d, 'top', 'sign', '1')
    h = hand.Hand(d, 100, 40, pictures=False, **more); shown = lambda: (d / '.shown.txt').read_text(); title = {'a question': 'x/lamps', 'a card': 'Shall the sign', 'a comment': 'Which lantern'}[what]; row = lambda: next((l for l in shown().split('\n') if title in l and not l.startswith('entry')), '')
    def until(f, s=15):
        end = time.time() + s
        while not f() and time.time() < end: h.take(100, quiet=100)
        return bool(f())
    until(lambda: title in shown()); go = lambda: h.to('ask') if what == 'a question' else h.does('g', 300); go(); h.does('\r', 700); until(lambda: h.state().get('screen') == 'entry'); before = len(ph.got); sent = lambda: floor.read_text().count('hang it high') + sum(1 for l in ((base / 'notes').read_text() if (base / 'notes').exists() else '').split('\n') if 'hang it high' in l) + sum(g[1].get('op') == 'floor' and ph.reply['ok'] and 'hang it high' in g[1].get('text', '') for g in ph.got[before:]) if what == 'a comment' else sum(1 for g in ph.got[before:] if g[1].get('text') == 'yes' and ph.reply['ok'] and not g[1].get('data', '').startswith('VG8g'))
    if what == 'a comment': h.does('C', 400); h.does('hang it high'); h.does('\r', 700)
    if how == 'slow': ph.slow = 2; hang.write_text('') if what == 'a comment' else None
    if how == 'refused': ph.reply = {'ok': False, 'err': 'there is no session shop'}; d.chmod(0o555) if what == 'a comment' else None
    if how == 'gone': sock.rename(sock.with_suffix('.away')); away.write_text('')
    o = first(h, '\x01' + ('\r' if what == 'a comment' else 'y')); time.sleep(.4); j = first(h, 'j'); out = [o, j]; said = ''
    if hand.TIMES: h.kill(); ph.s.close(); d.chmod(0o755); [p.unlink(missing_ok=True) for p in (sock, sock.with_suffix('.away'))]; return out, [], '', ''
    if how in ('refused', 'gone'):
        ok = until(lambda: 'not sent, send it again' in row() or how == 'gone' and 'PH_ANSWERS' in more and 'it may have gone out already' in row()); said = row(); ph.reply = {'ok': True, 'text': ''}; d.chmod(0o755); (sock.with_suffix('.away').rename(sock), away.unlink()) if how == 'gone' else None; before = len(ph.got)
        go(); h.does('\r', 700); until(lambda: h.state().get('screen') == 'entry'); kept = until(lambda: h.state().get('drafts') == '1', 5); h.does('\x01\r', 500)
    else: ok = kept = True
    came = until(lambda: sent() == 1); until(lambda: 'sending' not in row()); h.take(2500, quiet=2500); once = sent() == 1; left = 'to send' not in row() and 'not sent, send' not in row() and ('progress' in row() or what == 'a question' and not row()); h.kill(); ph.s.close(); sock.unlink(missing_ok=True)
    return out, [n for n, g in (('it says that it is not sent', ok), ('the words are kept', kept), ('it arrives', came), ('once', once), ('and leaves what waits', left)) if not g], said, row()
# A session that begins to wait, from the moment that ph's answer is written down to its row on the screen. The best of five, and under a second:
# a program that looks only at each full second needs longer than that each time. The number is only our own rule.
def row_comes():
    d = board('row'); rows, cli, took = d.parent / 'rows.json', d.parent / 'ph', []; rows.write_text('[]'); cli.write_text(f'#!/bin/sh\n[ "$1" = waiting ] && cat {rows}; [ "$1" = ls ] && echo "[]"; exit 0\n'); cli.chmod(0o755)
    h = hand.Hand(d, 100, 40, pictures=False, PH_BIN=str(cli), PH_NOTES=str(d.parent / 'notes')); shown, asked = d / '.shown.txt', d / '.waiting'; hand.until(h, lambda: asked.exists() and shown.exists()); h.settle(1200)
    for n in range(5):
        new = d.parent / 'rows.new'; new.write_text(json.dumps([{'n': 1, 'pane': f'stall{n}', 'who': 'stall', 'state': 'blocked', 'message': f'lantern number {n}', 'kind': 'needs', 'group': 'holds', 'waiting_since': time.time()}])); new.rename(rows)
        came = hand.until(h, lambda: f'lantern number {n}' in shown.read_text(), 25); took.append(round((time.time() - asked.stat().st_mtime) * 1000) if came is not False and f'lantern number {n}' in shown.read_text() else 25000)
        if took[-1] < 900: break
    h.kill(); return min(took)
# On a full Mac each saving takes long. A new card comes while somebody writes: it is there soon after, and does not wait for a saving of each letter.
def letters():
    d = board('letters'); slow = d.parent / 'slow'; slow.mkdir(); f = slow / 'python3'; f.write_text(f'#!/bin/sh\n[ "$2" = save ] && {{ echo save >> {slow}/saves; sleep 0.5; }}\nexec {sys.executable} "$@"\n'); f.chmod(0o755)
    h = hand.Hand(d, 100, 40, pictures=False, PATH=f'{slow}:{hand.env(d)["PATH"]}'); h.does('\r', 700); h.does('\r', 300); text = 'the sign is too small for it'
    for n, c in enumerate(text):
        if n == 3: (d / 'late.json').write_text(json.dumps({**json.loads((d / 'logo.json').read_text()), 'id': 'late', 'title': 'Who brings the ladder?', 'asked': time.time()}))
        h.does(c, 80)
    h.does('\r', 200); h.does('\x7f', 100); t = time.time(); came = hand.until(h, lambda: 'Who brings the ladder?' in (d / '.shown.txt').read_text(), 30); took = round((time.time() - t) * 1000)
    kept = hand.until(h, lambda: [c['text'] for c in hand.entry(d, 'logo')['answer']['comments']] == [text], 30); h.kill(); return took if came and kept else 30000
# And an answer goes before the drafts of another card, behind what was written on its own. The first saving lasts until the answer is given.
def before_drafts():
    d = board('before'); slow = d.parent / 'slow'; slow.mkdir(); f = slow / 'python3'; f.write_text(f'#!/bin/sh\ncase "$2" in save|send) echo "$2 $3" >> {slow}/did;; esac\nn=0; [ "$2 $3" = "save logo" ] && while [ ! -e {slow}/go ] && [ $n -lt 600 ]; do sleep 0.05; n=$((n+1)); done\nexec {sys.executable} "$@"\n'); f.chmod(0o755)
    (d / 'late.json').write_text(json.dumps({**json.loads((d / 'logo.json').read_text()), 'id': 'late', 'title': 'Who brings the ladder?'})); h = hand.Hand(d, 100, 40, pictures=False, PATH=f'{slow}:{hand.env(d)["PATH"]}')
    h.to('logo'); h.does('\r', 600); h.does('\r', 200)
    for c in 'too small': h.does(c, 40)
    h.does('\r', 150); h.does('\x7f', 300); h.to('late'); h.does('\r', 500); h.does('C', 200); h.does('the long one', 100); h.does('\r', 200); h.does('\x01y', 200); (slow / 'go').touch(); did = lambda: (slow / 'did').read_text().split('\n')
    there = hand.until(h, lambda: 'send late' in did() and [c['text'] for c in hand.entry(d, 'logo')['answer']['comments']] == ['too small'], 60); said = hand.entry(d, 'late')['answer']; h.kill(); all = did()
    return 0 if there and all[:all.index('send late')].count('save logo') == 1 and all[all.index('send late') - 1] == 'save late' and [bool(c['sent']) for c in said['whole']] == [True] else ' '.join(all)
# The Floor ends in the middle, right after the last letter or right after a send. What was written and marked is there at the next start, once, as not sent.
def ends(sent):
    d = board('ends-sent' if sent else 'ends'); slow = d.parent / 'slow'; slow.mkdir(); f = slow / 'python3'; f.write_text(f'#!/bin/sh\n[ "$2" = save ] && sleep 5\nexec {sys.executable} "$@"\n'); f.chmod(0o755); text = 'half a thought'
    h = hand.Hand(d, 100, 40, pictures=False, PATH=f'{slow}:{hand.env(d)["PATH"]}'); h.to('logo'); h.does('\r', 700); h.does('\r', 300)
    for c in text: h.does(c, 30)
    h.take(3000, quiet=400)
    if sent: h.does('\r', 100); h.does('\x01y', 400); h.take(3000, quiet=400)
    seen = next((l for l in (d / '.shown.txt').read_text().split('\n') if 'Which lantern' in l), ''); os.kill(h.pid, hand.signal.SIGKILL); time.sleep(6); h.kill(); wrong = []
    if sent and not ('progress' in seen and 'sending' in seen): wrong.append(f'the row does not say that it is on its way: {seen}')
    h = hand.Hand(d, 100, 40, pictures=False); a = hand.entry(d, 'logo')['answer']; row = lambda: next((l for l in (d / '.shown.txt').read_text().split('\n') if 'Which lantern' in l), '')
    if [(c['text'], bool(c['sent'])) for c in a['comments']] != [(text, False)]: wrong.append(f'the words: {a["comments"]}')
    if sent and not (a['yes'] and a['yes']['is'] == 'yes' and not a['yes']['sent']): wrong.append(f'the yes: {a["yes"]}')
    if not hand.until(h, lambda: 'progress' not in row() and 'not sent' in row(), 5): wrong.append(f'the row: {row()}')
    if (d / 'sent-to-the-phantom.txt').exists(): wrong.append('something went out')
    h.kill(); return 0 if not wrong else '; '.join(wrong)
# python3 may be a script that needs a second to begin. Once the Floor has found the program behind it, the script begins no more. One that cannot say it is used as it is.
def python(finds):
    d = board('python' if finds else 'python-as-it-is'); slow = d.parent / 'slow'; slow.mkdir(); f, did = slow / 'python3', slow / 'did'; f.write_text(f'#!/bin/sh\necho "$1 $2" >> {did}\n' + ('' if finds else '[ "$1" = -c ] && exit 1\n') + f'exec {sys.executable} "$@"\n'); f.chmod(0o755)
    h = hand.Hand(d, 100, 40, pictures=False, BOARD_PYTHON='', PATH=f'{slow}:{hand.env(d)["PATH"]}'); asked = hand.until(h, lambda: did.exists() and any(l.startswith('-c') for l in did.read_text().split('\n')), 20); h.settle(2500); did.write_text('')
    h.to('logo'); h.does('\r', 700); h.does('C', 300); h.does('hang it high', 100); h.does('\r', 300); kept = hand.until(h, lambda: [c['text'] for c in hand.entry(d, 'logo')['answer']['whole']] == ['hang it high'], 30); h.kill(); began = did.read_text().split('\n')
    return 0 if asked and kept and any('save' in l or 'store.py' in l for l in began) != finds else f'asked {asked}, kept {kept}, began {began}'
PYTHONS = {'python3 begins by its own program, not by a script before it': True, 'and one that does not say where it is does its work as before': False}
ENDS = {'ended right after a letter, no word is lost': False, 'ended right after a send, the words and the yes are there as not sent': True}
FIRST = 'an answer goes before the drafts of another card, and with the words on its own'
ROW, LETTERS = 'a session that waits comes into the list', 'a new card comes soon after a comment, though each saving is slow'
WAYS = [f'{a}, {b}' for a, b in (('a question', 'slow'), ('a card', 'slow'), ('a comment', 'slow'), ('a question', 'refused'), ('a card', 'refused'), ('a comment', 'refused'), ('a question', 'gone'), ('a card', 'gone'), ('a comment', 'gone'))]
if __name__ == '__main__':
    if len(sys.argv) > 1: print(json.dumps(row_comes() if sys.argv[1] == ROW else letters() if sys.argv[1] == LETTERS else before_drafts() if sys.argv[1] == FIRST else ends(ENDS[sys.argv[1]]) if sys.argv[1] in ENDS else python(PYTHONS[sys.argv[1]]) if sys.argv[1] in PYTHONS else plain(sys.argv[1]) if sys.argv[1] in KEYS else answer(sys.argv[1]) if sys.argv[1] in ANSWERS else way(sys.argv[1]))); sys.exit()
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); return n, json.loads(r.stdout.strip().split('\n')[-1]) if r.returncode == 0 else r.stderr[-500:]
    if hand.TIMES:
        with ThreadPoolExecutor(4) as pool: all = list(pool.map(one, [*WAYS, *KEYS, *ANSWERS]))
        for n, t in all: [print(f'ok   {m}: {ms if isinstance(ms, int) else 5000} ms') for m, ms in (((n, t[0][0]), (f'{n}, the next key', t[0][1])) if isinstance(t, list) else ((n, t), (f'{n}, the next key', 5000)) if n in WAYS else ((n, t),))]
        sys.exit()
    with ThreadPoolExecutor(4) as pool: all = list(pool.map(one, [ROW, LETTERS, FIRST, *PYTHONS, *ENDS, *WAYS, *KEYS, *ANSWERS]))
    bad = []
    for n, t in all:
        good = isinstance(t, int) and t <= {ROW: 900, LETTERS: 5000}.get(n, LIMIT) or isinstance(t, list) and max(t[0]) <= LIMIT and not t[1]; bad += [] if good else [n]
        print('ok  ' if good else 'FAIL', n, f'{t} ms' if isinstance(t, int) else t if isinstance(t, str) else f'{t[0][0]} ms, the next key {t[0][1]} ms' + ('' if good else f', wrong: {t[1:]}'))
    print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

#!/usr/bin/env python3
"""A card that offers several ways takes the advised one with y. Its buttons say only Yes and No, and the line on what a yes does begins with the number. A comment beside that yes goes out in the same message, which says that the
comment counts where it says something else. o sends the comment alone. No key asks a second question.
Where the answer is entered in a session, the comment goes along in the same message."""
import base64, json, os, pathlib, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand
S = 'The lamp can hang in three places, and the first two cost less than the third.'
def start(name, cols=65):
    d = hand.TMP / f'ways-{name}' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True)
    r = hand.store(d, 'add', 'lamp', '--project', 'shop', '--title', 'Where does the lamp hang?', '--kind', 'decision', '--yes', 'It hangs in the window.', '--no', 'It stays in its box.', *([] if name == 'plain' else ['--ways', '3']), '--summary', S, inp='In the window, at the door or over the till?')
    assert not r.returncode, r.stderr
    return hand.Hand(d, cols, 40), d, lambda: (d / 'sent-to-the-phantom.txt').read_text() if (d / 'sent-to-the-phantom.txt').exists() else ''
def until(h, f, s=12):
    end = time.time() + s
    while not f() and time.time() < end: h.take(80, quiet=80)
    return bool(f())
def ways(name):
    bad = []
    def ok(what, good, more=''):
        print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
        if not good: bad.append(what)
    if name == 'store':
        d = hand.TMP / 'ways-store' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True)
        add = lambda *a, text='Which way is it, of these?', s=S: hand.store(d, 'add', 'lamp', '--project', 'shop', '--title', 'Where does the lamp hang?', '--kind', 'decision', '--yes', 'In the window.', '--no', 'In its box.', '--summary', s, *a, inp=text)
        r = add(s=S + '\n\n1. The door.\n2. The till.'); ok('a numbered list to choose from that does not say which one y takes is refused', r.returncode and '--ways' in r.stderr, r.stderr)
        ok('and taken once it says it', not add('--ways', '2', s=S + '\n\n1. The door.\n2. The till.').returncode); ok('one with no list needs nothing', not add().returncode); ok('a list of things to approve has a question for each', not add('--ask', 'The door', '--ask', 'The till', s=S + '\n\n1. The door.\n2. The till.').returncode)
        ok('not together with --ask', add('--ways', '1', '--ask', 'one', '--ask', 'two').returncode); return bad
    if name in ('session', 'no'):
        yes = name == 'session'; d = hand.TMP / f'ways-{name}' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); asks = d.parent / 'asks.json'; asks.write_text('[]')
        ph = d.parent / 'ph'; ph.write_text('#!/bin/sh\necho "[]"\n'); ph.chmod(0o755); sock = pathlib.Path(f'/tmp/floor-ways-{os.getpid()}.s'); X = dict(PH_BIN=str(ph))
        r = hand.store(d, 'add', 'lamp', '--project', 'shop', '--title', 'Where does the lamp hang?', '--kind', 'decision', '--enter', 'shop', 'yes, hang it up', 'no, leave it', '--summary', S, inp='In the window, or where else?', **X); assert not r.returncode, r.stderr
        srv = hand.Ph(sock); srv.reply = {'ok': True, 'text': 'taken'}; h = hand.Hand(d, 65, 40, pictures=False, PH_NOTES=str(d / 'sent-to-the-phantom.txt'), PH_ASKS=str(asks), PH_SOCK=str(sock), **X)
        h.does('\r', 700); until(h, lambda: h.state().get('screen') == 'entry'); h.does('C', 400); until(h, lambda: h.state().get('editing') == '1'); h.does('over the till, by the clock', 300); h.does('\r', 700)
        until(h, lambda: hand.entry(d, 'lamp')['answer']['whole']); time.sleep(.5); h.does('\x01y' if yes else '\x01n', 1200); ent = lambda: [g[1] for g in srv.got if g[1]['op'] == 'enter' and g[1]['text'] != 'ready']; until(h, ent)
        got = base64.b64decode(ent()[0]['data']).decode() if ent() else ''; ok(f'the comment goes into the session with the {"yes" if yes else "no"}, in one message', len(ent()) == 1 and got.split('\n')[0] == ('yes, hang it up' if yes else 'no, leave it') and got.endswith('over the till, by the clock'), (ent(), got))
        note = d / 'sent-to-the-phantom.txt'; ok('and the phantom has both too', until(h, lambda: note.exists() and 'by the clock' in note.read_text() and ('Yes: ' if yes else 'No: ') in note.read_text()), note.exists() and note.read_text())
        h.kill(); sock.unlink(missing_ok=True); return bad
    h, d, sent = start(name, 38 if name == 'comment' else 65); comment = lambda: [c for k in ('comments', 'whole') for c in hand.entry(d, 'lamp')['answer'][k]]
    h.does('\r', 700); until(h, lambda: h.state().get('screen') == 'entry'); h.does('\x01', 300); keys = h.state().get('keys', '').replace('_', ' '); ok('the button and the keys say only yes, also with ways', 'y send yes|' in keys + '|' and ', 3' not in keys, keys); h.does('\x1b', 200)
    if name not in ('alone', 'plain'): h.does('C', 400); until(h, lambda: h.state().get('editing') == '1'); h.does('the door is better', 300); h.does('\r', 700); until(h, lambda: h.state().get('editing') == '0'); until(h, comment)
    if name == 'list': h.does('\x7f', 700); until(h, lambda: h.state().get('screen') == 'overview'); h.does('\r', 700); until(h, lambda: h.state().get('screen') == 'entry')
    time.sleep(.5); h.shot(hand.TMP / f'ways-{name}.png'); h.does('\x01' + ('\r' if name == 'comment' else 'n' if name == 'other' else 'y'), 900); W = {'yes': 'Yes, 3: It hangs', 'list': 'Yes, 3: It hangs', 'alone': 'Yes, 3: It hangs', 'plain': 'Yes: It hangs', 'other': 'No: It stays'}.get(name, 'the door is better')
    ok('one key sends it, with no question in between', until(h, lambda: W in sent()), (sent(), h.state()))
    if name not in ('alone', 'plain'): ok('with the comment, once', sent().count('the door is better') == 1, sent())
    ok('the message says that the comment counts', ('counts where it says something else' in sent()) == (name in ('yes', 'list')), sent()); ok('and has a yes only where one was given', ('Yes' in sent()) == (name not in ('comment', 'other')), sent())
    ok('the card is in progress', until(h, lambda: hand.entry(d, 'lamp')['state'] == 'progress')); ok('and the list is there', until(h, lambda: h.state().get('screen') == 'overview'), h.state())
    h.kill(); return bad
CASES = ('store', 'yes', 'comment', 'list', 'other', 'alone', 'plain', 'session', 'no')
if __name__ == '__main__':
    if len(sys.argv) > 1: sys.exit(bool(ways(sys.argv[1])))
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); print((f'-- {n}\n' + r.stdout + r.stderr[-900:]).strip(), flush=True); return n if r.returncode else None
    with ThreadPoolExecutor(3) as ex: bad = [n for n in ex.map(one, CASES) if n]
    print('failed:', ', '.join(bad) if bad else 'none'); sys.exit(bool(bad))

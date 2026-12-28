#!/usr/bin/env python3
"""A yes on a card makes its piece of work by itself, played with real keys: the piece, its words, its source and what the session is told.
A stand-in for ph keeps what it is told. The board and the work are made up."""
import json, re, shutil, subprocess, sys, time
import hand
bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
D = hand.TMP / 'gives'; shutil.rmtree(D, ignore_errors=True); P = D / 'phantom'; B, W = P / 'board', P / 'work'; B.mkdir(parents=True); told, ls = D / 'told', D / 'ls.json'; told.write_text('')
ls.write_text(json.dumps([{'pane': 'painter', 'state': 'idle', 'about': ''}, {'pane': 'phantom', 'state': 'idle'}]))
ph = D / 'ph-stand-in'; ph.write_text(f'#!/bin/sh\n[ "$1" = ls ] && cat {ls} && exit\n[ "$1" = floor ] && {{ cat >> {D}/floor; echo typed; exit; }}\nprintf "%s|" "$@" >> {told}; echo >> {told}\n'); ph.chmod(0o755)
more = {'PH_BIN': str(ph), 'PH_NOTES': str(D / 'notes'), 'PH_DIR': str(D)}
def add(id, title, *a, kind='decision', yes='All twelve lanterns are painted blue.'):
    r = hand.store(B, 'add', id, '--title', title, '--project', 'shop', '--kind', kind, '--summary', 'The shop has twelve lanterns. A yes costs an hour, a no costs nothing.', *([] if '--ask' in a and not yes else ['--yes', yes, '--no', 'They stay as they are.']), *a, inp='Twelve lanterns are there, and the paint too.', **more); return r
GIVES = ('--gives', 'painter', '--ends', 'all twelve are blue, with a picture', '--guess', '40')
short = lambda id: json.loads((B / f'{id}.json').read_text())['short']
def pieces(): return {f.stem: f.read_text() for f in W.glob('???.md')} if W.exists() else {}
def heard(who): return [l for l in told.read_text().split('\n') if l.startswith(f'tell|{who}|')]
def until(f, s=25):
    end = time.time() + s
    while not f() and time.time() < end: time.sleep(.1)
    return f()
def play(keys, done):
    """The first card is opened, and these are the keys on it."""
    told.write_text(''); h = hand.Hand(B, 100, 40, pictures=False, **more); h.does('\r', 900)
    for k in keys: h.does(k, 700)
    good = until(done); time.sleep(1); h.kill(); return good
def end(id): hand.store(B, 'end', id, **more)
told_me = lambda word: any(word in l for l in heard('phantom'))

r = add('no-one', 'Paint the lanterns blue?', '--gives', 'nobody', *GIVES[2:]); ok('a session that is not there is refused', r.returncode == 1 and 'no session nobody' in r.stderr, r.stderr); r = add('no-end', 'Paint the lanterns blue?', *GIVES[:2]); ok('so is a card that does not say where it ends', r.returncode == 1 and '--ends' in r.stderr, r.stderr)
r = add('blue', 'Paint the lanterns blue?', *GIVES); ok('a card that names its session goes up', r.returncode == 0, r.stderr); s = short('blue')
ok('a yes makes the piece', play(['y', 'o'], lambda: told_me('is with painter')) and len(pieces()) == 1, (told.read_text(), pieces())); id, page = next(iter(pieces().items()), ('', ''))
ok('with the words, the source, the end and the guess', all(x in page for x in ('yes: All twelve lanterns are painted blue.', f'source: card {s}', 'ends: all twelve are blue, with a picture', 'thought: 40', 'session: painter', 'state: going', 'title: Paint the lanterns blue?')), page)
ok('the session gets one message, and I one line', len(heard('painter')) == 1 and id in heard('painter')[0] and len(heard('phantom')) == 1 and f'card {s}' in heard('phantom')[0], told.read_text()); told.write_text('')
hand.store(B, 'send', 'blue', inp='{"yes": "yes"}', **more); time.sleep(1); ok('the same yes once more makes no second one', len(pieces()) == 1 and not heard('painter'), told.read_text()); end('blue')

add('green', 'Paint the door green?', *GIVES); ok('a no makes nothing', play(['n', 'o'], lambda: 'No:' in (D / 'floor').read_text()) and len(pieces()) == 1 and not told.read_text(), told.read_text()); end('green')
add('small', 'Paint the small lanterns?', *GIVES); (D / 'floor').write_text(''); ok('only a comment makes nothing', play(['\r', 'which ones do you mean', '\r', 'o'], lambda: 'which ones' in (D / 'floor').read_text()) and len(pieces()) == 1 and not told.read_text(), told.read_text()); end('small')
add('red', 'Paint the gate red?', *GIVES); ok('a yes with a comment goes to the session all the same', play(['\r', 'yes, but only the left wing', '\r', 'y', 'o'], lambda: told_me('is with painter')) and len(pieces()) == 2, told.read_text())
m = (heard('painter') or [''])[0]; ok('the comment stands in the message to the letter, before the rest, and what to do about it', 0 < m.find('"yes, but only the left wing"') < m.find('ask the phantom before you begin') < m.find('It ends when'), m); ok('and on the page of the piece', any('only the left wing' in p for p in pieces().values()), pieces()); end('red')
add('sell', 'Put the lamp into the window for all to see?', *GIVES, kind='permission'); n = len(pieces()); ok('on a permission it waits for the phantom', play(['\r', 'not the old one', '\r', 'y', 'o'], lambda: told_me('it waits for you')) and len(pieces()) == n + 1 and not heard('painter') and told_me('not the old one'), told.read_text()); end('sell')
add('sold', 'Put the bell into the window too?', *GIVES, kind='permission'); ok('and without a comment it does not', play(['y', 'o'], lambda: told_me('is with painter')) and len(heard('painter')) == 1, told.read_text()); end('sold')

add('some', 'Which of them shall be cleaned?', *GIVES, '--ask', 'The lamps', '--ask', 'The door', '--ask', 'The bell'); n = len(pieces()); before = set(pieces())
ok('of several things those with a yes are in one piece', play(['\t\t\t', '\r', '\t\t\t', '\r', '\t', '\r', 'o'], lambda: told_me('is with painter')) and len(pieces()) == n + 1, (told.read_text(), json.loads((B / 'some.answer.json').read_text()))); new = [pieces()[x] for x in set(pieces()) - before]; said = json.loads((B / 'some.answer.json').read_text())['each']
want = [w for w, x in zip(('The lamps', 'The door', 'The bell'), said) if x and x['is'] == 'yes']; ok('and only those', new and 0 < len(want) < 3 and f"yes: {' ... '.join(want)}\n" in new[0], (new, said)); end('some')

add('plan', 'The plan for the shop: shall it be built?', *GIVES, '--step', 'ADRs', kind='review'); ok('a yes to the ADRs begins in V', play(['y', 'o'], lambda: told_me('is with painter')) and any('step: Verification' in p and 'steps: R A V' in p for p in pieces().values()), pieces()); end('plan')
w = next(i for i, p in pieces().items() if 'The plan for the shop' in p); f = W / f'{w}.md'; f.write_text(f.read_text().replace('step: Verification', 'step: ADRs'))
add('next-step', 'The plan once more: is it right now?', '--work', w, '--step', 'ADRs', kind='review'); n = len(pieces()); ok('a card of a piece that is there makes no new one, and its next step begins', play(['y', 'o'], lambda: told_me('painter was told')) and len(pieces()) == n and 'step: Verification' in f.read_text(), (told.read_text(), f.read_text())); ok('and the session hears it once', len(heard('painter')) == 1 and w in heard('painter')[0] and 'Verification' in heard('painter')[0], told.read_text()); end('next-step')
add('gone', 'Hang the lanterns up again?', *GIVES); ls.write_text('[]'); n = len(pieces()); ok('if the session has gone the piece is there and I hear it', play(['y', 'o'], lambda: told_me('is not there')) and len(pieces()) == n + 1 and not heard('painter') and any('Hang the lanterns' in p and 'state: next' in p for p in pieces().values()), told.read_text()); end('gone')
add('plain', 'Is the shop open on Sunday?'); n = len(pieces()); (D / 'floor').write_text(''); ok('a card without these words does what it did', play(['y', 'o'], lambda: 'Yes:' in (D / 'floor').read_text()) and len(pieces()) == n and not told.read_text(), told.read_text())
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

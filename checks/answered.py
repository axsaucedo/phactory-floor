#!/usr/bin/env python3
"""Whoever has answered something sees that at once, and it leaves what waits for them: the row of a session, a card, and a card that is answered in a session.
It comes back with a new question, or when the phantom brings it back. A dot alone is not sent. ph is a stand-in, and the sessions are made up."""
import json, shutil, sys, time
import hand
bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
D = hand.TMP / 'answered'; shutil.rmtree(D, ignore_errors=True); d = D / 'phantom/board'; d.mkdir(parents=True); rows, ls, sent = D / 'rows.json', D / 'ls.json', D / 'sent'
ph = D / 'ph'; ph.write_text(f'#!/bin/sh\n[ "$1" = waiting ] && cat {rows}; [ "$1" = ls ] && cat {ls}; [ "$1" = floor ] && {{ cat >> {sent}; echo typed; }}; exit 0\n'); ph.chmod(0o755); sent.write_text('')
def waits(question='Red or green?', since=100.0): rows.write_text(json.dumps([{'n': 1, 'pane': 'docs', 'who': 'docs', 'state': 'blocked', 'message': question, 'kind': 'needs', 'group': 'holds', 'waiting_since': since, 'about': 'the sign'}])); ls.write_text(json.dumps([{'pane': 'docs', 'state': 'blocked', 'needs': question, 'message': question}, {'pane': 'shop', 'state': 'blocked', 'needs': 'x', 'message': 'x'}]))
more = {'PH_BIN': str(ph), 'PH_NOTES': str(D / 'notes'), 'PH_DIR': str(D)}
def add(id, title, *a): r = hand.store(d, 'add', id, '--title', title, '--project', 'shop', '--kind', 'decision', '--summary', 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.', *a, inp='The shop needs a second lamp.', **more); assert not r.returncode, r.stderr
waits(); add('lamp', 'Which lamp comes next?', '--yes', 'It is bought.', '--no', 'The place stays empty.'); add('hung', 'Shall the sign be hung today?', '--enter', 'shop', 'yes, hang it', 'no, wait')
shown = lambda: (d / '.shown.txt').read_text() if (d / '.shown.txt').exists() else ''; row = lambda title: next((l for l in shown().split('\n') if title in l), '')
def until(f, s=20):
    end = time.time() + s
    while not f() and time.time() < end: h.take(100, quiet=100)
    return bool(f())
def go(id):
    h.does('g')
    for _ in range(9):
        if h.state().get('id') == id: return
        h.does('j', 200)
def says(id, text, key='\r'): go(id); h.does('\r'); until(lambda: h.state().get('screen') == 'entry'); h.does('C', 400); h.does(text); h.does('\r', 700); h.does('\x01' + key, 900)
h = hand.Hand(d, 65, 47, **more); ok('a session that waits has a row', until(lambda: 'Waits for you' in row('Red or green?')), shown())
says('wait-docs', '.'); ok('a dot alone is not sent', not sent.read_text() and h.state().get('screen') == 'entry' and 'Waits for you' not in sent.read_text(), sent.read_text())
h.does('C', 400); h.does('red, as the lamp'); h.does('\r', 700); t = time.time(); h.send('\x01\r'); until(lambda: h.state().get('screen') == 'overview', 3); took = time.time() - t
ok('a comment on it is sent once', until(lambda: 'red, as the lamp' in sent.read_text()) and sent.read_text().count('red, as the lamp') == 1, sent.read_text()); ok(f'and the list is there {took:.1f} s after the key', took < 1, took)
ok('its row says that it has an answer, and when', until(lambda: f"you answered {time.strftime('%H:%M')[:4]}" in row('Red or green?') and 'the phantom is on it' in row('Red or green?')), row('Red or green?')); h.take(6000, until=b'never'); ok('and still after the list was read anew', 'you answered' in row('Red or green?') and 'progress' in row('Red or green?'), row('Red or green?'))
if len(sys.argv) > 1: h.pictures = True; h.shot(sys.argv[1])
h.kill(); h = hand.Hand(d, 65, 47, **more); ok('also after a new start', until(lambda: 'you answered' in row('Red or green?')), shown())
says('lamp', 'the green one'); ok('a card with a comment says so too', until(lambda: 'you answered' in row('Which lamp') and 'progress' in row('Which lamp')), row('Which lamp')); says('hung', 'after the rain'); ok('and one that is answered in a session', until(lambda: 'you answered' in row('Shall the sign') and 'progress' in row('Shall the sign')), row('Shall the sign'))
hand.store(d, 'back', 'hung', '1', **more); ok('what is brought back waits again', until(lambda: 'Decision' in row('Shall the sign') and 'Top 5' in row('Shall the sign')), row('Shall the sign'))
r = hand.store(d, 'back', 'docs', **more); ok('a row too', r.returncode == 0 and until(lambda: 'Waits for you' in row('Red or green?')), (r.stderr, row('Red or green?'))); says('wait-docs', 'red it is'); until(lambda: 'you answered' in row('Red or green?')); waits('And how high?', 200.0); ok('a new question of that session waits again', until(lambda: 'Waits for you' in row('And how high?')), shown())
# The question of a session is settled while they write on it: the words stay, and go to the phantom.
waits('Which nail holds it?', 300.0); until(lambda: 'Waits for you' in row('Which nail')); go('wait-docs'); h.does('\r'); until(lambda: h.state().get('screen') == 'entry'); h.does('C', 400); h.does('the long'); rows.write_text('[]'); ls.write_text(json.dumps([{'pane': 'shop', 'state': 'blocked', 'needs': 'x', 'message': 'x'}])); time.sleep(7); h.settle(); h.does(' one'); h.does('\r', 900)
h.does('\x7f', 700) if h.state().get('screen') == 'entry' else None; ok('a row stays when its question is over, if words are on it', until(lambda: 'Its question is over' in row('Which nail') and '1 not sent' in row('Which nail')), shown()); go('wait-docs'); h.does('\r', 900); h.does('\x01\r', 900); ok('and o sends them whole', until(lambda: 'the long one' in sent.read_text() and 'which waits no more' in sent.read_text()), sent.read_text()[-300:])
# The question of a session is gone while they read it, and comes back a little later: the card is open all the time.
waits('Which rope is it?', 400.0); until(lambda: 'Waits for you' in row('Which rope')); go('wait-docs'); h.does('\r'); until(lambda: h.state().get('screen') == 'entry' and h.state().get('id') == 'wait-docs'); open_ = lambda: h.state().get('screen') == 'entry' and h.state().get('id') == 'wait-docs'
rows.write_text('[]'); ls.write_text('[]'); ok('the card that is read stays open when its question is gone, and says so', until(lambda: 'question_is_over' in h.state().get('bar', '')) and open_(), h.state()); h.take(5000, until=b'never'); ok('also some seconds later', open_(), h.state())
waits('Which rope is it?', 400.0); ok('and when the question comes back it asks again', until(lambda: 'question_is_over' not in h.state().get('bar', '') and 'answer' in h.state().get('keys', '')) and open_(), h.state())
rows.write_text('[]'); ls.write_text('[]'); until(lambda: 'question_is_over' in h.state().get('bar', '')); h.does('\x7f', 700); ok('closed by hand it is gone', until(lambda: h.state().get('screen') == 'overview' and not row('Which rope')), shown()[:400])
# Something else on the board changes while they write: the words are on the screen afterwards, and o sends them.
add('bell', 'Shall the bell ring at noon?', '--yes', 'It rings.', '--no', 'It is quiet.'); until(lambda: 'Shall the bell' in shown()); go('bell'); h.does('\r'); until(lambda: h.state().get('screen') == 'entry'); h.does('C', 400); h.does('only on'); add('wall', 'Which colour gets the wall?', '--yes', 'White.', '--no', 'As it is.'); time.sleep(2.5); h.does(' sundays'); h.does('\r', 900)
ok('a comment is still there when another card came while it was written', h.state().get('drafts') == '1' and h.state().get('editing') == '0', h.state()); h.does('\x01\r', 900); ok('and it goes out whole', until(lambda: 'only on sundays' in sent.read_text()), sent.read_text()[-300:])
h.kill(); print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

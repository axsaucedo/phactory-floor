#!/usr/bin/env python3
"""The board as the owner plays it, with keys, the mouse and windows of many sizes, in a terminal of our own with made-up entries."""
import fcntl, os, shutil, signal, struct, subprocess, sys, termios, time
import hand
d = hand.TMP / 'play' / 'board'; out = d / 'sent-to-the-phantom.txt'; shutil.rmtree(d.parent, ignore_errors=True); bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more)
    if not good: bad.append(what)
def new(cols=100, rows=40, **x):
    subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True); return hand.Hand(d, cols, rows, pictures=False, **x)
def until(f):
    """What is written goes through the store beside the board, so it is there a moment later."""
    end = time.time() + 8
    while time.time() < end:
        try:
            if f(): return True
        except (KeyError, IndexError, StopIteration, TypeError, ValueError): pass
        time.sleep(0.1)
    return False
def comes(h, f):
    """The board looks once a second whether something has changed, and on a busy Mac it takes longer."""
    end = time.time() + 10
    while time.time() < end:
        h.take(300, quiet=300)
        if f(): return True
    return False
E = lambda id: hand.entry(d, id); sent = lambda: out.read_text() if out.exists() else ''
def notes(id): return [c for c in E(id)['answer']['comments'] if c['sent'] is None]
def size(h, cols, rows):
    h.size = (cols, rows); fcntl.ioctl(h.fd, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0)); os.kill(h.pid, signal.SIGWINCH); h.settle(700)
S = lambda h, k: h.state().get(k)
def on(h): return (S(h, 'screen'), S(h, 'id'))

h = new(); ok('it starts with the list, on what holds up work', on(h) == ('overview', 'logo'), h.state())
h.does('G'); h.does('g'); ok('G and g go to the ends', S(h, 'id') == 'logo')
h.does('\x04'); a = S(h, 'id'); h.does('\x15'); ok('Ctrl-d and Ctrl-u go half a screen', a != 'logo' and S(h, 'id') == 'logo', a)
h.does('v'); ok('v shows lines, and that is kept', until(lambda: (d / '.view').read_text() == 'lines')); h.does('v')
h.does('jj\r', 900); ok('Enter opens an entry', on(h) == ('entry', 'look'), h.state())
h.does('Gkk'); s = h.state(); ok('one goes to a line of its second part', s['part'] == '2' and int(s['line']) > 1, s)
h.does('\r'); ok('Enter begins a comment there', S(h, 'editing') == '1'); h.does('why is it slow? o y n q'); h.does('\x1b\r'); h.does('is it the engine?'); h.does('\r')
n = lambda: notes('look')[0]; f = str(hand.ROOT / 'checks/demo/findings.md')
ok('a comment of two lines stands with its file, its line and its words, and its letters were no commands', until(lambda: n()['text'] == 'why is it slow? o y n q\nis it the engine?' and n()['part'] == f and n()['line'] == int(s['line']) and n()['quote']), notes('look'))
h.does('C'); h.does('go on.'); h.does('\r'); ok('C is one on the whole entry', until(lambda: E('look')['answer']['whole'][0]['text'] == 'go on.'))
h.does('\x01y'); ok('y does nothing where nothing asks for a yes', E('look')['answer']['yes'] is None and sent() == '')
h.does('\x01O', 900); ok('O sends all of it in one message', until(lambda: 'why is it slow' in sent() and 'On the whole: go on.' in sent()), sent())
ok('and the next open entry is there', on(h) == ('entry', 'logo'), h.state())
h.does('\x01y', 900); ok('y sends the yes at once, with what it does', until(lambda: 'Yes: Lantern 2 becomes the sign.' in sent()), sent()); ok('and the entry is in progress', until(lambda: E('logo')['state'] == 'progress'))
h.does('\x7f', 700); ok('Backspace goes back to the list', S(h, 'screen') == 'overview'); h.kill()

h = new(); (d / 'logo.md').write_text('# Which lantern?\n\nTake [the one](other.md) or [the other](third.md).\n\nmore\n'); (d / 'other.md').write_text('# The one\n\nIt is here.\n'); time.sleep(4); h.settle(); h.does('\r', 900); says = []
for _ in range(5): h.does('\t'); says.append(S(h, 'at'))
ok('in an entry Tab goes on through all that one can do there, and round', says == ['yes', 'no', 'whole', 'page', 'yes'], says)
h.does('\x1b[Z'); ok('shift with Tab goes back', S(h, 'at') == 'page', h.state())
h.does('gg\x1b[B'); h.does('\r', 700); ok('Down goes to the first link and Enter opens it', S(h, 'home') == '0', h.state())
h.does('\x7f', 700); ok('Backspace comes back from there to the entry', S(h, 'home') == '1' and on(h) == ('entry', 'logo'), h.state()); h.does('\x7f', 700); ok('and once more to the list', S(h, 'screen') == 'overview', h.state())
h.does('\r', 900); h.does('gg'); h.does('\r'); h.does('abc'); h.does('\x7f'); h.does('\r'); ok('in a comment Backspace only takes a letter', until(lambda: [c['text'] for c in notes('logo')] == ['ab']) and on(h) == ('entry', 'logo'), notes('logo'))
h.does('gg'); h.does('\x1b[Z'); ok('from a paragraph without a link shift with Tab leads to send', S(h, 'at') == 'send', h.state()); h.does('\t'); h.does('\t'); ok('and Tab to Yes', S(h, 'at') == 'yes', h.state()); h.does('\r', 900); ok('where Enter sends it, with the comment', until(lambda: 'Yes: Lantern 2' in sent() and 'ab' in sent()), sent()); h.kill()

h = new(); h.does('\r', 900); h.does('\r'); h.does('not lost'); kept = until(lambda: [c['text'] for c in notes('logo')] == ['not lost']); typing = S(h, 'editing') == '1'; h.kill()   # each draft is written by a program of its own, which a busy Mac starts late
ok('a board that is killed in the middle of a comment has kept it', kept and typing and [c['text'] for c in notes('logo')] == ['not lost'], notes('logo'))
h = hand.Hand(d, 100, 40, pictures=False); h.does('\r', 900); ok('and shows it after a new start', S(h, 'drafts') == '1', h.state()); h.kill()

h = new(); h.does('j'); r = hand.store(d, 'add', 'lamp', '--title', 'Which lamp comes next?', '--project', 'shop', '--kind', 'decision', '--summary', 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.', '--yes', 'It is bought.', '--no', 'The place stays empty.', inp='The shop needs a second lamp, and the red one is there.')
ok('a new entry comes while the board is open, and one stays where one was', comes(h, lambda: S(h, 'entries') == '4') and S(h, 'id') == 'done', (r.stderr, h.state()))
time.sleep(10); hand.store(d, 'add', 'lamp2', '--title', 'And which lamp after that?', '--project', 'shop', '--kind', 'decision', '--summary', 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.', '--yes', 'It is bought.', '--no', 'The place stays empty.', inp='The shop needs a third lamp too, in the spring.'); ok('also when nobody was at it for a while', comes(h, lambda: S(h, 'entries') == '5') and S(h, 'id') == 'done', h.state())
hand.store(d, 'end', 'lamp2'); comes(h, lambda: S(h, 'entries') == '4'); h.does('g', 300); h.does('\r', 900); h.does('\r'); h.does('half a th'); comes(h, lambda: 'a comment is open for typing' in (d / '.shown.txt').read_text()); ok('.shown.txt says that a comment is open, and not its words', 'a comment is open for typing' in (w := (d / '.shown.txt').read_text()) and 'half a' not in w, w); (d / 'logo.md').write_text('# Another text\n\nIt was changed.\n'); time.sleep(2.5); h.settle(); ok('an entry that changes does not take the comment away that one types', S(h, 'editing') == '1' and on(h) == ('entry', 'logo'), h.state())
h.does('ought'); h.does('\r'); comes(h, lambda: S(h, 'drafts') == '1'); ok('it is whole, and the draft stays with the new text', [c['text'] for c in notes('logo')] == ['half a thought'] and S(h, 'drafts') == '1', (notes('logo'), h.state()))
hand.store(d, 'end', 'logo', 'taken back'); ok('one that is settled while it is read stays open, and says so', comes(h, lambda: 'question_is_over' in S(h, 'bar')) and S(h, 'screen') == 'entry', h.state()); h.does('\x01y', 500); ok('and takes no answer', S(h, 'screen') == 'entry' and not (E('logo')['answer']['yes'] or {}).get('sent') if any(e['id'] == 'logo' for e in hand.entries(d)) else S(h, 'screen') == 'entry', h.state()); h.does('\x7f', 900); ok('closed, it is there only for the words on it that were not sent', comes(h, lambda: S(h, 'screen') == 'overview' and 'not sent' in next((l for l in (d / '.shown.txt').read_text().split('\n') if 'Which lantern becomes' in l), '')), h.state()); h.kill()

h = new(); h.does('jj\r', 900); h.does('Gkk\r'); h.does('before'); line = S(h, 'line'); size(h, 70, 30); h.does(' o after'); h.does('\r')
ok('a window that changes while one writes: the comment goes on', until(lambda: notes('look')[0]['text'] == 'before o after') and sent() == '', notes('look')); h.kill()
h = new(60, 20); h.does('\r', 900)
for s in ((40, 12), (200, 60), (30, 8), (100, 40)): size(h, *s)
ok('very small and very large windows one after the other', on(h) == ('entry', 'logo'), h.state()); h.kill()

h = new(73, 47); h.pictures = True; h.read(); full = lambda: sum(bool(h.rows.get(y)) for y in range(1, h.size[1] + 1)); h.does('j'); size(h, 147, 47)
ok('after a change of size every row is there at once', full() == 46, full()); h.does('\r', 900); size(h, 73, 47); ok('in an entry too, whose last row has the keys', full() == 46, full()); size(h, 147, 47); wide = S(h, 'keys'); size(h, 24, 47); narrow = S(h, 'keys'); size(h, 147, 47)
ok('where the window gets too narrow for all keys of a card the least needed go, and they come back', 0 < len(narrow) < len(wide) and S(h, 'keys') == wide, (wide, narrow, S(h, 'keys'))); size(h, 73, 47)
for i in range(4):   # a busy Mac draws too few pictures of the way: then once more, and whatever is seen has to go to the left
    if i: h.kill(); h = new(73, 47); h.pictures = True; h.read(); h.does('j'); h.does('\r', 900)
    h.does('C'); h.does('fine'); h.does('\r', 600); time.sleep(1.5); h.settle(); h.send('\x01O'); seen, end = [], time.time() + 6
    while time.time() < end and not (seen and seen[-1] == {(1, 0, 73)} and any(len(s) == 2 for s in seen)):
        if h.take(300, until=hand.END): seen.append({(p[1], p[2], p[3]) for y, r in h.rows.items() if y < 46 for p in r})
    two = [s for s in seen if len(s) == 2]; edge = [next(p[2] for p in s if p[0] == 1) for s in two]
    if len(two) >= 4 or edge != sorted(edge, reverse=True): break
if len(two) < 4: print(f'slow this Mac drew {len(two)} pictures of the way in the last of four tries: too few to tell how smooth it is. checks/measure.py does, on a calm Mac', flush=True)
ok('after O the entry goes out to the left while the next one comes in', len(two) >= 2 and edge == sorted(edge, reverse=True), edge); ok('and it stands there in the end', seen and seen[-1] == {(1, 0, 73)} and hand.until(h, lambda: S(h, 'id') == 'logo'), (seen[-1:], h.state())); h.kill()

g = d.parent / 'graph'; g.write_text(f'#!/bin/sh\necho seen >> {d.parent}/graph.txt\nread x\n'); g.chmod(0o755); (d.parent / 'graph.txt').unlink(missing_ok=True)
h = new(73, 47, PH_GRAPH=str(g)); h.pictures = True; h.does('m', 600); ok('m runs the graph in its place', hand.until(h, lambda: (d.parent / 'graph.txt').exists())); h.send('\r'); h.settle(900); ok('and when that ends the board is there again, every row', full() == 46 and S(h, 'screen') == 'overview', (full(), h.state())); h.kill()
now = d.parent / "now it's"; seen = lambda: (d.parent / 'graph.txt').exists()   # the metrics: s is there once they said that they can run
def metrics(can, floor):
    (d.parent / 'graph.txt').unlink(missing_ok=True); now.write_text(f'#!/bin/sh\n[ "$1" = can ] && {{ {can}; }}\n[ "$1" = floor ] && {{ echo seen >> {d.parent}/graph.txt; {floor}; }}\n'); now.chmod(0o755); h = new(65, 40, BOARD_METRICS=str(now)); h.settle(); return h
h = metrics('exit 0', 'read x; exit 0'); hand.until(h, lambda: 'Metrics' in h.row); h.does('s', 600); ok('s runs the metrics in its place', until(seen)); h.send('\r'); h.settle(900); ok('and the board is there again', S(h, 'screen') == 'overview', h.state()); h.does('\r', 700); ok('and its keys work', S(h, 'screen') == 'entry', h.state()); h.kill()
h = metrics('exit 0', 'exit 1'); h.does('s', 600); ok('metrics that do not start leave the board as it was', until(seen) and S(h, 'screen') == 'overview', h.state()); h.does('\r', 700); ok('and its keys work too', S(h, 'screen') == 'entry', h.state()); h.kill()
h = metrics('exit 1', 'exit 0'); h.does('s', 600); ok('without their engine there is no key', not seen() and S(h, 'screen') == 'overview', h.state()); h.kill()
h = metrics('exec sleep 60', 'exit 0'); time.sleep(3); h.settle(); h.does('s', 600); ok('nor with one that does not know the question, which is ended', not seen() and not subprocess.run(['pgrep', '-P', str(h.pid)], capture_output=True, text=True).stdout.strip(), h.state()); h.kill()
late = d.parent / 'late'; late.unlink(missing_ok=True); h = metrics(f'[ -e {late} ] && exit 0; touch {late}; exec sleep 60', 'read x; exit 0'); h.pictures = True; ok('metrics that are too slow once are asked again', hand.until(h, lambda: 'Metrics' in h.row, 30), h.row); h.does('s', 600); ok('and then s runs them', until(seen), h.state()); h.kill()
h = new(65, 40, BOARD_METRICS='/no/such/now'); h.does('s', 600); ok('nor where nothing is', S(h, 'screen') == 'overview', h.state()); h.kill()
h = new(73, 47, PH_NOTES=str(d.parent / 'n.txt'), PH_BIN='/usr/bin/true'); h.does('q', 600); ok('beside the phantom q does not close it', os.waitpid(h.pid, os.WNOHANG)[0] == 0); h.kill()
h = new(); h.does('q', 300); time.sleep(0.6); ok('alone it does', os.waitpid(h.pid, os.WNOHANG)[0] == h.pid)
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

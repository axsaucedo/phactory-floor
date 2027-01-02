#!/usr/bin/env python3
"""ph restarts while the Floor is open in it: a real ph of our own, with a home and a folder of its own, ended and started again by its process id. The Floor goes with
it and comes back with it. Then it says what is not sent and what may have gone out, nothing that was typed is lost, and each answer is with the phantom once.
Saving and sending hang in store.py until ph has ended, so what comes back is what the Floor itself had written down."""
import json, os, subprocess, sys, time
import hand, house
P = house.P; d, notes, hangs = P / 'phantom/board', P / 'phantom/page-comments.txt', P / 'hangs'; bad = []
LAMP, BELL = 'Which lantern', 'May the bell ring?'
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
class Ours(house.House):
    """With a phantom, which is a stand-in for Claude Code that never thinks, and the Floor beside it."""
    def before(self):
        self.env.update(PH_TERMINAL=house.me(), BOARD_PYTHON='python3')   # ph hands our letters over only after a key of a person
        (P / 'settings.json').write_text(json.dumps({'phantom': 'claude', 'panel': str(hand.BOARD)})); subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True)
        r = hand.store(d, 'add', 'bell', '--project', 'shop', '--title', BELL, '--kind', 'permission', '--summary', 'The shop has a new bell. A yes costs an hour, a no costs nothing.', '--yes', 'It rings at eight.', '--no', 'It stays silent.', inp='It hangs over the door already.'); assert not r.returncode, r.stderr
        f = P / 'bin/python3'; f.write_text(f'#!/bin/sh\ncase "$2" in save|send) if [ -e "{hangs}" ]; then while [ -e "{hangs}" ]; do sleep 0.1; done; exit 1; fi;; esac\nexec "{sys.executable}" "$@"\n'); f.chmod(0o755)
H = Ours(169, 51)
text = lambda f: f.read_text() if f.exists() else ''
shown = lambda: text(d / '.shown.txt')
row = lambda title: next((l for l in shown().split('\n') if title in l and not l.startswith('entry')), '')
floor = lambda: (shown().split() + ['', ''])[1]   # its process id, from "program N of"
sent = lambda words: text(notes).count(words)
def until(f, secs=30):
    end = time.time() + secs
    while not f() and time.time() < end: H.window(.1)
    return bool(f())
def lives(pid):
    try: os.kill(int(pid), 0); return True
    except (OSError, ValueError): return False
def there():
    """The keys go to the Floor, wherever ph has put it."""
    find = lambda: next((p['pane'] for p in json.loads(H.ph('ls', '--json').stdout or '[]') if p.get('program') == 'board'), None); until(find); H.ph('focus', find() or 'board'); H.window(1)
def opens(title):
    H.types('g', .5)
    for _ in range(9):
        if row(title).startswith('>'): break
        was = shown(); H.types('j', .3); until(lambda: shown() != was, 5)
    H.window(.6); H.types('\r', .5); return until(lambda: '\nentry ' in shown() and title in shown())
def restarts():
    """The old Floor is gone and another one is there."""
    was = floor(); H.again(lambda: hangs.unlink()); new = until(lambda: floor() not in ('', was) and '\nthe list\n' in shown()); there(); return new and not lives(was)
try:
    H.types('\x01g', 4); until(lambda: '\nthe list\n' in shown()); there()
    # A comment that is ended, and one that is still typed.
    ok('a card opens', opens(LAMP), shown()); hangs.touch(); H.types('C', .5); until(lambda: 'a comment is open' in shown()); H.types('the round one', .5); H.types('\r', .5); until(lambda: 'a comment is open' not in shown() and ', not sent' in shown() or 'on the whole: 1 comment' in shown())
    H.types('gg', .5); H.types('jj', .5); H.types('\r', .5); until(lambda: 'a comment is open' in shown()); H.types('half a thought', .5)
    drafts = lambda: text(d / '.typed/logo.json'); ok('both are on the disk before ph ends', until(lambda: 'the round one' in drafts() and 'half a thought' in drafts()), drafts())
    ok('ph restarts, and the Floor with it', restarts(), (shown(), text(P / 'daemon.log')[-600:])); ok('its row says that 2 comments are not sent', until(lambda: '2 not sent' in row(LAMP)), row(LAMP))
    kept = lambda: sorted((c['text'], bool(c['sent'])) for k in ('comments', 'whole') for c in hand.entry(d, 'logo')['answer'][k]); ok('both are there to the letter', until(lambda: kept() == [('half a thought', False), ('the round one', False)]), kept())
    ok('and nothing went out by itself', not sent('the round one') and not sent('half a thought'), text(notes))
    ok('the card opens again', opens(LAMP), shown()); H.window(.6); H.types('\x01y', 1); ok('a yes takes both along, once', until(lambda: 'in progress' in row(LAMP)) and [sent(w) for w in ('Lantern 2 becomes the sign.', 'the round one', 'half a thought')] == [1, 1, 1], (row(LAMP), text(notes)))
    # A yes that ph has, and that is written down nowhere else when ph ends.
    ok('another card opens', opens(BELL), shown()); H.window(.6); hangs.touch(); H.types('\x01y', .1); ok('its yes is with ph', until(lambda: sent('It rings at eight.') == 1), text(notes))
    ok('ph restarts once more', restarts(), (shown(), text(P / 'daemon.log')[-600:])); ok('the row says that the yes may have gone out already', until(lambda: 'it may have gone out already' in row(BELL)), row(BELL))
    opens(BELL); H.window(.6); H.types('\x01y', 1); ok('the same key once more brings it to its end', until(lambda: 'in progress' in row(BELL)), row(BELL)); H.window(2); ok('and the phantom has that yes once', sent('It rings at eight.') == 1, text(notes))
finally: hangs.unlink(missing_ok=True); H.close()
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

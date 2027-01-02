#!/usr/bin/env python3
"""A yes on a card makes its piece of work by itself, played with real keys: the piece, its words, its source and what the session is told.
A stand-in for ph keeps what it is told. Each case has a made-up board, a made-up list of work and a program of its own, and they run side by side."""
import json, os, pathlib, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand
GIVES = ('--gives', 'painter', '--ends', 'all twelve are blue, with a picture', '--guess', '40')

class Shop:
    def __init__(self, name):
        self.name, self.good = name, True; self.D = D = hand.TMP / f'gives-{name}'; shutil.rmtree(D, ignore_errors=True); self.B, self.W = D / 'phantom/board', D / 'phantom/work'; self.B.mkdir(parents=True); self.told, self.floor = D / 'told', D / 'floor'; self.told.write_text(''); self.floor.write_text(''); self.there('painter')
        ph = D / 'ph-stand-in'; ph.write_text(f'#!/bin/sh\n[ "$1" = ls ] && cat {D}/ls.json && exit\n[ "$1" = floor ] && {{ cat >> {self.floor}; echo typed; exit; }}\n[ "$1" = tell ] && {{ printf "%s|" "$@"; echo; }} >> {self.told}\n'); ph.chmod(0o755); self.more = {'PH_BIN': str(ph), 'PH_NOTES': str(D / 'notes'), 'PH_DIR': str(D), 'PH_ANSWERS': str(D / 'answers.json'), 'PH_ASKS': str(D / 'asks.json'), 'PH_SOCK': f'/tmp/floor-gives-{os.getpid()}.s'}
        (D / 'asks.json').write_text('[]'); self.list([]); self.ph = hand.Ph(pathlib.Path(self.more['PH_SOCK'])); self.ph.then = self.takes
    def list(self, all): self.all = all; f = self.D / 'answers.new'; f.write_text(json.dumps({'phantom': {'does': 'rest', 'since': 1}, 'answers': all})); f.replace(self.D / 'answers.json')
    def takes(self, j):
        if j.get('op') == 'enter' and j.get('id'):   # ph knows of it from then on, and takes each ID once
            self.list([x for x in self.all if x['id'] != j['id']] + [{'id': j['id'], 'pane': 'shop', 'sum': 'x', 'state': 'entered', 'why': '', 'arrived': int(time.time() * 1000), 'since': 0, 'before': 0}]); return {'ok': True, 'text': 'entered'}
        if j.get('op') != 'floor': return
        with open(self.floor, 'a') as f: f.write(j['text'] + '\n')
        self.list([*self.all, {'id': j['id'], 'pane': '', 'sum': 'x', 'state': 'arrived', 'why': '', 'arrived': int(time.time() * 1000), 'since': 0, 'before': 0}]); return {'ok': True, 'text': 'typed'}
    def keys(self, yes=None, each=(), typed=True, id='card'):
        """What the Floor hands to the store after a key, without a screen."""
        e = hand.entry(self.B, id); signs = ''.join({'yes': 'y', 'no': 'n'}.get(k, '-') for k in each or [yes]); tell = f"r{time.time_ns()}.{e['asked_as']}.{int(e['asked'] * 1000)}.{signs}"; text = f'On the Phantom Floor, "{e["title"]}" (shop, entry {id}), the owner says:' + ''.join(f'\n    {"No" if k == "no" else "Yes"}{", " + n if n else ""}' for k, n in zip(each or [yes], e.get('asks') or ['']) if k)
        if typed: self.ph.typed[tell] = text
        with open(self.floor, 'a') as f: f.write(text + '\n')
        return {'comments': [], 'whole': [], 'id': tell, 'tell': tell, 'text': text, 'sent': time.time(), 'asked_as': e['asked_as'], 'yes': yes, 'each': list(each)}
    def send(self, keys, id='card'): return self.run('store', 'send', id, inp=json.dumps(keys))
    def run(self, program, *a, inp=''): return subprocess.run([*(hand.WORK if program == 'work' else hand.STORE), *a], input=inp, capture_output=True, text=True, env={**hand.env(self.B), **self.more, 'BOARD_KEY': '1', 'WORK_BOARD': str(self.B)})
    def sends_without_work(self, keys):
        """The answer is written down, and the program that begins its work is gone at that moment."""
        own = self.D / 'store'; shutil.copy2(hand.STORE[0], own); r = subprocess.Popen([str(own), 'send', 'card'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**hand.env(self.B), **self.more, 'BOARD_KEY': '1', 'WORK_BOARD': str(self.B)}); own.rename(self.D / 'moved'); r.communicate(keys, timeout=30)
    def left(self): return sorted(self.B.glob('.typed/*.untold'))   # the records of keys whose work is not through
    def there(self, *panes): (self.D / 'ls.json').write_text(json.dumps([{'pane': p, 'state': 'idle', 'about': ''} for p in panes]))
    def ok(self, what, good, more=''):
        print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True); self.good &= bool(good)
    def add(self, title, *a, id='card', kind='decision'):
        return hand.store(self.B, 'add', id, '--title', title, '--project', 'shop', '--kind', kind, '--summary', 'The shop has twelve lanterns. A yes costs an hour, a no costs nothing.', '--yes', 'All twelve lanterns are painted blue.', '--no', 'They stay as they are.', *a, inp='Twelve lanterns are there, and the paint too.', **self.more)
    def pieces(self): return [f.read_text() for f in sorted(self.W.glob('???.md'))] if self.W.exists() else []
    def step(self): r = subprocess.run([*hand.WORK, 'ls', '--json'], capture_output=True, text=True, env={**os.environ, **self.more, 'WORK_BOARD': str(self.B)}); return [w['step'] for w in json.loads(r.stdout)]
    def heard(self, who): return [l for l in self.told.read_text().split('\n') if l.startswith(f'tell|{who}|')]
    def short(self): return json.loads((self.B / 'card.json').read_text())['short']
    def play(self, done, *keys, comment=''):
        """The card is opened, a comment is written, and these are the keys after it. Then its message is waited for."""
        h = hand.Hand(self.B, 100, 40, pictures=False, **self.more)
        def until(f, s=20):
            end = time.time() + s
            while not f() and time.time() < end: h.take(100, quiet=100)
            return bool(f())
        h.does('\r'); until(lambda: h.state().get('screen') == 'entry')
        if comment: h.does('\r'); until(lambda: h.state().get('editing') == '1'); h.does(comment); h.does('\r'); until(lambda: h.state().get('drafts') == '1' and h.state().get('editing') == '0'); time.sleep(.7)
        for k in keys: h.does('\x01' + k, 500)
        h.does('\x01\r'); good = until(done); h.take(1000, quiet=1000); h.kill(); return good
    def mine(self, word): return any(word in l for l in self.heard('phantom'))

def refusals(s):
    for what, a in (('without the session', GIVES[2:]), ('without a guess', (*GIVES[:4], '--guess', '0')), ('of no work', (*GIVES[2:4], '--guess', '0'))): r = s.add('Paint the lanterns blue?', *a); s.ok(f'an end {what} is refused', r.returncode == 1 and '--gives PANE' in r.stderr and not (s.B / 'card.json').exists(), r.stderr)
    r = s.add('Paint the lanterns blue?', '--gives', 'nobody', *GIVES[2:]); s.ok('a session that is not there is refused', r.returncode == 1 and 'no session nobody' in r.stderr, r.stderr)
    r = s.add('Paint the lanterns blue?', *GIVES[:2]); s.ok('so is a card that does not say where it ends', r.returncode == 1 and '--ends' in r.stderr, r.stderr); s.ok('and no card is there', not (s.B / 'card.json').exists())
def a_yes(s):
    s.add('Paint the lanterns blue?', *GIVES); c = s.short(); s.ok('a yes makes the piece', s.play(lambda: s.mine('is with painter'), 'y') and len(s.pieces()) == 1, (s.told.read_text(), s.pieces())); page = (s.pieces() or [''])[0]
    s.ok('with the words, the source, the end and its session', all(x in page for x in ('yes: All twelve lanterns are painted blue.', f'source: card {c}', 'ends: all twelve are blue, with a picture', 'session: painter', 'title: Paint the lanterns blue?')), page)
    s.ok('the session gets one message, and the phantom one line', len(s.heard('painter')) == len(s.heard('phantom')) == 1 and page[4:7] in s.heard('painter')[0] and f'card {c}' in s.heard('phantom')[0], s.told.read_text())
    s.told.write_text(''); t = json.loads((s.B / 'card.answer.json').read_text())['told'][-1]; s.send({'comments': [], 'whole': [], 'tell': t['id'], **t, 'asked_as': hand.entry(s.B, 'card')['asked_as'], 'yes': 'yes', 'each': []}); time.sleep(2); s.ok('the same yes once more makes no second one', len(s.pieces()) == 1 and not s.told.read_text(), s.told.read_text())
def a_no(s): s.add('Paint the door green?', *GIVES); s.ok('a no makes nothing', s.play(lambda: 'No:' in s.floor.read_text(), 'n') and not s.pieces() and not s.told.read_text(), s.told.read_text())
def only_a_comment(s): s.add('Paint the small lanterns?', *GIVES); s.ok('only a comment makes nothing', s.play(lambda: 'which ones' in s.floor.read_text(), comment='which ones do you mean') and not s.pieces() and not s.told.read_text(), (s.floor.read_text(), s.told.read_text()))
def with_a_comment(s):
    s.add('Paint the gate red?', *GIVES); s.ok('a yes with a comment goes to the session all the same', s.play(lambda: s.mine('is with painter'), 'y', comment='yes, but only the left wing') and len(s.pieces()) == 1, s.told.read_text()); m = (s.heard('painter') or [''])[0]
    s.ok('the comment stands in the message to the letter, before the rest, and what to do about it', 0 < m.find('"yes, but only the left wing"') < m.find('ask the phantom before you begin') < m.find('It ends when'), m); s.ok('and on the page of the piece', 'only the left wing' in ''.join(s.pieces()), s.pieces())
def a_permission(s): s.add('Put the lamp into the window for all to see?', *GIVES, kind='permission'); s.ok('a permission with a comment waits for the phantom', s.play(lambda: s.mine('it waits for you'), 'y', comment='not the old one') and len(s.pieces()) == 1 and 'session: ' not in s.pieces()[0] and not s.heard('painter') and s.mine('not the old one'), s.told.read_text())
def a_plain_permission(s): s.add('Put the bell into the window too?', *GIVES, kind='permission'); s.ok('and without a comment it does not', s.play(lambda: s.mine('is with painter'), 'y') and len(s.heard('painter')) == 1, s.told.read_text())
def several(s):
    s.add('Which of them shall be cleaned?', *GIVES, '--ask', 'The lamps', '--ask', 'The door', '--ask', 'The bell')
    s.send(s.keys(each=['yes', None, None])); time.sleep(3)   # the work begins by itself, a moment after the answer
    s.ok('while one of several things has no answer nothing begins', 'Yes, The lamps' in s.floor.read_text() and not s.pieces(), s.floor.read_text())
    s.send(s.keys(each=[None, 'no', 'yes'])); [time.sleep(.2) for _ in range(75) if not s.heard('painter')]
    s.ok('then those with a yes are in one piece', len(s.pieces()) == 1 and 'yes: The lamps ... The bell\n' in s.pieces()[0] and len(s.heard('painter')) == 1, (s.pieces(), s.told.read_text()))
def asked_anew(s):
    """The card is asked anew after the yes is written down and before the work has it."""
    s.add('Paint the lanterns blue?', *GIVES); f = s.B / 'card.answer.json'; yes = lambda k: f.write_text(json.dumps({'comments': [], 'whole': [], 'yes': None, 'past': [{'at': 5.5, 'sent': 1798622800.25, 'is': k}]})); on = lambda at: hand.store(s.B, 'goes-on', 'card', at, **s.more)
    yes('yes'); on('1798622800.25'); s.ok('nothing begins, and the phantom hears of it once', not s.pieces() and len(s.heard('phantom')) == 1 and f'card {s.short()} was asked anew' in s.heard('phantom')[0] and not s.heard('painter'), (s.pieces(), s.told.read_text())); s.told.write_text('')
    on('1798622900.5'); yes('no'); on('1798622800.25'); s.ok('and not of one from before, or of a no', not s.told.read_text(), s.told.read_text())
    f.write_text(json.dumps({'comments': [], 'whole': [], 'yes': {'at': 5.5, 'sent': 1798622800.25, 'is': 'yes', 'as': '0' * 16, 'asked': 5}})); on('1798622800.25'); s.ok('nor by a yes to an older text of it, and the phantom hears that', not s.pieces() and len(s.heard('phantom')) == 1 and 'was to an older text' in s.heard('phantom')[0] and not s.heard('painter'), (s.pieces(), s.told.read_text())); s.told.write_text('')
def hangs(s):
    """A session that takes nothing holds up ph work for a minute, and not for longer."""
    p = s.D / 'ph-stand-in'; p.write_text(p.read_text() + f'[ "$1 $2" = "tell painter" ] && {{ echo $$ > {s.D}/hangs; exec sleep 75; }}\nexit 0\n'); s.add('Paint the lanterns blue?', *GIVES); t = time.time(); s.send(s.keys('yes')); took = time.time() - t
    [time.sleep(.2) for _ in range(75) if not (s.D / 'hangs').exists() or not (s.D / 'hangs').read_text().strip()]; pid = int((s.D / 'hangs').read_text()); s.ok('the answer does not wait for it, and the work has no part in the terminal of the Floor', took < 5 and os.getsid(pid) != os.getsid(0), took)
    [time.sleep(.5) for _ in range(140) if not s.heard('phantom')]; s.ok('after a minute the phantom hears that nothing came back', len(s.heard('phantom')) == 1 and 'nothing came back for a minute' in s.heard('phantom')[0] and 55 < time.time() - t < 72, (time.time() - t, s.told.read_text()))
def breaks(s):
    """ph work that is ended from outside, and one that cannot begin."""
    p = s.D / 'ph-stand-in'; was = p.read_text(); p.write_text(was + '[ "$1 $2" = "tell painter" ] && kill -9 $PPID\nexit 0\n'); s.add('Paint the lanterns blue?', *GIVES); s.send(s.keys('yes')); [time.sleep(.2) for _ in range(75) if not s.heard('phantom')]
    s.ok('the phantom hears of a ph work that broke off', len(s.heard('phantom')) == 1 and 'it ended without a word' in s.heard('phantom')[0], s.told.read_text()); p.write_text(was); s.told.write_text('')
    own = s.D / 'store'; shutil.copy2(hand.STORE[0], own); s.add('Paint the door blue?', *GIVES, id='door'); keys = json.dumps(s.keys('yes', id='door'))
    r = subprocess.Popen([str(own), 'send', 'door'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**hand.env(s.B), **s.more, 'BOARD_KEY': '1', 'WORK_BOARD': str(s.B)}); own.rename(s.D / 'moved'); err = r.communicate(keys, timeout=30)[1]
    s.ok('where it cannot begin the Floor says so, and the yes is written down', r.returncode == 1 and 'did not begin' in err and hand.entry(s.B, 'door')['answer']['yes']['sent'], (r.returncode, err))
def half_way(s):
    """Stopped between the card and its answer, as where the Floor is killed or a disk is full. A file that may not change stops it at that very place."""
    import stat; s.add('Paint the lanterns blue?', *GIVES); card, answer = s.B / 'card.json', s.B / 'card.answer.json'; keys = s.keys('yes'); now = lambda: hand.entry(s.B, 'card'); is_ = lambda e: (e['state'], (e['answer']['yes'] or {}).get('sent'))
    def stopped(f): os.chflags(f, stat.UF_IMMUTABLE); r = s.send(keys); os.chflags(f, 0); return r.returncode
    s.ok('where the card cannot be written nothing is', stopped(card) and is_(now()) == ('open', None), now())
    s.run('store', 'save', 'card', inp='{"comments": [], "whole": [], "yes": null, "each": []}'); s.ok('where the answer cannot be written the card is in progress without it', stopped(answer) and is_(now()) == ('progress', None), now())
    r = s.run('store', 'unsent', 'card', inp=json.dumps(keys)); s.ok('the next Floor makes it open again, with the yes as a draft', not r.returncode and is_(now()) == ('open', None) and now()['answer']['yes']['is'] == 'yes', (r.stderr, now())); time.sleep(1); s.ok('and no work has begun by any of it', not s.pieces(), s.pieces())
    r = s.send(keys); [time.sleep(.2) for _ in range(75) if not s.heard('painter')]; s.ok('handed in again it is written down once, and its work begins', not r.returncode and is_(now()) == ('progress', keys['sent']) and len(now()['answer']['told']) == 1 and len(s.pieces()) == 1 and len(s.heard('painter')) == 1, (r.stderr, now(), s.told.read_text()))
def cut_off(s):
    """The Floor ends between the written yes and its work. The next one tells the phantom, as soon as that one can be reached."""
    s.add('Paint the lanterns blue?', *GIVES); keys = json.dumps(s.keys('yes')); s.sends_without_work(keys)
    s.ok('the check itself: the yes is written down and nobody has its work', hand.entry(s.B, 'card')['answer']['yes']['sent'] and not s.pieces() and not s.told.read_text(), s.told.read_text())
    sent = s.B / '.typed/card.sent'; s.ok('where its work cannot begin the next start will know', s.left()); [f.unlink() for f in s.left()]; sent.parent.mkdir(exist_ok=True); sent.write_text(keys)
    p = s.D / 'ph-stand-in'; was = p.read_text(); tried = s.D / 'tried'; p.write_text(was.replace('#!/bin/sh\n', f'#!/bin/sh\n[ "$1" = tell ] && [ ! -e {s.D}/there ] && {{ echo >> {tried}; exit 1; }}\n', 1))
    def start(done): h = hand.Hand(s.B, 100, 40, pictures=False, **s.more); [h.take(100, quiet=100) for _ in range(150) if not done()]; h.kill()
    start(tried.exists); s.ok('while ph has no phantom it is not forgotten', tried.exists() and s.left() and not sent.exists() and not s.told.read_text(), list((s.B / '.typed').iterdir()))
    # A comment that is cut off later takes the place of no answer.
    words = {**json.loads(keys), 'yes': None, 'each': []}; sent.write_text(json.dumps(words)); start(lambda: not sent.exists()); s.ok('words that are cut off later do not hide it', s.left() and json.loads(s.left()[0].read_text())['yes'] == 'yes' and not sent.exists())
    (s.D / 'there').write_text(''); [time.sleep(.2) for _ in range(75) if s.left()]; told = s.heard('phantom')
    s.ok('then the phantom hears it once, also where it rests, and with the card', len(told) == 1 and told[0].startswith('tell|phantom|--wake|') and f'card {s.short()} ' in told[0] and not s.left(), told); s.ok('no work began by a start', not s.pieces(), s.pieces())
    began = time.time(); start(lambda: time.time() > began + 2); s.ok('the next start says nothing more', len(s.heard('phantom')) == 1, s.told.read_text())
    s.run('work', 'card', s.short()); r = s.run('work', 'card', s.short()); s.ok('and what the message names begins the work, and a second time makes no second piece', len(s.pieces()) == 1 and 'already' in r.stderr, (r.stderr, s.pieces()))
def cut_off_at_a_no(s):
    """The last key was a no, and the yes came before it. The card's answers count, and not that key."""
    s.add('Which of them shall be cleaned?', *GIVES, '--ask', 'The lamps', '--ask', 'The door'); s.send(s.keys(each=['yes', None])); s.sends_without_work(json.dumps(s.keys(each=[None, 'no'])))
    s.ok('the check itself: both are answered and nobody has the work', s.left() and not s.pieces() and all((x or {}).get('sent') for x in hand.entry(s.B, 'card')['answer']['each']), s.pieces())
    def start(): h = hand.Hand(s.B, 100, 40, pictures=False, **s.more); [h.take(100, quiet=100) for _ in range(150) if s.left()]; h.kill()
    start(); s.ok('the phantom hears of the yes', len(s.heard('phantom')) == 1, s.told.read_text())
def work_cut_off(s):
    """The Floor is there, and the program that begins the work is killed in the middle, as where the Mac stops. A start meanwhile waits for it."""
    p = s.D / 'ph-stand-in'; was = p.read_text(); pid = s.D / 'pid'
    # Its first word to the painter hangs. What asked for it is ph work, and that one was begun by goes-on.
    p.write_text(was + f'[ "$1 $2" = "tell painter" ] && {{ ps -o ppid= -p $PPID > {pid}.new; echo $PPID $$ >> {pid}.new; mv {pid}.new {pid}; exec sleep 50; }}\nexit 0\n'); s.add('Paint the lanterns blue?', *GIVES); s.send(s.keys('yes')); [time.sleep(.2) for _ in range(75) if not pid.exists()]
    def start(secs, done=lambda: False): h = hand.Hand(s.B, 100, 40, pictures=False, **s.more); end = time.time() + secs; [h.take(100, quiet=100) for _ in range(300) if time.time() < end and not done()]; h.kill()
    start(3); s.ok('while it is at work a start says nothing', s.left() and not s.heard('phantom'), s.told.read_text())
    [os.kill(int(n), signal.SIGKILL) for n in pid.read_text().split()]; p.write_text(was)
    start(15, lambda: not s.left()); s.ok('once it is killed the phantom hears it, once', len(s.heard('phantom')) == 1 and '--wake' in s.heard('phantom')[0] and not s.left(), s.told.read_text())
    s.told.write_text(''); s.add('Paint the door blue?', *GIVES, id='door'); s.send(s.keys('yes', id='door'), 'door'); [time.sleep(.2) for _ in range(75) if not s.heard('phantom')]; time.sleep(.5); s.ok('where the work is through nothing is left behind', not s.left() and len(s.heard('phantom')) == 1, (s.left(), s.told.read_text()))
def two_at_work(s):
    """The card is asked anew and has its next yes while the work by the first one runs. That one is killed, and the second does not hide it."""
    p = s.D / 'ph-stand-in'; was = p.read_text(); pid = s.D / 'pid'
    p.write_text(was + f'[ "$1 $2" = "tell painter" ] && [ ! -e {pid} ] && {{ ps -o ppid= -p $PPID > {pid}.new; echo $PPID $$ >> {pid}.new; mv {pid}.new {pid}; exec sleep 50; }}\nexit 0\n'); s.add('Paint the lanterns blue?', *GIVES); s.send(s.keys('yes')); [time.sleep(.2) for _ in range(75) if not pid.exists()]
    s.add('Paint the lanterns green?', *GIVES); s.send(s.keys('yes')); s.ok('each yes has its own record', len(s.left()) == 2, s.left()); first = s.left()[:1]
    [os.kill(int(n), signal.SIGKILL) for n in pid.read_text().split()]; [time.sleep(.2) for _ in range(100) if len(s.left()) > 1]; s.ok('the second one is through, and the first is not forgotten', s.left() == first, s.left())
    h = hand.Hand(s.B, 100, 40, pictures=False, **s.more); [h.take(100, quiet=100) for _ in range(150) if s.left()]; h.kill(); s.ok('the next start tells of it, once', len([l for l in s.heard('phantom') if 'cut off' in l]) == 1 and not s.left(), s.told.read_text())
def the_next_step(s):
    s.add('The plan for the shop: shall it be built?', *GIVES, '--step', 'Research', kind='review'); s.ok('a yes to the Research begins with the ADRs', s.play(lambda: s.mine('is with painter'), 'y') and s.step() == ['ADRs'] and 'steps: R A V' in s.pieces()[0], s.pieces()); w = s.pieces()[0][4:7]
    hand.store(s.B, 'end', 'card', **s.more); s.told.write_text(''); s.add('The three decisions: like this?', '--work', w, '--step', 'ADRs', id='second', kind='review')
    s.ok('a card of a piece that is there makes no new one, and its next step begins', s.play(lambda: s.mine('painter was told'), 'y') and len(s.pieces()) == 1 and s.step() == ['Verification'], (s.told.read_text(), s.pieces())); s.ok('and the session hears it once', len(s.heard('painter')) == 1 and w in s.heard('painter')[0] and 'Verification' in s.heard('painter')[0], s.told.read_text())
def kept(s):
    s.add('Paint the lanterns blue?', *GIVES); r = s.add('Paint the lanterns blue?', *GIVES[:4]); s.ok('a card that is changed gives its work with the guess that it had', not r.returncode and json.loads((s.B / 'card.json').read_text())['guess'] == 40, r.stderr)
def gone(s): s.add('Hang the lanterns up again?', *GIVES); s.there('phantom'); s.ok('if the session has gone the piece is there under next, and the phantom hears it', s.play(lambda: s.mine('is not there'), 'y') and not s.heard('painter') and 'session: ' not in ''.join(s.pieces()), s.told.read_text())
def plain(s): r = s.add('Is the shop open on Sunday?', '--guess', '40'); s.ok('a guess may stand alone', not r.returncode, r.stderr); s.ok('a card without these words does what it did', s.play(lambda: 'Yes:' in s.floor.read_text(), 'y') and not s.pieces() and not s.told.read_text(), s.told.read_text())
CASES = {f.__name__: f for f in (hangs, a_yes, breaks, half_way, cut_off, cut_off_at_a_no, work_cut_off, two_at_work, the_next_step, with_a_comment, a_permission, only_a_comment, a_no, a_plain_permission, gone, plain, several, asked_anew, refusals, kept)}
if __name__ == '__main__':
    # A process for each, since the state file of a program is named by the process that began it.
    if len(sys.argv) > 1: s = Shop(sys.argv[1]); CASES[sys.argv[1]](s); os.unlink(s.more['PH_SOCK']); sys.exit(not s.good)
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); print((r.stdout + r.stderr[-900:]).strip(), flush=True); return n if r.returncode else None
    with ThreadPoolExecutor(4) as pool: bad = [b for b in pool.map(one, CASES) if b]
    print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

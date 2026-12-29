#!/usr/bin/env python3
"""An answer says how far it is, by what ph says of it: arrived, which number it is, the phantom has it, a session has it. What ph does not take as theirs
comes back to the card with the words, and whatever goes wrong on the way, exactly one arrives. ph is a stand-in that keeps IDs as ph does."""
import base64, json, os, pathlib, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand
PH = '''#!/usr/bin/env python3
import fcntl, hashlib, json, os, sys, time
D = os.path.dirname(os.path.abspath(__file__)); a = sys.argv[1:]; P = D + '/answers.json'
if a[:1] == ['ls']: print('[{"pane":"shop","state":"blocked","needs":"x","message":"x"}]'); sys.exit()
if a[:1] == ['waiting']: print(open(D + '/rows.json').read()); sys.exit()
if a[:1] != ['floor']: sys.exit()
id, text = a[2], sys.stdin.read(); open(D + '/calls', 'a').write(id + chr(10))
if os.path.exists(D + '/hangs'):
    n = int(open(D + '/hangs').read() or 0)
    if n: open(D + '/hangs', 'w').write(str(n - 1))
lock = open(D + '/lock', 'w'); fcntl.flock(lock, fcntl.LOCK_EX); j = json.load(open(P)); s = hashlib.sha256(text.encode()).hexdigest(); had = next((x for x in j['answers'] if x['id'] == id), None)
if os.path.exists(D + '/refuses'): sys.exit('ph: the file cannot be written')
if had and had['sum'] != s: sys.exit('ph: that id stands for another answer')
if not had:
    j['answers'].append({'id': id, 'pane': '', 'sum': s, 'state': 'arrived', 'why': '', 'arrived': int(time.time() * 1000), 'since': 0, 'before': sum(x['state'] == 'arrived' for x in j['answers'])}); open(P + '.n', 'w').write(json.dumps(j)); os.rename(P + '.n', P); open(D + '/got', 'a').write(text)
lock.close()
if os.path.exists(D + '/hangs') and n: time.sleep(30)
print(had['state'] if had else 'typed')
'''
def floor(D):
    """The same over the socket, by the same command: what the Floor itself hands in with an ID."""
    def then(j):
        if j.get('op') != 'floor': return
        r = subprocess.run([str(D / 'ph'), 'floor', '--id', j['id']], input=j['text'], capture_output=True, text=True); return {'ok': True, 'text': r.stdout.strip()} if not r.returncode else {'ok': False, 'err': r.stderr.strip()}
    return then
def case(name):
    D = hand.TMP / f'states-{name}'; shutil.rmtree(D, ignore_errors=True); d = D / 'phantom/board'; d.mkdir(parents=True); bad = []
    (D / 'ph').write_text(PH.replace('\\\\n', '\\n')); (D / 'ph').chmod(0o755); P, got, calls = D / 'answers.json', D / 'got', D / 'calls'; got.write_text(''); calls.write_text('')
    def says(does='rest', *more): P.write_text(json.dumps({'phantom': {'does': does, 'since': 1}, 'answers': list(more)}))
    def change(**k): j = json.loads(P.read_text()); j['answers'][-1].update(k); (D / 'a.new').write_text(json.dumps(j)); (D / 'a.new').replace(P)
    def ok(what, good, more=''):
        print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
        if not good: bad.append(what)
    says(); (D / 'rows.json').write_text(json.dumps([{'n': 1, 'pane': 'docs', 'who': 'docs', 'state': 'blocked', 'message': 'Red or green?', 'kind': 'needs', 'group': 'holds', 'waiting_since': 100.0, 'about': ''}] if name == 'row' else []))
    sock = pathlib.Path(f'/tmp/floor-states-{os.getpid()}.s'); ph = hand.Ph(sock); ph.then = floor(D); (D / 'asks.json').write_text('[]'); more = {'PH_BIN': str(D / 'ph'), 'PH_NOTES': str(D / 'notes'), 'PH_DIR': str(D), 'PH_ANSWERS': str(P), 'PH_ASKS': str(D / 'asks.json'), 'PH_SOCK': str(sock)}
    enter = ('--enter', 'shop', 'yes, hang it', 'no, wait') if name in ('session', 'refused', 'unknown') else ('--yes', 'It is bought.', '--no', 'The place stays empty.')
    if name != 'row': r = hand.store(d, 'add', 'lamp', '--title', 'Which lamp comes next?', '--project', 'shop', '--kind', 'decision', '--summary', 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.', *enter, inp='The shop needs a second lamp.', **more); assert not r.returncode, r.stderr
    title = 'Red or green?' if name == 'row' else 'Which lamp'; h = hand.Hand(d, 73, 40, pictures=False, **more); row = lambda: next((l for l in ((d / '.shown.txt').read_text() if (d / '.shown.txt').exists() else '').split('\n') if title in l and not l.startswith('entry')), ''); until = lambda f, s=20: hand.until(h, f, s)
    until(lambda: row() and h.state().get('id')); h.does('g\r', 700); until(lambda: h.state().get('screen') == 'entry'); entered = lambda: [g[1] for g in ph.got if g[1]['op'] == 'enter' and g[1]['text'] != 'ready']
    def comment(words): h.does('C', 400); h.does(words); h.does('\r', 700)
    if name in ('far', 'row'):
        says('work', {'id': 'other', 'pane': '', 'sum': 'x', 'state': 'arrived', 'why': '', 'arrived': 1, 'since': 1, 'before': 0}); comment('the green one'); h.does('\x01\r', 600); ok('it says which number it is', until(lambda: 'yours is number 2' in row()), row())
        change(before=0); ok('then that the phantom works on something else', until(lambda: 'the phantom works on something else first' in row()), row()); change(state='read'); ok('then that the phantom has it', until(lambda: 'you answered' in row() and 'the phantom has it' in row()), row())
        h.kill(); h = hand.Hand(d, 73, 40, pictures=False, **more); ok('also after a new start', until(lambda: 'the phantom has it' in row()), row()); ok('and exactly one arrived', got.read_text().count('the green one') == 1 and len(set(calls.read_text().split())) == 1, got.read_text())
    if name == 'silent':   # ph takes it and does not say so, twice
        (D / 'hangs').write_text('2'); comment('the green one'); h.does('\x01\r', 600); ok('after three seconds it says that ph has not confirmed', until(lambda: 'ph has not confirmed yet' in row(), 8), row()); ok('it is tried again and arrives', until(lambda: 'it has arrived' in row(), 25), row()); ok('with the same ID, and once', len(calls.read_text().split()) == 3 and len(set(calls.read_text().split())) == 1 and got.read_text().count('the green one') == 1 and not (D / 'notes').exists(), (calls.read_text(), got.read_text()))
    if name == 'proof':   # ph handed it on without proof of a key
        comment('the green one'); h.does('\x01y', 1000); until(lambda: 'it has arrived' in row()); change(state='read', why='without proof that they typed it'); ok('without proof of their key it comes back, and says why', until(lambda: 'not sent, send it again' in row() and 'open' in row()), row())
        h.does('g\r', 900); ok('the words are there', until(lambda: h.state().get('drafts') in ('1', '2')), h.state()); h.does('\x01y', 400) if h.state().get('pick') != 'yes' else None; h.does('\x01\r', 600); ok('and once more they go out with a new ID', until(lambda: 'it has arrived' in row() and len(set(calls.read_text().split())) == 2), (row(), calls.read_text())); ok('with the yes and the words', got.read_text().count('the green one') == 2 and got.read_text().count('Yes: It is bought.') == 2, got.read_text())
    if name == 'full':
        (D / 'refuses').write_text(''); comment('the green one'); h.does('\x01\r', 600); ok('what ph cannot take is not sent, and says so', until(lambda: 'not sent, send it again' in row()), row()); (D / 'refuses').unlink(); h.does('g\r', 900); until(lambda: h.state().get('drafts') == '1'); h.does('\x01\r', 600); ok('o sends it, once', until(lambda: 'it has arrived' in row()) and got.read_text().count('the green one') == 1, (row(), got.read_text()))
    if name == 'late':   # the phantom rests, and does not read it
        h.does('\x01y', 1000); until(lambda: 'it has arrived' in row()); change(why='the phantom is not at work and has not read it'); ok('what nobody reads has no effect yet, and waits for them', until(lambda: 'no effect yet: the phantom is not at work' in row() and 'progress' not in row()), row()); h.settle(2500); ok('and is not sent again', len(set(calls.read_text().split())) == 1 and got.read_text().count('Yes: It is bought.') == 1, got.read_text())
        change(state='read', why=''); ok('once it is read it is in progress again', until(lambda: 'the phantom has it' in row() and 'progress' in row()), row())
    if name in ('session', 'refused', 'unknown'):
        ph.reply = {'ok': True, 'text': 'queued'}; h.does('\x01y', 1000); until(lambda: 'Yes: yes, hang it' in got.read_text()); id = entered()[-1].get('id', ''); ok('an answer for a session has an ID too', id, entered())
        j = json.loads(P.read_text()); j['answers'].append({'id': id, 'pane': 'shop', 'sum': 'y', 'state': 'arrived', 'why': '', 'arrived': 1, 'since': 1, 'before': 0}); (D / 'a.new').write_text(json.dumps(j)); (D / 'a.new').replace(P); ok('it says that the session gets it next', until(lambda: 'shop gets it next' in row()), row())
        if name == 'unknown': change(state='not known', why='ph stopped while it was typed'); ok('what nobody knows waits for them, and says so', until(lambda: 'ph does not know whether shop has it' in row() and 'progress' not in row()), row()); h.settle(2500); ok('and is not sent again', len(entered()) == 1, entered())
        elif name == 'session': change(state='entered'); ok('and that it has it', until(lambda: 'shop has it' in row()), row())
        else: change(state='not entered', why='the session was closed'); ok('one that did not get in comes back', until(lambda: 'not sent, send it again' in row()), row()); h.does('g\r', 900); h.does('\x01y', 400) if h.state().get('pick') != 'yes' else None; h.does('\x01\r', 700); ok('and goes out with a new ID', until(lambda: len(entered()) == 2) and entered()[-1]['id'] != id, entered())
    h.kill(); sock.unlink(missing_ok=True); return bad
def swallowed():
    """Claude Code refused something by itself, and the session went on. The yes comes later, ph does not find it any more, and lets go of the question before it replies."""
    D = hand.TMP / 'states-swallowed'; shutil.rmtree(D, ignore_errors=True); d = D / 'phantom/board'; d.mkdir(parents=True); bad = []
    def ok(what, good, more=''):
        print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
        if not good: bad.append(what)
    sock = pathlib.Path(f'/tmp/floor-states-{os.getpid()}.s'); ph = hand.Ph(sock); asks = D / 'asks.json'; since = int(time.time()) - 2220
    def put(*all): (D / 'q.new').write_text(json.dumps(all)); (D / 'q.new').replace(asks)
    q = {'code': 'w6', 'pane': 'shop', 'name': 'the shop', 'about': 'the lamps', 'folder': '/shop', 'asks': 'Run anyway?', 'text': 'Run anyway? Auto mode blocked it\n│ Claude says: Remember where the oil stands\n│ │ write notes/oil.md', 'since': since, 'kind': 'dialog', 'yes': 'x', 'no': 'd', 'says': 'Remember where the oil stands', 'gone': True}
    put(q); why = 'that action is no longer among the recently blocked ones, to the letter; nothing was pressed'
    h = hand.Hand(d, 73, 40, pictures=False, PH_ASKS=str(asks), PH_SOCK=str(sock)); row = lambda: next((l for l in ((d / '.shown.txt').read_text() if (d / '.shown.txt').exists() else '').split('\n') if 'oil' in l and not l.startswith('entry')), ''); until = lambda f, s=20: hand.until(h, f, s)
    ok('what was refused is not Blocking, and says when', until(lambda: 'open, refused at ' + time.strftime('%H:%M' if time.localtime(since)[:3] == time.localtime()[:3] else '%-d %b %H:%M', time.localtime(since)) in row() and 'the session went on' in row()), row())
    h.to('ask-w6'); h.does('\r', 700); until(lambda: h.state().get('screen') == 'entry'); page = next((d / '.pages').glob('ask*.md')).read_text(); ok('and its page says that nobody needs it any more', 'not needed any more' in page and '`Blocking`' not in page, page)
    ph.reply = {'ok': False, 'err': why}; ph.then = lambda j: (put(), time.sleep(2)) if j.get('op') == 'answer' and j.get('text') == 'yes' else None; h.does('\x01y', 900); ok('a yes that cannot be carried out stays, with the reason', until(lambda: 'your answer did not get in: that action is no longer among' in row()), row())
    time.sleep(4); h.settle(); ok('and is still there after the next reading', 'did not get in' in row(), row()); h.to('ask-w6'); h.does('\r', 900); until(lambda: h.state().get('screen') == 'entry'); ok('on its card too', h.state().get('refused') == '1', h.state()); h.does('\x7f', 900); ok('once it is read it goes', until(lambda: not row()), row())
    q.update(code='w7', failed='Claude Code did not show its list of blocked actions'); ph.then = None; put(q); ok('one that ph keeps with its reason says it too', until(lambda: 'your answer did not get in: Claude Code did not show' in row()), row()); put(); h.settle(1500)
    h.to('ask-w7'); h.does('\r', 900); until(lambda: h.state().get('id', '').startswith('ask-w7')); h.does('\x7f', 900); ok('and goes too once it is read', until(lambda: not row()), row())
    put({**q, 'code': 'x1', 'failed': '', 'gone': False, 'kind': 'held', 'text': 'tool: Bash\nfolder: /shop\ncommand: rm oil.txt', 'asks': 'approve: rm', 'says': 'Take the oil away', 'ends': True}); until(lambda: 'Take the oil away' in (d / '.shown.txt').read_text())
    h.to('ask-x1'); h.does('\r', 700); until(lambda: h.state().get('id', '').startswith('ask-x1')); page = next((d / '.pages').glob('ask-x1*.md')).read_text(); ok('a no that ends the turn says so', 'It ends the whole turn of that session.' in page, page[:600])
    h.does('\x7f', 700); put(); until(lambda: not row()); put({**q, 'code': 'c1', 'agent': 'codex', 'failed': '', 'gone': False, 'cut': True, 'yes': '', 'no': 'Escape', 'text': 'Would you like to run this?\n$ cat oil.txt | long ...', 'says': 'Count the oil', 'ends': True}); ok('one that is cut says who asks', until(lambda: 'Codex asks' in row()), row()); until(lambda: row()); h.to('ask-c1'); h.does('\r', 700); until(lambda: h.state().get('id', '').startswith('ask-c1'))
    n = len(ph.got); h.does('\x01y', 1000); ok('it has no yes here', h.state().get('pick') == 'nothing' and len(ph.got) == n, h.state()); page = next((d / '.pages').glob('ask-c1*.md')).read_text(); ok('and its page says where', 'Codex itself has cut this' in page and 'The yes is in its own tab' in page, page[:900]); ph.reply = {'ok': True, 'text': ''}; h.does('\x01n', 1000); ok('its no goes out', until(lambda: len(ph.got) > n and ph.got[-1][1]['text'] == 'no'), ph.got[n:])
    h.kill(); sock.unlink(missing_ok=True); return bad
def comes(name):
    """A yes to a question of an agent: ph has pressed it, and its row stays until something has come of it. What has not within a minute says so and stays."""
    D = hand.TMP / f'states-{name}'; shutil.rmtree(D, ignore_errors=True); d = D / 'phantom/board'; d.mkdir(parents=True); bad = []
    def ok(what, good, more=''):
        print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
        if not good: bad.append(what)
    sock = pathlib.Path(f'/tmp/floor-states-{os.getpid()}.s'); ph = hand.Ph(sock); asks, P = D / 'asks.json', D / 'answers.json'; since = int(time.time()) - 60; all, have = {}, []
    def put(*q): (D / 'q.new').write_text(json.dumps(q)); (D / 'q.new').replace(asks)
    def write(): (D / 'a.new').write_text(json.dumps({'phantom': {'does': 'rest', 'since': 1}, 'answers': have})); (D / 'a.new').replace(P)
    def change(i, state, why): have[i].update(state=state, why=why); write()
    q = lambda code, pane, says, **k: {'code': code, 'pane': pane, 'name': 'the ' + pane, 'about': 'the lamps', 'folder': '/' + pane, 'asks': 'Run anyway?', 'text': f'Run anyway? Auto mode blocked it\n│ Claude says: {says}\n│ │ make {pane}', 'since': since, 'kind': 'dialog', 'yes': 'C-x o', 'no': 'C-x d', 'says': says, 'gone': False, 'failed': '', **k}
    a, b = q('w6', 'shop', 'Light the lamp'), q('w7', 'attic', 'Sweep the attic'); all.update(w6=a, **({'w7': b} if name == 'two' else {}))
    def then(j):   # as ph does it: the question has no card any more, and the file says that it was pressed
        if j.get('op') != 'answer' or j.get('text') == 'ready' or any(x['id'] == j.get('id') for x in have): return
        all.pop(j['name'], None); put(*all.values())
        if name == 'older': return   # a ph before that writes down what it types for the phantom and for a session, and not what it presses
        have.append({'id': j.get('id', ''), 'pane': {'w6': 'shop', 'w7': 'attic'}[j['name']], 'sum': 'x', 'state': 'pressed', 'why': '', 'arrived': 1, 'since': 1, 'before': 0}); write()
    write(); put(a, b) if name == 'two' else put(a); ph.then = then; ph.reply = {'ok': True, 'text': 'has the yes'}
    h = hand.Hand(d, 73, 40, pictures=False, PH_ASKS=str(asks), PH_ANSWERS=str(P), PH_SOCK=str(sock)); shown = lambda: (d / '.shown.txt').read_text() if (d / '.shown.txt').exists() else ''; row = lambda t='Light the lamp': next((l for l in shown().split('\n') if t in l and not l.startswith('entry')), ''); until = lambda f, s=20: hand.until(h, f, s); sent = lambda: [g[1] for g in ph.got if g[1]['op'] == 'answer' and g[1]['text'] != 'ready']
    def yes():   # such a card is answered only where all of it stands, so it is opened first
        h.does('\r', 500); until(lambda: h.state().get('screen') == 'entry'); h.does('\x01y', 750)
    until(lambda: row() and (name != 'two' or row('Sweep the attic'))); h.does('g', 300); t0 = time.time(); yes()
    if name == 'older':   # the old way: it is answered, and nothing comes back because ph says no more
        ok('it goes out, once', until(lambda: len(sent()) == 1), sent()); ok('a ph that does not say what comes of it leaves the list as ever', until(lambda: not row()), row())
        came = []; hand.until(h, lambda: came.append(row()) if row() else time.time() - t0 > 66, 80); ok('and it is not back after a minute', not came and time.time() - t0 > 66 and len(sent()) == 1, (came[:1], sent()))
    elif name == 'two':   # the second yes within a second, on another card
        t1 = time.time(); h.does('g', 60) if not h.state().get('id', '').startswith('ask-w') else None; yes(); ok('both went out, each with an ID of its own', until(lambda: len(sent()) == 2) and len({x['id'] for x in sent()}) == 2, sent()); print('   the second yes came', round(time.time() - t1, 1), 's after the first')
        ok('both rows say that it is looked at', until(lambda: 'checking that it worked' in row() and 'checking that it worked' in row('Sweep the attic')), shown()); at = {x['pane']: i for i, x in enumerate(have)}
        change(at['shop'], 'done', 'its session goes on'); why = 'the keys were pressed, and the question still stands on its screen'; change(at['attic'], 'not known', why); ok('while its question is not back, nobody says that it is closed', until(lambda: 'not sure your answer arrived: look in its tab' in row('Sweep the attic')), shown()); put({**b, 'failed': why}); ok('one is done', until(lambda: 'shop goes on' in row()), row()); ok('and the other had no effect', until(lambda: 'attic still asks the same after your answer: look in its tab first' in row('Sweep the attic')), shown())
    else:
        ok('it goes out with an ID', until(lambda: len(sent()) == 1 and sent()[0].get('id')), sent()); ok('its row stays, and says that ph looks what comes of it', until(lambda: 'sent to shop, checking that it worked' in row()), shown())
    if name == 'done': change(0, 'done', 'its session goes on'); ok('then what shows that it is done', until(lambda: 'shop goes on' in row()), row()); ok('and a minute after the key it goes', until(lambda: not row(), 75), row())
    if name == 'nothing':
        why = 'the keys were pressed, and the question still stands on its screen'; change(0, 'not known', why); put({**a, 'failed': why}); ok('without effect it is back, with the reason', until(lambda: 'shop still asks the same after your answer: look in its tab first' in row() and 'progress' not in row()), row()); h.settle(3000); ok('and it was not sent again', len(sent()) == 1, sent())
        ok('and nobody is asked to answer again: the same words can be the next question', 'again' not in row() and 'again' not in h.state().get('says', ''), row())
        all['w6'] = a; h.does('g', 200); yes(); ok('another key of theirs is another answer', until(lambda: len(sent()) == 2) and sent()[0]['id'] != sent()[1]['id'], sent())
    if name == 'dumb': ok('and if ph says nothing more, that is said within a minute', until(lambda: 'your answer may have had no effect: ph has not said what came of it' in row(), 75), row()); print('   after', round(time.time() - t0), 's')
    h.kill(); sock.unlink(missing_ok=True); return bad
CASES = ('silent', 'far', 'row', 'proof', 'full', 'session', 'refused', 'late', 'unknown', 'swallowed', 'done', 'nothing', 'dumb', 'older', 'two')
if __name__ == '__main__':
    if len(sys.argv) > 1: sys.exit(bool(swallowed() if sys.argv[1] == 'swallowed' else comes(sys.argv[1]) if sys.argv[1] in ('done', 'nothing', 'dumb', 'older', 'two') else case(sys.argv[1])))
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); print(f'-- {n}\n{(r.stdout + r.stderr[-700:]).strip()}', flush=True); return n if r.returncode else None
    with ThreadPoolExecutor(4) as pool: bad = [b for b in pool.map(one, CASES) if b]
    print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

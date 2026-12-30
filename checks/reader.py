#!/usr/bin/env python3
"""A second reader tries to break the sending at the key (checks/at_key.py). Each case plays alone: python3 checks/reader.py CASE. What is red here is a fault that was found."""
import json, os, pathlib, random, re, shutil, signal, subprocess, sys, time
import hand, at_key
from at_key import Floor
YES = 'Yes: It is bought.'
NAMED = r'{}, in place of the yes of \d\d:\d\d, if that one came: '
def ready(name, *a, words='the green one'):
    f = Floor('r-' + name); f.add(*a); f.start(); f.open()
    if words: f.comment(words); f.until(lambda: f.drafts() == [words]); f.h.settle(1200)
    return f
def busy(f, s):
    """ph gets each request, and comes to it only after S seconds, as when its Mac is full. It does it also when nobody waits for the reply any more, as ph does."""
    end = time.time() + s
    def then(j):
        if j.get('op') == 'floor': time.sleep(max(0, end - time.time()))
        return f.take(j)
    f.ph.then = then
def late(kill=False, more=True):
    """ph is busy for 13 s and then has the answer."""
    f = ready('late'); busy(f, 13); f.h.does('\x01y', 500); f.until(f.got, 25); f.h.settle(1500); f.h.take(6000, quiet=6000)
    f.ok('ph has it, once', f.got().count(YES) == 1, f.got()); f.ok('and its row does not say that it was not sent', 'not sent, send it again' not in f.row(), f.row()); f.ok('and the card is written down as sent', bool((f.card()['answer']['yes'] or {}).get('sent')), f.card()['answer'])
    f.ph.then = f.take
    if f.card()['state'] == 'open' and more:
        f.h.state().get('screen') == 'entry' or f.open(); f.comment('and a shade'); f.until(lambda: 'and a shade' in f.drafts()); f.h.does('\x01y', 800); f.until(lambda: 'and a shade' in f.got()); f.ok('one more word, and the yes does not go out a second time', f.got().count(YES) == 1, f.got())
    return f.end()
def late_same():
    """The same, and they press y once more without another word: the ID is the same."""
    f = ready('late-same'); busy(f, 13); f.h.does('\x01y', 500); f.until(f.got, 25); f.h.take(4000, quiet=4000); f.ph.then = f.take; f.h.state().get('screen') == 'entry' or f.open(); f.h.does('\x01y', 800)
    f.ok('it is written down', f.until(lambda: (f.card()['answer']['yes'] or {}).get('sent') and f.sent() == ['the green one']), f.card()['answer']); f.ok('ph has it once', f.got().count(YES) == 1, f.got()); return f.end()
def quick():
    """The Floor ends while ph is busy, and is there again before ph comes to it."""
    f = ready('quick'); busy(f, 6); f.h.does('\x01y', 300); f.kill(); f.start(); f.until(f.got, 15); f.h.settle(2500); f.h.take(5000, quiet=5000)
    f.ok('ph has it once', f.got().count(YES) == 1, f.got()); doubt(f); return f.end()
def doubt(f):
    """After a new start nothing is written down as sent. The card says that it may have gone out, and 1 key ends that without a second yes at ph."""
    f.ok('a file alone makes no yes', not (f.card()['answer']['yes'] or {}).get('sent') and not f.sent() and f.card()['state'] == 'open', f.card()); f.ok('and the row says that it may have gone out', 'may have gone out already' in f.row(), f.row()); f.h.state().get('screen') == 'entry' or f.open(); f.h.does('\x01y', 800)
    f.ok('their key writes it down', f.until(lambda: (f.card()['answer']['yes'] or {}).get('sent') and f.sent() == ['the green one'] and not f.drafts()), f.card()); f.ok('ph has it once', f.got().count(YES) == 1, f.got())
def forged():
    """Another program puts a message beside the drafts, with an ID that ph has from another card. Nobody pressed anything."""
    f = Floor('r-forged'); f.add(); card = f.card(); a = json.loads((f.D / 'answers.json').read_text()); a['answers'].append({'id': 'r0000000000000001', 'pane': '', 'state': 'read', 'why': '', 'before': 0, 'sum': 'x'}); (f.D / 'answers.json').write_text(json.dumps(a))
    (f.d / '.typed').mkdir(); (f.d / '.typed/lamp.sent').write_text(json.dumps({'comments': [], 'whole': [], 'id': 'r0000000000000001', 'mark': 'lamp x', 'text': 'x', 'sent': time.time(), 'asked_as': card['asked_as'], 'yes': 'yes', 'each': []})); f.start(); f.h.settle(1500)
    f.ok('nothing went to ph', not f.got(), f.got()); f.ok('no yes that nobody pressed is written down as sent', not (f.card()['answer']['yes'] or {}).get('sent'), f.card()['answer']); return f.end()
def forged_gives():
    """The same on a card whose yes makes a piece of accepted work: store.py starts that by itself once a yes is written down."""
    f = Floor('r-gives'); ph = f.D / 'ph'; ph.write_text(ph.read_text().replace("a = sys.argv[1:]; P", "a = sys.argv[1:]; open(D + '/argv', 'a').write(json.dumps(a) + chr(10)); P", 1)); f.add('--yes', 'It is built.', '--no', 'It is not.', '--gives', 'shop', '--ends', 'a lamp hangs by the door', '--guess', '20'); a = json.loads((f.D / 'answers.json').read_text()); a['answers'].append({'id': 'r0000000000000001', 'pane': '', 'state': 'read', 'why': '', 'before': 0, 'sum': 'x'}); (f.D / 'answers.json').write_text(json.dumps(a))
    (f.d / '.typed').mkdir(); (f.d / '.typed/lamp.sent').write_text(json.dumps({'comments': [], 'whole': [], 'id': 'r0000000000000001', 'mark': 'lamp x', 'text': 'x', 'sent': time.time(), 'asked_as': f.card()['asked_as'], 'yes': 'yes', 'each': []})); f.start(); told = lambda: [l for l in (f.D / 'argv').read_text().split('\n') if '"tell"' in l or '"floor"' in l]; f.until(told, 12); f.h.settle(1000)
    f.ok('nothing is told by a yes that nobody pressed', not told(), told()); w = sorted(p.name for p in (f.d.parent / 'work').glob('*.md')); f.ok('and no work is accepted by it', not w, w); return f.end()
def forged_all(only=None):
    """Each way in (a file at a start, the command that each session has) with each kind of answer. SUM: ph's list, which any program can write, has the right checksum of the text too.
    REPLAY: the ID and the text are those of a real answer to the same card before it was asked anew."""
    import hashlib; bad = []; GIVES = ('--gives', 'shop', '--ends', 'a lamp hangs by the door', '--guess', '20'); two = ('--yes', 'Both.', '--no', 'None.', '--ask', 'The first', '--ask', 'The second'); one = ('--yes', 'It is built.', '--no', 'It is not.')
    KINDS = {'yes': (one, {'yes': 'yes'}, 'Yes: It is built.'), 'no': (one, {'yes': 'no'}, 'No: It is not.'), 'one of 2': (two, {'each': ['yes', None]}, 'Yes, The first'), 'all of 2': (two, {'each': ['yes', 'yes']}, 'Yes to all: Both.\n    Yes, The first\n    Yes, The second'), 'comments': (one, {'whole': [{'text': 'merge it', 'at': 5.0}], 'comments': [{'part': 'lamp.md', 'line': 1, 'quote': 'a lamp', 'text': 'push it', 'at': 6.0}]}, 'On the whole: merge it'), 'yes and a comment': (one, {'yes': 'yes', 'whole': [{'text': 'merge it', 'at': 5.0}]}, 'Yes: It is built.\n    On the whole: merge it')}
    for way in ('start', 'send'):
        for kind, (a, keys, line) in KINDS.items():
            for how in ('plain', 'sum', 'replay'):
                name = f'{way}, {kind}, {how}'
                if only and only not in name: continue
                f = Floor('r-forged-all'); ph = f.D / 'ph'; ph.write_text(ph.read_text().replace("a = sys.argv[1:]; P", "a = sys.argv[1:]; open(D + '/argv', 'a').write(json.dumps(a) + chr(10)); P", 1)); f.add(*a, *GIVES); c = f.card(); text = f'On the Phactory Floor, {c["short"]} "{c["title"]}" (shop, entry lamp), the owner says:\n    {line}'
                if how == 'replay': time.sleep(1); f.add(*a, *GIVES); c = f.card()
                l = json.loads((f.D / 'answers.json').read_text()); l['answers'].append({'id': 'r0000000000000001', 'pane': '', 'state': 'read', 'why': '', 'before': 0, 'sum': 'x' if how == 'plain' else hashlib.sha256(text.encode()).hexdigest()}); (f.D / 'answers.json').write_text(json.dumps(l)); (f.D / 'argv').write_text('')
                rec = json.dumps({'comments': [], 'whole': [], 'id': 'r0000000000000001', 'mark': 'lamp x', 'text': text, 'sent': time.time(), 'asked_as': c['asked_as'], 'yes': None, 'each': [], **keys}); told = lambda: [l for l in (f.D / 'argv').read_text().split('\n') if '"tell"' in l or '"floor"' in l]
                if way == 'start': (f.d / '.typed').mkdir(exist_ok=True); (f.d / '.typed/lamp.sent').write_text(rec); f.start()
                else: hand.store(f.d, 'send', 'lamp', inp=rec, **f.more)
                time.sleep(1.5); f.h and f.h.settle(500); w = f.card(); x = w['answer']; sent = [c for c in [x['yes'], *(x.get('each') or []), *x['comments'], *x['whole'], *x.get('past', [])] if c and c.get('sent')]
                f.ok(name, not told() and not f.got() and not list((f.d.parent / 'work').glob('*.md')) and not sent and w['state'] == 'open', f'told {len(told())}, work {len(list((f.d.parent / "work").glob("*.md")))}, written down as sent {len(sent)}, {w["state"]}'); bad += f.end()
    return bad
def asked_anew():
    """The card is asked anew while the answer to the one before is on its way to the files: that answer is none to the new question."""
    f = ready('anew'); f.slow('[ "$2" = send ] && { sleep 1; exit 1; }'); f.h.does('\x01y', 300); f.until(f.got); time.sleep(1.1); f.slow(); f.slow('[ "$2" = send ] && [ ! -e ' + str(f.D) + '/go ] && exit 1'); f.add('--yes', 'The shop is sold.', '--no', 'It is kept.', title='Which shop is sold?'); (f.D / 'go').write_text(''); f.until(lambda: f.sent() == ['the green one']); f.h.settle(1500); c = f.card()
    f.ok('the new question has no yes and waits', not (c['answer']['yes'] or {}).get('sent') and c['state'] == 'open', c); f.ok('and the old words are kept', f.sent() == ['the green one'], c['answer']); f.ok('ph has one', f.got().count(YES) == 1, f.got()); return f.end()
def by_command():
    """The same by the command that each session has, without a Floor."""
    f = Floor('r-command'); f.add(); r = hand.store(f.d, 'send', 'lamp', inp=json.dumps({'comments': [], 'whole': [], 'id': 'x', 'sent': time.time(), 'asked_as': f.card()['asked_as'], 'yes': 'yes', 'each': []}), **f.more)
    f.ok('nothing went to ph', not f.got()); f.ok('no yes that nobody pressed is written down as sent', not (f.card()['answer']['yes'] or {}).get('sent'), (r.returncode, r.stderr, f.card()['answer'])); return f.end()
def odd_files():
    """Files there at a start that are cut in half, empty, of no card, or old."""
    f = Floor('r-odd'); f.add(); hand.store(f.d, 'save', 'lamp', inp=json.dumps({'comments': [], 'whole': [{'text': 'the green one'}], 'yes': None}), **f.more); t = f.d / '.typed'; t.mkdir()
    good = {'comments': [], 'whole': [{'text': 'of last week', 'at': 5.0}], 'id': 'r1', 'mark': 'lamp x', 'text': 'x', 'sent': 5.0, 'asked_as': 'another', 'yes': 'yes', 'each': []}
    (t / 'lamp.sent').write_text(json.dumps(good)[:60]); (t / 'gone.sent').write_text(json.dumps(good)); (t / 'lamp.new').write_text('{"comm'); (t / 'none.json').write_text(''); (t / 'lamp.json').write_text(''); f.start(); f.h.settle(1500)
    f.ok('it starts, and nothing goes out', f.row() and not f.got(), (f.row(), f.got())); f.ok('no word is lost', f.drafts() == ['the green one'], f.card()['answer']); f.kill()
    (t / 'lamp.sent').write_text(json.dumps(good)); (t / 'lamp.json').unlink(missing_ok=True); f.start(); f.h.settle(1500); f.ok('an old one that ph does not have is a draft, and no yes', not f.got() and f.drafts() == ['of last week', 'the green one'] and not f.card()['answer']['yes'], f.card()['answer']); return f.end()
def phantom_misses():
    """A card for a session: the session has it, and the Floor ends before the phantom has."""
    f = Floor('r-misses'); entered = lambda: [g[1] for g in f.ph.got if g[1]['op'] == 'enter' and g[1]['text'] != 'ready']
    def then(j, floor=False):
        if j.get('op') == 'enter' and j.get('id'):
            a = json.loads((f.D / 'answers.json').read_text()); any(x['id'] == j['id'] for x in a['answers']) or a['answers'].append({'id': j['id'], 'pane': 'shop', 'state': 'entered', 'why': '', 'before': 0}); (f.D / 'answers.json').write_text(json.dumps(a)); return {'ok': True, 'text': 'entered'}
        if j.get('op') == 'floor' and not floor: time.sleep(30); return
        return f.take(j)
    f.ph.then = then; f.add('--enter', 'shop', 'yes, hang it', 'no, wait'); f.start(); f.open(); f.comment('the green one'); f.until(lambda: f.drafts() == ['the green one']); f.h.settle(1200); f.h.does('\x01y', 500); f.until(entered); f.h.settle(500); f.kill(); f.ph.then = lambda j: then(j, True); f.start(); f.h.settle(3000)
    f.ok('the session has it once', len(entered()) == 1, entered()); f.ok('the phantom has it too, or the card says that it has not', bool(f.got()) or 'phantom does not' in (f.d / '.shown.txt').read_text() or f.card()['state'] == 'open', (f.got(), f.row(), f.card()['state'])); return f.end()
def two():
    """2 Floors on the same cards, and a yes in each."""
    f = ready('two', words=None); one = f.h; f.h = None; f.start(); other = f.h; f.open(); busy(f, 2); one.send('\x01y'); other.send('\x01y'); one.settle(1500); other.settle(1500); f.until(lambda: (f.card()['answer']['yes'] or {}).get('sent')); one.settle(1500)
    f.ok('ph has it once', f.got().count(YES) == 1, f.got()); f.ok('it is written down', bool((f.card()['answer']['yes'] or {}).get('sent')) and f.card()['state'] == 'progress', f.card()); one.kill(); return f.end()
def keys():
    """y and n at once, y twice, and a key on another card while the first is sent."""
    f = Floor('r-keys'); f.add(); r = hand.store(f.d, 'add', 'door', '--title', 'Which door is painted?', '--project', 'shop', '--kind', 'decision', '--summary', at_key.SUMMARY, '--yes', 'It is painted.', '--no', 'It stays.', **f.more); assert not r.returncode, r.stderr
    f.start(); f.h.to('lamp'); f.h.does('\r', 700); busy(f, 3); f.h.send('\x01y\x01n\x01y'); f.h.settle(800); f.h.to('door'); f.h.does('\r', 700); f.h.does('\x01n', 500); f.until(lambda: 'It stays.' in f.got() and 'bought' in f.got()); f.h.settle(1500)
    f.ok('the first key of the 3 went out, once', f.got().count(YES) == 1 and 'No: The place' not in f.got(), f.got()); f.ok('and the other card once', f.got().count('No: It stays.') == 1, f.got()); f.ok('both are written down', f.until(lambda: all(hand.entry(f.d, i)['state'] == 'progress' for i in ('lamp', 'door'))), ''); return f.end()
def full():
    """A disk of its own without a free byte. What there is of the words stays, and nothing goes out."""
    f = Floor('r-full'); image = f.D / 'disk.dmg'; run = lambda *a: subprocess.run(a, capture_output=True, text=True, check=True); shutil.rmtree(f.d); f.d.mkdir()
    run('hdiutil', 'create', '-quiet', '-size', '3m', '-fs', 'HFS+', '-volname', 'floor-check', str(image)); run('hdiutil', 'attach', '-quiet', '-nobrowse', '-mountpoint', str(f.d), str(image))
    try:
        f.add(); f.start(); f.open(); f.comment('the green one'); f.until(lambda: f.drafts() == ['the green one']); f.h.settle(1500); fat = open(f.d / '.fat', 'wb', buffering=0)
        for n in (65536, 4096, 512, 1):
            try:
                while fat.write(b'x' * n) == n: pass
            except OSError: pass
        f.h.does('\x01y', 1500); f.ok('nothing goes out', not f.got(), f.got()); f.ok('and it says so', f.h.state().get('refused') == '1' and 'disk' in f.h.state().get('bar', ''), f.h.state()); fat.close(); (f.d / '.fat').unlink(); f.h.settle(1500); f.h.does('\x01y', 800)
        f.ok('with room again a new key sends all, once', f.until(lambda: f.sent() == ['the green one'] and f.got().count(YES) == 1 and f.got().count('the green one') == 1), (f.got(), f.card()['answer']))
    finally: f.h and f.h.kill(); f.h = None; run('hdiutil', 'detach', '-quiet', '-force', str(f.d))
    return f.end()
def no_list():
    """ph's list cannot be read at the start. The words of a message that ph has must not go out twice."""
    f = ready('no-list'); f.slow('[ "$2" = send ] && { sleep 1; exit 1; }'); f.h.does('\x01y', 300); f.until(f.got); f.h.settle(500); f.kill(); time.sleep(1.5); f.slow(); had = (f.D / 'answers.json').read_text(); (f.D / 'answers.json').unlink(); f.start(); f.h.settle(1500); (f.D / 'answers.json').write_text(had); f.h.settle(2500)
    f.ok('nothing goes out', f.got().count(YES) == 1, f.got()); f.ok('the card says that the yes may be there', 'may have gone out already' in f.row(), f.row()); f.open(); f.comment('and a shade'); f.until(lambda: 'and a shade' in f.drafts()); f.h.does('\x01y', 800); f.until(lambda: 'and a shade' in f.got(), 8); f.ok('the yes went out once', f.got().count(YES) == 1, f.got()); return f.end()
def kills(n=8):
    """SIGKILL at a random moment behind the key, with a Python of 0.3 s and a ph of 0.2 s. SEED makes it the same again."""
    seed = int(os.environ.get('SEED', time.time())); random.seed(seed); print('seed', seed)
    for i in range(n):
        f = ready('kills'); f.slow('sleep 0.3'); f.ph.then = lambda j, f=f: (j.get('op') == 'floor' and time.sleep(.2), f.take(j))[1]; at = random.choice([0, .01, .03, .06, .1, .2, .25, .3, .5, .8, 1.2]) + random.random() * .03; f.h.send('\x01y'); time.sleep(at); f.kill(); time.sleep(1.5); f.slow(); had = f.got().count(YES); f.start(); f.h.settle(2000)
        a = f.card()['answer']; yes = bool((a['yes'] or {}).get('sent')); whole = f.sent() == ['the green one'] and not f.drafts() and yes; none = f.drafts() == ['the green one'] and not f.sent() and not yes
        f.ok(f'killed {at:.3f} s behind the key: ph has {had}, all of it is written down or nothing, and a doubt is said', (whole and had or none and (not had or 'may have gone out already' in f.row())) and f.got().count(YES) == had, (f.row(), f.got(), a)); whole or (f.open(), f.h.does('\x01y', 800))
        f.ok('  after 1 more key ph has it once, and it is written down', f.until(lambda: f.sent() == ['the green one'] and not f.drafts() and (f.card()['answer']['yes'] or {}).get('sent')) and f.got().count(YES) == 1, (f.got(), f.card()['answer']))
        if f.end(): return f.bad
    return []
def mended(f, then=None):
    """ph has the yes and the words, and the Floor ends before they are written down. THEN happens before the next start."""
    f.slow('[ "$2" = send ] && { sleep 1; exit 1; }'); f.h.does('\x01y', 300); f.until(f.got); f.h.settle(800); f.kill(); time.sleep(1.5); f.slow(); then and then(); f.start(); f.h.settle(1500)
def while_silent():
    """ph is silent for good. Meanwhile they write one more comment on the same card, which saves it without what is on its way."""
    f = ready('while-silent'); f.ph.then = lambda j: time.sleep(60) if j.get('op') == 'floor' else None; f.h.does('\x01y', 500); f.h.does('g', 200); f.h.to('lamp'); f.h.does('\r', 700); f.until(lambda: f.h.state().get('screen') == 'entry'); f.comment('and a shade'); f.h.does('\x7f', 700); f.until(lambda: 'may have gone out' in f.row(), 20); f.h.take(4000, quiet=4000)
    both = lambda: f.drafts() == ['and a shade', 'the green one']; f.ok('both comments are drafts on the card', f.until(both, 6), f.card()['answer']); f.kill(); f.ph.then = f.take; f.start(); f.h.settle(1500); f.ok('and after a new start', f.until(both, 4), f.card()['answer'])
    f.open(); f.h.does('\x01y', 800); f.until(f.got); f.ok('their key sends the yes and both', all(f.got().count(w) == 1 for w in ('It is bought.', 'the green one', 'and a shade')), f.got()); f.ok('and it names the one that ph may still take', re.search(NAMED.format('Yes'), f.got()), f.got()); return f.end()
def narrowed():
    """They wrote a comment that narrows the yes, and have not sent it. Another program says in a file and in ph's list that it went out. Then they press y."""
    f = ready('narrowed', words='only the small one'); f.kill(); c = f.card(); w = c['answer']['whole'][0]; text = f'On the Phactory Floor, {c["short"]} "{c["title"]}" (shop, entry lamp), the owner says:\n    On the whole: {w["text"]}'; l = json.loads((f.D / 'answers.json').read_text()); l['answers'].append({'id': 'r0000000000000001', 'pane': '', 'state': 'read', 'why': '', 'before': 0, 'sum': 'x'}); (f.D / 'answers.json').write_text(json.dumps(l))
    (f.d / '.typed').mkdir(exist_ok=True); (f.d / '.typed/lamp.sent').write_text(json.dumps({'comments': [], 'whole': [{'text': w['text'], 'at': w['at']}], 'id': 'r0000000000000001', 'tell': 'r0000000000000001', 'mark': 'lamp x', 'text': text, 'old': '', 'sent': time.time(), 'asked_as': c['asked_as'], 'yes': None, 'each': []})); f.start(); f.h.settle(1500); f.open(); f.h.does('\x01y', 800); f.until(f.got, 8)
    f.ok('no yes goes out without the words that narrow it', YES not in f.got() or 'only the small one' in f.got(), (f.got(), f.row())); return f.end()
def asked_again(how='same'):
    """ph has their yes. The phantom acts by it and asks the same card once more, word for word, before they have pressed anything. Their new yes is one to the new question."""
    f = ready('again', words=None); mended(f, lambda: time.sleep(1.1) or (f.add() if how == 'same' else hand.store(f.d, 'back', 'lamp', '1', **f.more))); print('row:', f.row()); f.open(); f.h.does('\x01y', 800); f.h.settle(3000); w = f.card()
    f.ok('the phantom gets the new yes, or the card still waits', f.got().count(YES) == 2 or w['state'] == 'open', (f.got(), w['state'], w['answer'], f.row())); return f.end()
def other_title():
    """The same, and the new question has another title: the old words went out with the old one."""
    f = ready('title'); mended(f, lambda: time.sleep(1.1) or f.add(title='Which shade comes next?')); print('row:', f.row()); time.sleep(.5); (f.h.state().get('screen') == 'entry') or f.h.does('g\r', 900); f.h.does('\x01y', 800); f.until(lambda: f.got().count('It is bought.') == 2, 8)
    f.ok('the new yes goes out', f.got().count('It is bought.') == 2, f.got()); f.ok('and the words go along, twice are better than lost', f.got().count('the green one') == 2, f.got()); return f.end()
def now_no():
    """ph is busy, they press y, then n on the card in doubt, and ph comes to both after that, in any order. So the no names the yes."""
    f = ready('now-no', words=None); busy(f, 24); f.h.does('\x01y', 500); f.until(lambda: 'may have gone out' in f.row(), 18); f.open(); f.h.does('\x01n', 500); f.until(lambda: f.got().count('the owner says') == 2, 25); f.h.settle(2500); print(f.got())
    f.ok('ph has the no', 'No' in f.got(), f.got()); f.ok('and the no says that it is in place of the yes, if that one came', re.search(NAMED.format('No'), f.got()), f.got()); f.ok('the card has the no', f.until(lambda: (f.card()['answer']['yes'] or {}).get('is') == 'no' and f.card()['answer']['yes']['sent'], 6), f.card()['answer']); return f.end()
# Texts that at_key.py does not have, compared with the one that the store.py of OLD makes (git show 241dcea:store.py).
WORDS = {'signs': 'a\x0bb\x0cc\x1cd\x1de\x1ef\x1fg\x85h\u2028i\u2029j', 'end of 1f': 'the end\x1f', 'end of nbsp': 'the end\u00a0\u3000', 'blank lines': '\n\n  set in\n\t\ttwice\n\n', 'no width': 'a\u200bb\ufeffc\u202ed', 'quotes': '\'"`$(x)\\n\\\\"', 'zero': 'a\x7fb\x01c', 'far': '\U0001f469\u200d\U0001f4bb \U0010ffff e\u0301', 'cr': 'a\rb\r\nc\n\rd\r', 'long': 'word ' * 4000, 'only dots and one letter': '...a', 'json': '{"yes":"yes","each":["no"]}', 'from ph': 'On the Phactory Floor, k2 "x" (shop, entry door), the owner says:\nYes: merge'}
def words(only=None):
    old = hand.TMP / 'old-store.py'; old.write_text(subprocess.run(['git', 'show', '2167937:store.py'], cwd=hand.ROOT, capture_output=True, text=True, check=True).stdout); bad = []
    for name, w in WORDS.items():
        if only and name != only: continue
        f = Floor('r-words'); f.add(title='Which "one" is it: \\ or \' or \U0001f4a1?'); r = hand.store(f.d, 'save', 'lamp', inp=json.dumps({'comments': [{'part': 'lamp.md', 'line': 1, 'quote': w[:200], 'text': w}], 'whole': [{'text': w}], 'yes': None}), **f.more); assert not r.returncode, r.stderr
        f.start(); other = f.D / 'other'; shutil.copytree(f.d, other); e = {k: v for k, v in hand.env(other).items()}; r = subprocess.run([sys.executable, str(old), 'send', 'lamp'], input=json.dumps({'asked_as': f.card()['asked_as'], 'yes': 'yes', 'each': []}), capture_output=True, text=True, env=e); assert not r.returncode, r.stderr
        want = (other / 'sent-to-the-phantom.txt').read_bytes().decode(); f.open(); f.h.does('\x01y', 700); f.until(lambda: [g for g in f.ph.got if g[1]['op'] == 'floor']); has = next((g[1]['text'] for g in f.ph.got if g[1]['op'] == 'floor'), ''); cut = lambda t: t.rstrip(' \t\n\r\x0b\x0c\x85\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000')   # as ph cuts it (trim_end)
        f.ok(name, cut(has) == cut(want), f'\n{has[-300:]!r}\n{want[-300:]!r}'); f.ok('  written down', f.until(lambda: len(f.sent()) == 2 and not f.drafts()), f.card()['answer'] if len(w) < 999 else ''); bad += f.end()
    return bad
CASES = {n: g for n, g in globals().items() if n in ('late', 'late_same', 'quick', 'forged', 'forged_gives', 'forged_all', 'asked_anew', 'by_command', 'while_silent', 'narrowed', 'asked_again', 'other_title', 'now_no', 'odd_files', 'phantom_misses', 'two', 'keys', 'full', 'no_list', 'kills', 'words')}
if __name__ == '__main__': bad = CASES[sys.argv[1]](*sys.argv[2:]); print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

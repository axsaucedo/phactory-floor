#!/usr/bin/env python3
"""Each card is a question: y and n send an answer at once, in the list, in the card, on each of its pages and on a page behind a link, and so do the arrows with
Enter, and a click. It is plain what was sent. A card that asks for several things takes one answer for all, or one for each.
answers.py [FOLDER]: a copy of a real floor, where only the first is done, in every card of it."""
import base64, json, os, pathlib, shutil, sys, time
from multiprocessing import get_context
import hand
UP, DOWN, RIGHT, LEFT = '\x1b[A', '\x1b[B', '\x1b[C', '\x1b[D'
def answer(d, id):
    f = d / f'{id}.answer.json'
    while True:
        try: return json.loads(f.read_text()) if f.exists() else {}
        except ValueError: time.sleep(.02)   # it is being written
def said(d, id): return (lambda y: y and (y['is'], bool(y['sent'])))(answer(d, id).get('yes'))
def each(d): return [x and (x['is'], bool(x['sent'])) for x in answer(d, 'three').get('each', [])]
def soon(f, want, h=None):
    end = time.time() + 15   # ph is asked every 4 s, and a busy Mac takes its time
    while f() != want and time.time() < end: time.sleep(.05); h and h.settle(50)
    return f() == want
def walk(h, id): h.to(id, whole=True)
def cards(a):
    """In every n-th card of a floor: a y or an n, none of it in the list, then at its top, on each part, and on a page that a link leads to. Each time the card waits anew."""
    folder, n, of = a; d = hand.TMP / 'answers' / f'all{n}' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.parent.mkdir(parents=True); shutil.copytree(folder, d)
    (d / '.wide').write_text('0123'); (d / '.view').write_text('cards'); ids = [e['id'] for e in hand.entries(d) if e['state'] == 'open']; out = []; h = hand.Hand(d, 65, 47); turn = 0
    for i, id in enumerate(ids):
        if i % of != n: continue
        e = hand.entry(d, id); bad = []; card = (d / f'{id}.json').read_bytes(); away = False
        for p in ['list', *range(len(e['parts'])), 'link']:
            if h.state().get('screen') != 'overview': h.does('\x7f', 500)
            if h.state().get('screen') != 'overview': h.does('\x7f', 500)
            (d / f'{id}.answer.json').unlink(missing_ok=True); (d / f'{id}.json').write_bytes(card); os.utime(d / f'{id}.json')
            hand.until(h, lambda: any(f"#{e['short']}" in l or e['title'][:30] in l and 'progress' not in l for l in (d / '.shown.txt').read_text().split('\n')), 9); h.settle(900); walk(h, id)
            if h.state().get('id') != id: bad.append(f'not on it but on {h.state().get("id")}'); continue
            if p == 'list': h.does('yn', 300); bad += ['a key answered in the list'] if said(d, id) or any(each(d)) else []
            h.does('\r', 700)
            if p == 'link':
                h.does('gg' + DOWN + '\r', 500); away = h.state().get('home') == '0'
                if not away: h.does('\x1b', 300); continue   # with no link there, Enter began a comment
            elif p != 'list' and p: h.does('/%d of %d: \r' % (p + 1, len(e['parts'])), 150); h.does('jj', 100)
            k, want = ('yn'[turn % 2], ('yes', 'no')[turn % 2]); turn += 1; h.does('\x01' + k, 300)
            if not soon(lambda: said(d, id) if not e.get('asks') else (lambda x: x and x[0])(each(d)), (want, True), h): bad.append(f'{p}: {k} gives {said(d, id)}')
        out.append((f'{id}: none in the list, y and n on {len(e["parts"])} parts{", and behind a link" if away else ""}', not bad, bad))
    h.kill(); return out
def floor(name):
    d = hand.TMP / 'answers' / name / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); q = d.parent / 'lamps.md'; q.write_text('# Lamps\n\nA red one and [a green one](end.md).\n' + '\nMore of it.\n' * 60); (d.parent / 'end.md').write_text('# The green one\n\nIt is green.\n')
    S = 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.'
    def add(id, *a): r = hand.store(d, 'add', id, '--project', 'shop', '--title', f'What becomes of the {id}?', '--kind', 'permission', '--summary', S, *a, inp='The shop needs one more lamp, and [three are there](' + str(q) + ').'); assert not r.returncode, r.stderr
    add('lamp', '--yes', 'The red one is bought.', '--no', 'The place stays empty.', '--file', f'Lamps={q}'); add('three', '--yes', 'All three go out.', '--no', 'All three stay here.', '--ask', 'The shop opens', '--ask', 'The page is pushed', '--ask', 'The sign is hung')
    return d
def by_hand(name):
    def anew(id):   # the same card waits again, without an answer
        e = json.loads((d / f'{id}.json').read_text()); (d / f'{id}.answer.json').unlink(missing_ok=True); (d / f'{id}.json').write_text(json.dumps({**e, 'state': 'open'})); h.does('\x7f', 500) if h.state().get('screen') == 'entry' else None; hand.until(h, lambda: any(f'becomes of the {id}?' in l and 'in progress' not in l for l in (d / '.shown.txt').read_text().split('\n'))); h.settle(1800); walk(h, id)
    d = floor(name); out = []; ok = lambda what, good, more='': out.append((what, bool(good), more)); note = lambda: (d / 'sent-to-the-phantom.txt').read_text() if (d / 'sent-to-the-phantom.txt').exists() else ''
    if name == 'waits':
        rows, went, ls = d.parent / 'rows.json', d.parent / 'went', d.parent / 'ls.json'; ls.write_text('[]'); ph = d.parent / 'ph'; ph.write_text(f'#!/bin/sh\n[ "$1" = waiting ] && cat {rows}; [ "$1" = ls ] && cat {ls}; [ "$1" = focus ] && echo "$2" >> {went}; exit 0\n'); ph.chmod(0o755)
        W = lambda n, pane, state, message, kind='phantom', group='holds': {'n': n, 'pane': pane, 'who': pane or 'closed', 'state': state, 'message': message, 'kind': kind, 'group': group, 'waiting_since': time.time() - 60 * n}
        for id, pane in (('lamp', 'shop'), ('three', 'cart')): e = json.loads((d / f'{id}.json').read_text()); e['pane'] = pane; (d / f'{id}.json').write_text(json.dumps(e))
        all = [W(1, 'docs', 'blocked', 'Which sign?', 'needs'), W(2, 'docs', 'blocked', 'Is the old "sign" to go?\nIt hangs askew.'), W(3, 'busy', 'working', 'later'), W(4, '', 'gone', 'trust this folder', 'permission'), W(5, 'shop', 'idle', 'the lamp?'), W(6, 'cart', 'blocked', 'may it run?', 'permission'), W(7, 'look', 'idle', 'a page', '', 'read'), W(8, 'new', 'none', 'trust this folder', 'permission'), W(9, 'page', 'idle', 'read tasks/new.md', 'page')]
        rows.write_text(json.dumps(all)); waits = lambda: {e['go']: e['title'] for e in hand.entries(d) if e.get('go')}
        h = hand.Hand(d, 65, 47, PH_NOTES=str(d / 'sent-to-the-phantom.txt'), PH_BIN=str(ph)); want = {'docs': 'Is the old "sign" to go? It hangs askew.', 'cart': 'may it run?', 'new': 'trust this folder'}
        ok('what stands still is there by itself: once each, none that works or is closed, and none whose question has a card', soon(waits, want, h), waits())
        shown = lambda: (d / '.shown.txt').read_text(); there = lambda: all[1]['message'].split('\n')[0] in shown() and shown().count('Top 5 blocking, Waits for you') == 2; hand.until(h, there, 15); h.settle()
        words = (d / '.shown.txt').read_text(); ok('a dialog is Blocking, and a question that a session asks is Open', all[1]['message'].split('\n')[0] in words and words.count('Top 5 blocking, Waits for you') == 2 and words.count('Top 5 open, Waits for you') == 1, words)
        h.does('g')
        for _ in range(9):
            if h.state().get('id') != 'wait-docs': h.does('j')
        if len(sys.argv) > 2: h.shot(sys.argv[2] + '-list.png')
        h.does('\r', 500); ok('Enter opens its card and goes to no tab', h.state().get('id') == 'wait-docs' and not went.exists(), h.state())
        if len(sys.argv) > 2: h.shot(sys.argv[2] + '-wait.png')
        h.does('\x01y', 200); h.does('\x01\r', 300); ok('without a ph that can enter it nothing is sent, and it says so', h.state().get('refused') == '1' and h.state().get('pick') == 'yes' and not note(), h.state()); h.does('t', 300); ok('t goes to its tab', soon(lambda: went.exists() and went.read_text().split() == ['docs'], True), h.state()); h.does('\x7f', 300); ok('Backspace leads back', h.state().get('screen') == 'overview', h.state())
        all[0]['state'] = all[1]['state'] = 'working'; rows.write_text(json.dumps(all)); t = time.time(); gone = lambda: 'docs' in waits(); end = time.time() + 20
        while gone() and time.time() < end: h.settle(200)
        ok(f'it goes when the session goes on, after {time.time() - t:.0f} s', not gone(), waits()); ok('and from the screen', soon(lambda: 'askew' in (d / '.shown.txt').read_text(), False, h)); h.kill(); return out
    if name == 'session':   # an answer is for the session that was there when its card or row came, and ph refuses it for another one
        ls, rows, f, reads = (d.parent / n for n in ('ls.json', 'rows.json', 'asks.json', 'reads')); ph = d.parent / 'ph'; ph.write_text(f'#!/bin/sh\n[ "$1" = waiting ] && cat {rows}; [ "$1" = ls ] && cat {ls} && echo >> {reads}; exit 0\n'); ph.chmod(0o755)
        now = {'shop': 'shop-1', 'docs': 'docs-1', 'quiet': None, 'attic': 'attic-1'}; shown = lambda: (d / '.shown.txt').read_text() if (d / '.shown.txt').exists() else ''; T = 'The sign is ready, and it hangs outside for all to see.'
        def put(p, x): t = p.with_suffix('.new'); t.write_text(json.dumps(x)); t.replace(p)
        panes = lambda: put(ls, [{'pane': p, 'state': 'blocked', 'needs': 'a word', 'session': s} for p, s in now.items()])
        def sees(since=60):   # what ph says now, and the floor has read it
            put(rows, [{'n': 1, 'pane': 'docs', 'who': 'docs', 'state': 'blocked', 'message': 'Is the old sign to go?', 'kind': 'needs', 'group': 'holds', 'waiting_since': int(t0) - since}]); panes()
            n = len(reads.read_text()) if reads.exists() else 0; hand.until(h, lambda: reads.exists() and len(reads.read_text()) > n + 1); h.settle(1500)
        def card(id, pane, title): r = hand.store(d, 'add', id, '--project', 'shop', '--title', title, '--kind', 'permission', '--summary', 'The shop puts out its sign, and its session wants your word first.', '--enter', pane, 'yes, hang it out', 'no, leave it', inp=T, PH_BIN=str(ph)); assert not r.returncode, r.stderr
        def opens(id): h.does('\x7f', 500) if h.state().get('screen') == 'entry' else None; walk(h, id); h.does('\r', 700); hand.until(h, lambda: h.state().get('screen') == 'entry'); return h.state().get('id', '')
        q = lambda **k: put(f, [{'code': 'p5', 'pane': 'attic', 'name': 'the attic', 'about': 'The lamps go out', 'folder': '/shop', 'asks': 'ls lamps', 'text': 'Bash\nfolder: /shop\n\tls lamps', 'since': 1000, 'session': 'attic-1', **k}])
        t0 = time.time(); put(f, []); put(rows, []); panes(); card('key', 'shop', 'The sign goes out: may it?'); card('mute', 'quiet', 'The bell rings: may it?')
        sock = pathlib.Path(f'/tmp/floor-session-{os.getpid()}.s'); srv = hand.Ph(sock)
        def as_ph(j):   # it types nothing into another session than the one that is named
            if j['op'] == 'answer' and j['text'] != 'ready': now['attic'] = 'attic-2'
            other = j['op'] == 'enter' and j.get('session') and j['session'] != now[j['pane']]; return {'ok': False, 'err': f'another session than the one that asked is in pane {j["pane"]} now; nothing was typed'} if other else {'ok': True, 'text': 'taken'}
        srv.then = as_ph; h = hand.Hand(d, 65, 47, PH_NOTES=str(d / 'sent-to-the-phantom.txt'), PH_BIN=str(ph), PH_ASKS=str(f), PH_SOCK=str(sock)); sees()
        ent = lambda pane: [g[1].get('session', 'none') for g in srv.got if g[1]['op'] == 'enter' and g[1].get('pane') == pane]; back = lambda title, what='tell the phantom': soon(lambda: any(title in l and f'not sent, {what}' in l for l in shown().split('\n')), True, h); bar = lambda: h.state().get('bar', '').replace('_', ' ')
        opens('key'); now['shop'] = 'shop-2'; sees(); h.does('\x01y', 900); ok('a yes names the session that was there when its card came, and not the one that came while it was read', ent('shop') == ['shop-1'], ent('shop'))
        ok('refused, the card waits again, and sends them to the phantom', back('The sign goes out') and not note(), shown()); opens('key'); ok('with its yes, and it says why', h.state().get('pick') == 'yes' and 'another session is in that pane now, so tell the phantom. Your answer is kept' in bar(), h.state())
        h.does('\x01\r', 900); ok('and again it is not for the other one', soon(lambda: ent('shop'), ['shop-1'] * 2, h) and back('The sign goes out'), ent('shop'))
        h.does('\x7f', 500) if h.state().get('screen') == 'entry' else None; hand.store(d, 'back', 'key'); ok('asked anew by the phantom it can be sent, with the yes still there', back('The sign goes out', 'send it again') and opens('key') == 'key' and h.state().get('pick') == 'yes' and 'asked anew' in bar(), (h.state(), shown())); h.does('\x01\r', 900); ok('asked anew it is for the one that is there now', soon(lambda: ent('shop'), ['shop-1'] * 2 + ['shop-2'], h) and soon(lambda: 'Yes: yes, hang it out' in note(), True, h), (ent('shop'), note()))
        opens('wait-docs'); h.does('C', 300); h.does('it is dear to us', 300); h.does('\r', 700); now['docs'] = 'docs-2'; sees(30); h.does('\x01n', 900); ok('so does the answer to the row of a session, also when another one asks the same in its pane', ent('docs') == ['docs-1'], ent('docs'))
        ok('refused, the row waits again, for the one that asks now', back('Is the old sign to go?', 'send it again'), shown()); opens('wait-docs'); ok('with the no and the words, and it says why', (h.state().get('pick'), h.state().get('drafts')) == ('no', '2') and 'another session is there, asked anew' in bar(), h.state())
        h.does('\x01\r', 900); ok('and then it is for the one that asks now', soon(lambda: ent('docs'), ['docs-1', 'docs-2'], h), ent('docs'))
        opens('mute'); h.does('\x01y', 900); ok('a quiet session gets its answer too', soon(lambda: ent('quiet'), ['none'], h), ent('quiet'))
        q(); soon(lambda: 'shop: ' in shown() and 'Claude Code asks' in shown(), True, h); q(session='attic-2', folder='/garden'); h.settle(2500); i = opens('ask-p5-1000'); h.does('C', 300); h.does('hang them high', 300); h.does('\r', 700); h.does('\x01y', 900)
        ok('words behind an answer are for the session that asked, and for no other', i == 'ask-p5-1000' and soon(lambda: len(ent('attic')) > 1, True, h) and set(ent('attic')) == {'attic-1'}, (i, ent('attic'), shown())); ok('and the phantom has them where it is gone', soon(lambda: 'hang them high' in note() and 'could not take these words' in note(), True, h), note())
        h.kill(); sock.unlink(missing_ok=True); return out
    if name == 'tab':
        went, ls, rows, f = (d.parent / n for n in ('went', 'ls.json', 'rows.json', 'asks.json')); ph = d.parent / 'ph'; ph.write_text(f'#!/bin/sh\n[ "$1" = waiting ] && cat {rows}; [ "$1" = ls ] && cat {ls}; [ "$1" = focus ] && echo "$2" >> {went}; exit 0\n'); ph.chmod(0o755); goes = lambda: went.read_text().split() if went.exists() else []; f.write_text('[]')
        def pane(state, needs, more=()): ls.write_text(json.dumps([{'pane': 'shop', 'state': state, 'needs': needs, 'message': needs, 'session': 'shop-1'}, {'pane': 'docs', 'state': 'idle', 'session': 'docs-1'}])); rows.write_text(json.dumps(list(more)))
        W = lambda pane, kind, msg, **k: {'n': 3, 'pane': pane, 'who': pane, 'state': 'blocked', 'message': msg, 'kind': kind, 'group': 'holds', 'waiting_since': time.time() - 60, 'about': 'the garden', **k}
        docs, door = W('docs', 'needs', 'Is the old sign to go?\nIt hangs askew.', yes='it is taken down', no='it stays'), W('door', '', 'dialog open'); pane('blocked', 'may it run?', (docs, door)); X = {'PH_BIN': str(ph)}
        T = 'The sign is ready, and it hangs outside for all to see. [The lamps](' + str(d.parent / 'lamps.md') + ')'; a = ['add', 'key', '--project', 'shop', '--title', 'The sign goes out: may it?', '--kind', 'permission', '--summary', 'The shop puts out its sign, and its session wants your word first.']
        for what, more in (('without its two texts', ('--enter', 'shop', 'yes, hang it out', '')), ('with a yes of its own', ('--enter', 'shop', 'yes', 'no', '--yes', 'It goes.')), ('with a text of two lines', ('--enter', 'shop', 'yes\nand more', 'no'))): r = hand.store(d, *a, *more, inp=T, **X); ok(f'a card for a session is refused {what}', r.returncode and 'refused' in r.stderr, r.stderr)
        r = hand.store(d, *a, '--enter', 'shop', 'yes, hang it out', 'no, leave it', inp=T, **X); assert not r.returncode, r.stderr
        sock = pathlib.Path(f'/tmp/floor-enter-{os.getpid()}.s'); srv = hand.Ph(sock); srv.reply = {'ok': True, 'text': 'taken'}; h = hand.Hand(d, 65, 47, PH_NOTES=str(d / 'sent-to-the-phantom.txt'), PH_BIN=str(ph), PH_ASKS=str(f), PH_SOCK=str(sock)); h.does('g', 300); ent = lambda: [g[1] for g in srv.got if g[1]['op'] == 'enter' and g[1]['text'] != 'ready']; b64 = lambda s: base64.b64encode(s.encode()).decode(); short = hand.entry(d, 'key')['short']; look = lambda n: h.shot(f'{sys.argv[2]}-{n}.png') if len(sys.argv) > 2 else None
        ok('it asks once whether ph can enter an answer', [g[1] for g in srv.got if g[1]['op'] == 'enter'] == [{'op': 'enter', 'text': 'ready', 'v': 5}], srv.got)
        kept = lambda title: soon(lambda: any(title in l and 'not sent, send it again' in l for l in (d / '.shown.txt').read_text().split('\n')), True, h)   # its row says so in the list
        to = lambda id: walk(h, id)
        for k in 'yno': to('key'); h.does(k, 700); ok(f'{k} in the list answers nothing', h.state().get('screen') == 'overview' and said(d, 'key') is None and not ent() and not goes(), h.state())
        to('key'); h.does('\r', 700); h.does('C', 300); h.does('which wall?', 200); h.does('\r', 300); h.does('\x01\r', 900); ok('a comment alone goes to the phantom, and the card is in progress', soon(lambda: 'which wall?' in note() and hand.entry(d, 'key')['state'] == 'progress', True) and not ent(), (note(), hand.entry(d, 'key')['state'])); h.does('\x7f', 400) if h.state().get('screen') == 'entry' else None; note0 = (d / 'sent-to-the-phantom.txt'); note0.unlink()
        to('key'); h.does('\r', 700); look('card'); srv.reply = {'ok': False, 'err': 'a half written line is in that tab'}; h.does('\x01y', 900); ok('what ph refuses is said in the list', kept('The sign goes out'), (d / '.shown.txt').read_text()); to('key'); h.does('\r', 700); ok('and the card keeps the yes, not sent', h.state().get('id') == 'key' and h.state().get('drafts') == '1' and len(ent()) == 1 and not note(), (h.state(), ent())); look('refused')
        srv.reply = {'ok': True, 'text': 'taken'}; h.does('\x01\r', 900); ok('the next o enters the very text of the card', ent()[-1] == {'op': 'enter', 'v': 5, 'pane': 'shop', 'name': short, 'text': 'yes', 'title': 'The sign goes out: may it?', 'data': b64('yes, hang it out'), 'session': 'shop-1'} and len(ent()) == 2 and srv.by[-1] == h.pid, ent()); ok('and the phantom hears of it', soon(lambda: 'Yes: yes, hang it out' in note(), True), note())
        hand.until(h, lambda: 'dialog open' in (d / '.shown.txt').read_text()); to('wait-docs'); h.does('\r', 500); ok('Enter opens the card of a session that waits, and goes to no tab', h.state().get('screen') == 'entry' and h.state().get('id') == 'wait-docs' and not goes(), h.state()); h.does('C', 300); h.does('it is dear to us', 300); look('wait'); h.does('\r', 700); h.does('\x01n', 1200)
        ok('a no goes there with the comment, once', ent()[-1] == {'op': 'enter', 'v': 5, 'pane': 'docs', 'name': 'docs', 'text': 'no', 'title': 'Is the old sign to go? It hangs askew.', 'data': b64('no. it is dear to us'), 'session': 'docs-1'} and len(ent()) == 3 and h.state().get('screen') == 'overview', (ent(), h.state()))
        to('wait-door'); h.does('\r', 500); look('dialog'); h.does('\x01y', 200); h.does('\x01\r', 300); ok('a dialog takes no words, and it says so', 'nothing_to_answer' in h.state().get('bar', '') and len(ent()) == 3, h.state()); h.does('t', 300); ok('t goes to its tab', soon(goes, ['door']), goes())
        pane('working', '', (docs,)); ok('its card stays open when the question is gone, and says so', soon(lambda: 'question_is_over' in h.state().get('bar', ''), True, h) and h.state().get('screen') == 'entry', h.state()); h.does('\x7f', 700); ok('and the row too', soon(lambda: 'dialog open' in (d / '.shown.txt').read_text(), False, h))
        pane('working', ''); r = hand.store(d, 'add', 'busy', *a[2:], '--enter', 'shop', 'yes, push it', 'no', '--blocks', inp=T, PH_BIN=str(ph)); e = json.loads((d / 'busy.json').read_text()); e['asked'] -= 60; (d / 'busy.json').write_text(json.dumps(e)); h.take(6000, until=b'never'); ok('one for a session at work stays, and is Blocking', r.returncode == 0 and hand.entry(d, 'busy')['state'] == 'open' and hand.entry(d, 'busy')['holds'], r.stderr); hand.store(d, 'end', 'busy')
        pane('blocked', 'may it?'); r = hand.store(d, 'add', 'late', *a[2:], '--enter', 'shop', 'yes, take it', 'no', inp=T, PH_BIN=str(ph)); assert not r.returncode, r.stderr
        soon(lambda: (d / '.shown.txt').read_text().count('The sign goes out: may it?'), 2, h); to('late'); h.does('\r', 700); srv.reply = {'ok': False, 'err': 'a half written line is in that tab'}; h.does('\x01y', 1000); e = json.loads((d / 'late.json').read_text()); e['asked'] -= 60; (d / 'late.json').write_text(json.dumps(e))
        pane('working', ''); h.take(9000, until=b'never'); state = lambda: json.loads((d / 'late.json').read_text())['state']; ok('a yes that ph did not take stays with its card when the session goes on', state() == 'open' and said(d, 'late') == ('yes', False), (state(), said(d, 'late')))
        srv.reply = {'ok': True, 'text': 'queued'}; to('late'); h.does('\r', 700); h.does('\x01\r', 900); ok('and the next o enters it', ent()[-1]['data'] == b64('yes, take it') and ent()[-1]['text'] == 'yes', ent()[-1:]); h.kill(); sock.unlink(missing_ok=True); return out
    h = hand.Hand(d, 65, 47); at = lambda: h.state().get('at')
    if name == 'arrows':
        h.does('\r', 700); h.does(UP); a = at(); h.does(DOWN); b = at(); h.does(LEFT); c = at(); ok('Up at the top of a card goes to the answers, Down to No, and Left back to Yes', (a, b, c) == ('yes', 'no', 'yes'), (a, b, c)); h.does('\r', 900); ok('Enter sends it at once', soon(lambda: said(d, 'lamp'), ('yes', True)) and 'Yes: The red one is bought.' in note(), (said(d, 'lamp'), note()))
        anew('lamp'); h.does('\r', 700); h.does(UP + RIGHT); b = at(); h.does(DOWN); ok('Right goes to No too, and Down on to the page', (b, at()) == ('no', 'page'), (b, at()))
        h.does('G'); h.does('k' * 20); l = h.state()['line']; h.does(UP); ok('in the middle of a page Up is the page\'s own', at() == 'page', at()); h.does(RIGHT); ok('and Right goes to the answers from anywhere', at() == 'yes', at()); h.does(RIGHT); h.does('\r', 900); ok('it is sent, with what the answer does', soon(lambda: 'No: The place stays empty.' in note() and said(d, 'lamp') == ('no', True), True), note())
        h.does('G'); h.does('g'); h.does('jjj'); i = h.state().get('id')
        walk(h, 'lamp')
        h.does('\x01y'); ok('an answer that was sent stays', said(d, 'lamp') == ('no', True), said(d, 'lamp'))
    if name == 'links':
        q = d.parent / 'l.md'; q.write_text('# Links\n\nThe [first one](end.md) and [the second](lamps.md) are here.\n\nNo link here.\n'); e = json.loads((d / 'lamp.json').read_text()); e['parts'] = [{'name': 'Links', 'file': str(q)}]; (d / 'lamp.json').write_text(json.dumps(e)); h.kill(); h = hand.Hand(d, 65, 47); at = lambda: (h.state().get('at'), h.state().get('home'))
        h.does('g\r', 900); [h.does('j', 150) for _ in range(9) if h.state().get('line') != '3']; h.does('\t', 250); a = at(); h.does('\r', 700); ok('Tab goes to the first link of the paragraph, and Enter opens it', a == ('page', '1') and at() == ('page', '0'), (a, at()))
        h.does('\x7f', 600); h.does('\t', 250); h.does('\t', 250); ok('then to the next, and where there is none on to Yes', at() == ('yes', '1'), at())
    if name == 'click':
        from PIL import Image
        def find(word_row):   # the ring of an answer is in a column of its own, and its row is found in the picture
            f = hand.TMP / 'answers' / 'c.png'; h.shot(f); i = Image.open(f).convert('RGB'); return i
        def click(x, y): h.does(f'\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m', 500)
        def sweep(want, x, ys):
            hand.until(h, lambda: any('What becomes' in l and 'you answered' not in l for l in (d / '.shown.txt').read_text().split('\n')))   # the list has read the card anew
            for y in ys:
                h.take(1100, until=b'never'); click(x, y); time.sleep(.15)   # a click so near to the last one counts once the pointer has rested
                if h.state().get('screen') != 'overview' and want[0] == 'list': h.does('\x7f', 500); continue
                if said(d, 'lamp') == want[1]: return True
                time.sleep(.6)
            return soon(lambda: said(d, 'lamp'), want[1])
        ok('a click on Yes in the list sends it', sweep(('list', ('yes', True)), 815, range(200, 260, 16))); anew('lamp'); ok('and one on No', sweep(('list', ('no', True)), 910, range(200, 260, 16)))
        # With a comment on it that was not typed here, a click in the list opens the card: the row has only the number of comments.
        anew('lamp'); hand.store(d, 'save', 'lamp', inp=json.dumps({'comments': [], 'whole': [{'text': 'from elsewhere', 'at': 7.5}]})); hand.until(h, lambda: any('What becomes' in l and '1 not sent' in l for l in (d / '.shown.txt').read_text().split('\n'))); had = note()
        for y in range(200, 260, 16):
            h.take(1100, until=b'never'); click(815, y); h.settle(700)
            if h.state().get('screen') == 'entry': break
        ok('a click on Yes in the list opens a card with a comment that was not typed here, and sends nothing', h.state().get('screen') == 'entry' and note() == had and said(d, 'lamp') != ('yes', True), (h.state(), note()[len(had):], said(d, 'lamp'))); h.does('\x7f', 700)
        anew('lamp'); h.does('\r', 700); ok('a click on Yes in the card', sweep(('card', ('yes', True)), 876, range(60, 90, 12))); anew('lamp'); h.does('\r', 700); ok('and on No there', sweep(('card', ('no', True)), 950, range(60, 90, 12)))
    if name == 'several':
        h.does('j'); h.does('\r', 700); h.does('\x01y', 900); ok('one yes for all goes out at once', soon(lambda: each(d), [('yes', True)] * 3) and 'Yes to all: All three go out.' in note() and 'Yes, ' not in note().split('Yes to all')[-1], (each(d), note()))
        anew('three'); h.does('\r', 700); h.does(UP + DOWN + DOWN); a = at(); h.does('\x01y', 400); ok('y on one of them marks only that, and nothing goes', a == 'yes0' and soon(lambda: each(d), [('yes', False), None, None]) and h.state().get('screen') == 'entry', (a, each(d)))
        h.does('\x01y', 300); ok('y again takes it back', soon(lambda: each(d), [None, None, None]) or not each(d), each(d)); h.does('\x01y', 300); h.does('\x01\r', 900)
        ok('o sends what is marked, and the card stays open for the rest', soon(lambda: 'Yes, The shop opens' in note() and each(d) == [('yes', True), None, None], True, h) and hand.entry(d, 'three')['state'] == 'open' and 'pushed' not in note().split('the owner says')[-1] and each(d) == [('yes', True), None, None], (note(), hand.entry(d, 'three')['state'], each(d)))
        walk(h, 'three'); h.does('\r', 700); h.does(UP + DOWN + DOWN + DOWN); a = at(); h.does(RIGHT + '\r', 400); ok('Enter marks the one with the frame', a == 'yes1' and soon(lambda: each(d), [('yes', True), ('no', False), None]), (a, each(d))); h.does('\x7f', 700); walk(h, 'three'); h.does('\r', 700)
        h.does('\x01y', 900); ok('y then answers what is left, and not over that no', soon(lambda: hand.entry(d, 'three')['state'] == 'progress' and each(d) == [('yes', True), ('no', True), ('yes', True)] and 'Yes, The sign is hung' in note() and 'No, The page is pushed' in note(), True), (each(d), note()))
        r = hand.store(d, 'add', 'three', '--project', 'shop', '--title', 'And these three?', '--kind', 'permission', '--summary', 'The shop has room for one more lamp, and all are here.', '--yes', 'All go out.', '--no', 'None goes.', '--ask', 'One thing', '--ask', 'Another', inp='It is asked anew, in other words.'); h.settle(1500)
        walk(h, 'three')
        ok('asked anew it has no answers', each(d) == [], each(d)); h.does('\r', 700); h.does('\x01n', 900); ok('and No to all is one line', soon(lambda: 'No to all: None goes.' in note(), True) and 'No, ' not in note().split('No to all')[-1], note())
    if name == 'pressed':
        wrote = lambda yes, *c: hand.store(d, 'save', 'lamp', inp=json.dumps({'comments': [], 'whole': [{'text': x} for x in c], 'yes': yes})); drops = lambda: note().split('On the Phactory Floor')[-1]
        on = lambda: [h.does('j') for _ in range(9) if h.state().get('id') != 'lamp'] and None
        def fresh():
            h.kill(); return hand.Hand(d, 65, 47)
        wrote(True, 'is it dark there?'); h = fresh(); on(); h.does('\r', 700); h.does('\x01\r', 900)
        ok('a yes that a program wrote into the file stays, and only the comment goes out', soon(lambda: 'is it dark' in note(), True) and 'Yes' not in note() and said(d, 'lamp') == ('yes', False), (note(), said(d, 'lamp')))
        walk(h, 'lamp'); h.does('\r', 700)
        h.does('\x01\r', 600); ok('o alone sends nothing then', 'Yes' not in note(), note()); h.does('\x01y', 300); h.does('\x01\r', 900); ok('with y pressed here it goes', soon(lambda: 'Yes: The red one is bought.' in note(), True), note())
        up = lambda: (lambda r: r.returncode and sys.exit(r.stderr))(hand.store(d, 'add', 'lamp', '--project', 'shop', '--title', 'What becomes of the lamp?', '--kind', 'permission', '--summary', S2, '--yes', 'The red one is bought.', '--no', 'The place stays empty.', inp='The shop needs one more lamp, as before.')); S2 = 'The shop has room for one more lamp. A yes costs an hour, a no costs nothing.'
        up(); wrote(True); n = note(); h = fresh(); on(); h.does('\r', 700); h.does('\x01\r', 600); ok('one that is only in the file is asked for again', note() == n and said(d, 'lamp') == ('yes', False), (note()[len(n):], said(d, 'lamp')))
        h.does('\x01n', 900); ok('one that is pressed goes at once', soon(lambda: 'No: The place stays empty.' in note()[len(n):], True), note()[len(n):])
        up(); h = fresh(); on(); h.does('\r', 700); n = note(); f = d / 'lamp.json'; e = json.loads(f.read_text()); e['yes'] = 'The whole shop is sold.'; f.write_text(json.dumps(e)); h.send('\x01y'); h.settle(900)   # at once, before it can stand there
        ok('the card asks something else at the moment of the y: it does not go', note() == n or 'The whole shop' not in note()[len(n):], (note()[len(n):], said(d, 'lamp')))
    h.kill(); return out
def one(a): return cards(a[1]) if a[0] == 'cards' else by_hand(a[1])
if __name__ == '__main__':
    if len(sys.argv) > 1: jobs = [('cards', (sys.argv[1], n, 10)) for n in range(10)]
    else: jobs = [('hand', n) for n in ('session', 'tab', 'pressed', 'waits', 'several', 'arrows', 'click', 'links')] + [('cards', (str(floor('small')), 0, 1))]
    with get_context('spawn').Pool(8) as p: all = [r for part in p.imap(one, jobs) for r in part if not print(*('ok  ' if r[1] else 'FAIL', r[0], '' if r[1] else r[2]), flush=True)]
    bad = [a[0] for a in all if not a[1]]; print(len(all), 'done. failed:', ', '.join(bad) or 'none') if len(sys.argv) > 1 else print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

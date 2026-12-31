#!/usr/bin/env python3
"""The one order of all work on the Floor, with made-up pieces: 2 lines for each in the order of work/priority.md, Tab for 1 workstream after the other, and the
cards of a piece on its page. order.py [PICTURE] also draws both. Without the program only what the Floor gets is played, and it says so."""
import json, os, shutil, subprocess, sys, time
import hand
bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
D = hand.TMP / 'order'; shutil.rmtree(D, ignore_errors=True); P = D / 'ph'; d = P / 'phantom/board'; W = P / 'phantom/work'; d.mkdir(parents=True); ls = D / 'ls.json'; ls.write_text(json.dumps([{'pane': 'smith', 'state': 'working', 'about': ''}, {'pane': 'baker', 'state': 'idle', 'about': ''}])); today = time.strftime('%Y-%m-%d', time.gmtime())
ph = D / 'ph-stand-in'; ph.write_text(f'#!/bin/sh\n[ "$1" = ls ] && cat {ls} && exit\n[ "$1" = waiting ] && echo "[]" && exit\nexit 0\n'); ph.chmod(0o755)
def piece(id, tag, title, *more, day=''): f = (W / 'done' / day if day else W / tag) / f'{id}.md'; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(f'id: {id}\ntitle: {title}\n' + ''.join(f'{m}\n' for m in more) + '\n## Pieces, each with its check\n\n## Reports\n\n')
piece('a2a', 'yard', 'The gate shuts by itself', 'yes: shut it'); piece('b2b', 'shop', 'A shelf for the lamps', 'yes: a shelf', 'session: smith'); piece('c2c', 'yard', 'A bell at the gate'); piece('d2d', 'shop', 'Prices with their tax', 'yes: with tax', 'after: b2b'); piece('e2e', 'shop', 'The old sign is down', 'yes: down', 'workstream: shop', f'ended: {today} 06:00', 'proof: no: it fell', day=today)
fill = [f'{a}{n}{b}' for a in 'fgh' for b in 'fgh' for n in range(2, 6)][:30]; [piece(i, 'cellar', f'Box {n} is sorted', 'yes: sort it') for n, i in enumerate(fill)]
ORDER = ['b2b', 'c2c', *fill, 'a2a', 'd2d']; (W / 'priority.md').write_text('# The order\n\n## Curated\n\n' + ''.join(f'{n}. {i} what #tag\n' for n, i in enumerate(ORDER, 1)))
def card(id, short, asked, state='open', **more): (d / f'{id}.md').write_text('Look at it.\n'); (d / f'{id}.json').write_text(json.dumps({'id': id, 'short': short, 'project': 'yard', 'title': f'Shall the {id.replace("-", " ")} ring?', 'kind': 'decision', 'asked': asked, 'state': state, 'holds': False, 'yes': 'It rings.', 'parts': [{'name': 'Summary', 'file': f'{id}.md'}], **more}))
now = time.time(); card('small-bell', 'k3k', now - 900, 'progress', work='c2c'); (d / 'small-bell.answer.json').write_text(json.dumps({'yes': {'is': 'yes', 'sent': now - 600}, 'each': [], 'comments': [], 'whole': []})); card('large-bell', 'm3m', now - 300, work='c2c'); card('lamp', 'n3n', now - 200, work='b2b x9x'); card('nail', 'p3p', now - 100)
env = {**{k: v for k, v in os.environ.items() if not k.startswith(('PH_', 'BOARD', 'WORK'))}, 'PH_DIR': str(P), 'PH_BIN': str(ph), 'PH_PANE': 'phantom', 'WORK_BOARD': str(d)}
r = subprocess.run([sys.executable, str(hand.ROOT / 'work.py'), 'ls', '--json'], capture_output=True, text=True, env=env); R = json.loads(r.stdout or '[]')
ok('the Floor gets the pieces in their order, and what has ended last', [x['id'] for x in R] == [*ORDER, 'e2e'], ([x['id'] for x in R], r.stderr)); ok('each with its place and its workstream', [(x['place'], x['tag']) for x in R if x['id'] in ('b2b', 'a2a', 'e2e')] == [(1, 'shop'), (33, 'yard'), (35, 'shop')], R[:1])
(d / '.work').write_text(r.stdout); g = subprocess.run([sys.executable, str(hand.ROOT / 'store.py'), 'cards'], capture_output=True, text=True, env={**env, 'BOARD_DIR': str(d)}); E = {e['id']: e for e in json.loads(g.stdout or '[]')}; page = lambda i: (d / f'.tasks/work-{i}.md').read_text()
ok('the title stands without the workstream before it, since that is below it', E.get('work-a2a', {}).get('title') == 'The gate shuts by itself', g.stderr or E.get('work-a2a'))
p = page('c2c'); at = p.find('## Its cards'); ok('its cards are on its page, the older first, with the answer and its time', 0 < at < p.find('`k3k` Shall the small bell ring? **Your yes, ' + time.strftime('%Y-%m-%d %H:%M', time.gmtime(now - 600)) + '**') < p.find('`m3m` Shall the large bell ring? **Waits for you**') and 'n3n' not in p, p)
ok('a card about 2 pieces is on the page of each that is there', '`n3n`' in page('b2b')); ok('a piece without a card has no such heading, and a card without a piece is on no page', 'Its cards' not in page('a2a') and not any('p3p' in page(i) for i in ('a2a', 'b2b', 'c2c', 'd2d')))
for name, each, says in (('all of them', ['yes', 'yes'], 'Your yes to all 2, '), ('one each way', ['yes', 'no'], 'Your 1 yes, 2 no, '), ('one is open', ['no', None], 'Your 1 no, 2 open, ')):
    (d / 'small-bell.answer.json').write_text(json.dumps({'yes': None, 'each': [x and {'is': x, 'sent': now - 600} for x in each], 'comments': [], 'whole': []})); subprocess.run([sys.executable, str(hand.ROOT / 'store.py'), 'cards'], capture_output=True, env={**env, 'BOARD_DIR': str(d)}); ok(f'a card with 2 questions, {name}', f'**{says}' in page('c2c'), page('c2c'))
(d / 'small-bell.answer.json').write_text('{'); g = subprocess.run([sys.executable, str(hand.ROOT / 'store.py'), 'cards'], capture_output=True, text=True, env={**env, 'BOARD_DIR': str(d)}); ok('an answer that cannot be read holds up no page', g.returncode == 0 and '`k3k`' in page('c2c') and 'cannot be read' in page('c2c'), (g.stderr[-300:], page('c2c'))); (d / 'small-bell.answer.json').unlink()
if not (hand.ROOT / 'target/release/board').exists(): print('not played: the screen, since target/release/board is not built'); print('failed:', ', '.join(bad) or 'none'); sys.exit(1)
h = hand.Hand(d, 65, 47, PH_BIN=str(ph), PH_NOTES=str(D / 'sent.txt'), PH_DIR=str(P)); st, words = h.state, lambda: (d / '.shown.txt').read_text() if (d / '.shown.txt').exists() else ''; until = lambda f: hand.until(h, f, 20); ids = lambda: [l.split()[1 + (l[0] == '>')] for l in words().split('\n') if ' #' in l and ': ' in l]
try:
    until(lambda: st().get('screen') == 'overview'); h.does('w', 700); ok('w shows all in their order, under 3 headings and what is done', until(lambda: ids() == [*ORDER, 'e2e']) and [l for l in words().split('\n') if l in ('Curated', 'Rough', 'Piled', 'Done today')] == ['Curated', 'Rough', 'Done today'], words())
    ok('each says where it stands', '1 b2b A shelf for the lamps #shop: waits for you, card n3n' in words() and '34 d2d Prices with their tax #shop: after b2b' in words(), words())
    if len(sys.argv) > 1: h.settle(600); h.shot(sys.argv[1] + '-list.png')
    h.does('\t', 500); ok('Tab shows the first workstream alone, and the places stay', until(lambda: ids() == fill), words()); h.does('\t', 500); ok('then the next one', until(lambda: ids() == ['b2b', 'd2d', 'e2e']) and '34 d2d' in words() and st().get('id') == 'work-b2b', (words(), st()))
    if len(sys.argv) > 1: h.settle(600); h.shot(sys.argv[1] + '-tag.png')
    h.does('j', 300); h.does('j', 300); ok('j goes only through what is shown', st().get('id') == 'work-e2e', st()); h.does('\t', 500); ok('what was chosen and is not there leaves the first one', until(lambda: ids() == ['c2c', 'a2a']) and st().get('id') == 'work-c2c', (words(), st()))
    h.does('\r', 800); ok('Enter opens the piece, with its cards', until(lambda: st().get('screen') == 'entry' and st().get('id') == 'work-c2c'), st())
    if len(sys.argv) > 1: h.settle(900); h.shot(sys.argv[1] + '-piece.png')
    h.does('\x7f', 700); h.does('\t', 500); ok('behind the last one all are there again', until(lambda: ids() == [*ORDER, 'e2e']), words()); h.does('\x1b[Z', 500); ok('Shift Tab goes the other way', until(lambda: ids() == ['c2c', 'a2a']), words())
    n = d / '.open.n'; n.write_text('b2b\n'); n.rename(d / '.open'); ok('a piece that is opened by its ID is found, also from another workstream', until(lambda: st().get('id') == 'work-b2b' and st().get('screen') == 'entry'), st())
finally: h.kill()
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

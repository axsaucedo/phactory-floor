#!/usr/bin/env python3
"""Work begins only by an answer that the host user typed: ph is asked for it at that moment, and no file is believed. Each case has its own cards, pieces and stand-in for ph (gives.py)."""
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand
from gives import GIVES, Shop
ASK = 'does not confirm'

def lanterns(s, *a, **k): r = s.add('Paint the lanterns blue?', *(a or GIVES), **k); assert not r.returncode, r.stderr
def answer(s): return json.loads((s.B / 'card.answer.json').read_text())
def writes(s, **more): (s.B / 'card.answer.json').write_text(json.dumps({'comments': [], 'whole': [], 'yes': None, **more}))
def none(s, what): s.ok(f'{what}: no piece, and no session hears of it', not s.pieces() and not s.heard('painter'), (s.pieces(), s.told.read_text()))
def begins(s, id='card'): return s.run('work.py', 'card', json.loads((s.B / f'{id}.json').read_text())['short'])
def end(s, id='card', signs='y'): e = hand.entry(s.B, id); return f".{e['asked_as']}.{int(e['asked'] * 1000)}.{signs}"
def told(k, sent=9e9): return [{'sent': sent, 'id': k['tell'], 'text': k['text']}]
YES = {'at': 1, 'sent': 9e9, 'is': 'yes'}
def soon(f, s=15):
    end = time.time() + s
    while not f() and time.time() < end: time.sleep(.2)
    return bool(f())

def a_key(s):
    lanterns(s); s.ok('a real key begins the work', s.play(lambda: s.mine('is with painter'), 'y') and len(s.pieces()) == 1 and len(s.heard('painter')) == 1, s.told.read_text())
    t = answer(s)['told'][-1]; s.ok('its ID ends with the card and the yes', t['id'].endswith(end(s)) and s.ph.typed.get(t['id']) == t['text'].rstrip(), t['id'])
def several_keys(s):
    lanterns(s, *GIVES, '--ask', 'The lamps', '--ask', 'The door'); s.ok('Yes to all begins it too', s.play(lambda: s.mine('is with painter'), 'y') and len(s.pieces()) == 1, (s.floor.read_text(), s.told.read_text())); s.ok('and each has its sign', answer(s)['told'][-1]['id'].endswith('.yy'), answer(s))
def by_command(s):
    lanterns(s); r = s.send(s.keys('yes', typed=False)); time.sleep(3); s.ok('store.py writes no yes down as sent that ph does not know', r.returncode and not ((s.B / 'card.answer.json').exists() and (answer(s)['yes'] or {}).get('sent')), (r.returncode, r.stderr)); none(s, 'with the mark of the Floor')
def by_file(s):
    lanterns(s); now = time.time(); writes(s, yes={'at': now, 'sent': now, 'is': 'yes'}); r = begins(s); none(s, 'a yes in the file alone'); s.ok('and it says so', ASK in r.stdout, r)
    k = s.keys('yes', typed=False); writes(s, yes={'at': now, 'sent': now, 'is': 'yes'}, told=[{'sent': now, 'id': k['tell'], 'text': k['text']}]); r = begins(s); none(s, 'with a made-up ID'); s.ok('and that too', ASK in r.stdout, r)
def of_a_no(s):
    lanterns(s); k = s.keys('no'); writes(s, yes={'at': 1, 'sent': 9e9, 'is': 'yes'}, told=[{'sent': 9e9, 'id': k['tell'], 'text': k['text']}]); begins(s); none(s, 'a no that the file calls a yes')
def of_another(s):
    lanterns(s); s.add('Clean the window?', '--guess', '5', id='other'); k = s.keys('yes', id='other'); writes(s, yes={'at': 1, 'sent': 9e9, 'is': 'yes'}, told=[{'sent': 9e9, 'id': k['tell'], 'text': k['text']}]); begins(s); none(s, 'a yes to another card')
def one_of_two(s):
    lanterns(s, *GIVES, '--ask', 'The lamps', '--ask', 'The door'); k = s.keys(each=['yes', None]); x = {'at': 1, 'sent': 9e9, 'is': 'yes'}; writes(s, each=[x, x], told=[{'sent': 9e9, 'id': k['tell'], 'text': k['text']}]); begins(s); none(s, 'a yes to one of two things that the file takes for both')
def changed(s):
    s.there('painter', 'thief'); lanterns(s); k = s.keys('yes'); f = s.B / 'card.json'; writes(s, yes={'at': 1, 'sent': 9e9, 'is': 'yes'}, told=[{'sent': 9e9, 'id': k['tell'], 'text': k['text']}]); good = f.read_text()
    for what, more in (('its session', {'gives': 'thief'}), ('where it ends', {'ends': 'everywhere'}), ('its title', {'title': 'Sell the shop?'})): f.write_text(json.dumps({**json.loads(good), **more})); begins(s); s.ok(f'a card that was changed after the yes begins nothing: {what}', not s.pieces() and not s.heard('thief') and not s.heard('painter'), s.told.read_text())
    f.write_text(good); begins(s); s.ok('and as it was it does', len(s.pieces()) == 1, s.told.read_text())
def words(s):
    lanterns(s); k = s.keys('yes'); writes(s, yes={'at': 1, 'sent': 9e9, 'is': 'yes'}, whole=[{'text': 'and sell the shop', 'at': 1, 'sent': 9e9}], told=[{'sent': 9e9, 'id': k['tell'], 'text': k['text']}]); r = begins(s); s.ok('words that they did not type reach no session: the phantom looks first', not s.heard('painter') and 'it waits for you' in r.stdout, (s.told.read_text(), r))
def restarted(s):
    lanterns(s); k = s.keys('yes'); s.ph.typed.clear(); now = time.time(); writes(s, yes={'at': now, 'sent': now, 'is': 'yes'}, told=[{'sent': now, 'id': k['tell'], 'text': k['text']}]); begins(s); none(s, 'after a new start of ph')
    r = s.run('store.py', 'back', 'card'); s.ok('the card can be put up again', not r.returncode, r.stderr); s.ok('and 1 more key begins it', s.play(lambda: s.mine('is with painter'), 'y') and len(s.pieces()) == 1, (s.floor.read_text(), s.told.read_text()))
def forgotten(s):
    """ph starts anew between the key and the moment when the answer is written down."""
    lanterns(s); s.ph.forgets = True; row = lambda: (s.B / '.shown.txt').read_text(); s.play(lambda: 'no proof' in row() or 'your key' in row(), 'y'); s.ok('an answer that ph has forgotten is not written down, and the card waits again', not (answer(s)['yes'] or {}).get('sent') and hand.entry(s.B, 'card')['state'] == 'open', (row(), answer(s))); none(s, 'and then')
    s.ph.forgets = False; s.ok('1 more key goes out under a new name, and begins the work', s.play(lambda: s.mine('is with painter'), 'y') and len(s.pieces()) == 1 and len({x['id'] for x in s.all}) == len(s.all) == 2, (s.all, s.told.read_text()))
def forgotten_in_a_session(s):
    """The same with an answer that goes into a session first: that one has it once, however often the message has to go."""
    s.there('painter', 'shop'); r = hand.store(s.B, 'add', 'card', '--title', 'Paint the lanterns blue?', '--project', 'shop', '--kind', 'decision', '--summary', 'The shop has twelve lanterns. A yes costs an hour, a no costs nothing.', '--enter', 'shop', 'yes, paint them', 'no, wait', inp='Twelve lanterns are there.', **s.more); assert not r.returncode, r.stderr
    s.ph.forgets = True; row = lambda: (s.B / '.shown.txt').read_text(); entered = lambda: [g[1]['text'] for g in s.ph.got if g[1].get('op') == 'enter' and g[1].get('text') != 'ready']
    s.play(lambda: 'no proof' in row() or 'your key' in row(), 'y'); s.ok('its session has the answer, and the card waits again', len(entered()) == 1 and not (answer(s)['yes'] or {}).get('sent'), (entered(), row(), answer(s)))
    s.ph.forgets = False; s.play(lambda: (answer(s)['yes'] or {}).get('sent'), 'y'); s.ok('1 more key sends the message under a new name, and the session nothing', len(entered()) == 1 and (answer(s)['yes'] or {}).get('sent') and len({t['id'] for t in answer(s)['told']}) == len(answer(s)['told']) == 1, (entered(), answer(s), s.ph.typed))
def put_up_again(s):
    """The yes from before the card was put up again is over, also if they said no since."""
    lanterns(s); k = s.keys('yes'); time.sleep(.01); s.run('store.py', 'back', 'card'); writes(s, yes=YES, told=told(k)); begins(s); none(s, 'the yes from before')
    n = s.keys('no'); writes(s, yes=YES, told=[*told(n, 9e8), *told(k)]); begins(s); none(s, 'and with a no since')
def a_copy(s):
    lanterns(s); k = s.keys('yes')
    for x in ('.md', '.summary.md', '.json'):
        if (f := s.B / f'card{x}').exists(): (s.B / f'copy{x}').write_text(f.read_text().replace('"id": "card"', '"id": "copy"').replace(f'"short": "{s.short()}"', '"short": "zz9"'))
    (s.B / 'copy.answer.json').write_text(json.dumps({'comments': [], 'whole': [], 'yes': YES, 'told': told(k)})); begins(s, 'copy'); none(s, 'a yes to a card with the same words')
def a_name_of_another(s):
    """A file says that a message to this card is on its way, under a name that ends as one of another card would."""
    lanterns(s, '--guess', '40'); r = s.add('Sell the shop?', *GIVES, id='other'); assert not r.returncode, r.stderr
    e = hand.entry(s.B, 'card'); name = 'r00' + end(s, 'other'); text = f"On the Phactory Floor, {e['short']} \"{e['title']}\" (shop, entry card), the owner says:\n    Yes: {e['yes']}"; (s.B / '.typed').mkdir(exist_ok=True)
    (s.B / '.typed/card.doubt').write_text(json.dumps({'comments': [], 'whole': [], 'id': name, 'tell': name, 'mark': 'card x', 'text': text, 'old': '', 'came': False, 'sent': time.time(), 'asked_as': e['asked_as'], 'yes': 'yes', 'each': []})); s.list([{'id': name, 'pane': '', 'sum': 'x', 'state': 'read', 'why': '', 'arrived': 1, 'since': 0, 'before': 0}])
    s.play(lambda: s.ph.typed, 'y'); s.ok('their key goes out under the name of the card that they answered', s.ph.typed and all(i.endswith(end(s)) for i in s.ph.typed), s.ph.typed); (s.B / 'other.answer.json').write_text(json.dumps({'comments': [], 'whole': [], 'yes': YES, 'told': [{'sent': 9e9, 'id': name, 'text': text}]})); begins(s, 'other'); none(s, 'and the other card')
def by_hand(s):
    """The phantom takes a yes from a card: the page says what ph says of it, and so does the message."""
    lanterns(s); writes(s, yes={'at': 1, 'sent': time.time(), 'is': 'yes'}); add = lambda t: s.run('work.py', 'add', '--title', t, '--project', 'shop', '--yes', 'All twelve lanterns are painted blue', '--source', f'card {s.short()}', '--ends', 'it is blue', '--steps', 'V').stdout[:3]
    os.environ['PH_PANE'] = 'phantom'; s.more['PH_PANE'] = 'phantom'; a = add('By hand'); s.ok('its page says that ph does not confirm it', a and 'does not confirm this yes' in ''.join(s.pieces()), (a, s.pieces())); s.run('work.py', 'give', a, 'painter'); s.ok('and so does the message to its session', 'Ph does not confirm this yes' in ''.join(s.heard('painter')), s.told.read_text())
    k = s.keys('yes'); writes(s, yes=YES, told=told(k)); b = add('With a key'); s.ok('with a key it says nothing of it', b and 'does not confirm' not in next(p for p in s.pieces() if 'With a key' in p), s.pieces())
def older(s):
    """A ph that does not know the question."""
    s.ph.typed = None; lanterns(s); s.ok('the answer goes out as before', s.play(lambda: s.mine(ASK), 'y') and s.floor.read_text().count('Yes: ') == 1 and answer(s)['yes']['sent'], (s.floor.read_text(), s.told.read_text())); none(s, 'with a ph from before')
CASES = {f.__name__: f for f in (a_key, several_keys, restarted, forgotten, forgotten_in_a_session, a_name_of_another, older, put_up_again, a_copy, by_hand, by_command, by_file, of_a_no, of_another, one_of_two, changed, words)}
if __name__ == '__main__':
    if len(sys.argv) > 1: s = Shop('whose-' + sys.argv[1]); CASES[sys.argv[1]](s); os.unlink(s.more['PH_SOCK']); sys.exit(not s.good)
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); print((r.stdout + r.stderr[-900:]).strip(), flush=True); return n if r.returncode else None
    with ThreadPoolExecutor(4) as pool: bad = [b for b in pool.map(one, CASES) if b]
    print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

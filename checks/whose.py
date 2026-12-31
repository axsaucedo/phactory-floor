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
def soon(f, s=15):
    end = time.time() + s
    while not f() and time.time() < end: time.sleep(.2)
    return bool(f())

def a_key(s):
    lanterns(s); s.ok('a real key begins the work', s.play(lambda: s.mine('is with painter'), 'y') and len(s.pieces()) == 1 and len(s.heard('painter')) == 1, s.told.read_text())
    t = answer(s)['told'][-1]; s.ok('its ID ends with the card and the yes', t['id'].endswith(f".{hand.entry(s.B, 'card')['asked_as']}.y") and s.ph.typed.get(t['id']) == t['text'].rstrip(), t['id'])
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
def older(s):
    """A ph that does not know the question."""
    s.ph.typed = None; lanterns(s); s.ok('the answer goes out as before', s.play(lambda: s.mine(ASK), 'y') and s.floor.read_text().count('Yes: ') == 1 and answer(s)['yes']['sent'], (s.floor.read_text(), s.told.read_text())); none(s, 'with a ph from before')
CASES = {f.__name__: f for f in (a_key, several_keys, restarted, older, by_command, by_file, of_a_no, of_another, one_of_two, changed, words)}
if __name__ == '__main__':
    if len(sys.argv) > 1: s = Shop('whose-' + sys.argv[1]); CASES[sys.argv[1]](s); os.unlink(s.more['PH_SOCK']); sys.exit(not s.good)
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); print((r.stdout + r.stderr[-900:]).strip(), flush=True); return n if r.returncode else None
    with ThreadPoolExecutor(4) as pool: bad = [b for b in pool.map(one, CASES) if b]
    print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

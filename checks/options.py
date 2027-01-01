#!/usr/bin/env python3
"""What a session asks at its start is a card with Yes and No, as every card. After a restart Claude Code asks how it goes on: Yes is the summary, which it recommends,
and No the whole session. The same question in several sessions is one card. Other questions have Yes and No with the very line that ph
names for them. Where ph names none Yes opens the tab, and No moves the card down to Open. Neither is an answer, so ph gets none.
options.py FILE writes pictures beside FILE."""
import base64, json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import hand
until = hand.until; A = '\x01'; bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
WORDS = [('Resume from summary (instant, recommended)', True, False), ('Resume full session as-is', False, False), ("Don't ask again", False, True)]
def asks(code, name, age, size, words=WORDS, same='resume', text=None):
    lines = '\n'.join(f'  {"\u276f" if i == 0 else " "} {i + 1}. {w[0]}' for i, w in enumerate(words)); text = text or f'  This session is {age} old and {size}.\n\n  Resuming the full session uses a lot of your usage limits.'
    return {'code': code, 'pane': name, 'name': name, 'kind': 'dialog', 'agent': 'claude', 'about': '', 'folder': f'/{name}', 'asks': 'a question at its start', 'yes': '', 'no': '', 'since': 1000 + ord(code[0]), 'text': f'{text}\n\n{lines}\n\n  enter to confirm', 'same': same, 'age': age, 'size': size,
            'options': [{'n': i + 1, 'words': w, 'marked': i == 0, 'recommended': r, 'lasting': l} for i, (w, r, l) in enumerate(words)]}
FOUR = [asks('a1', 'docs', '11h', '692.4k tokens'), asks('b2', 'shop', '3h', '210k tokens'), asks('c3', 'bakery', '26h', '1.1m tokens'), asks('d4', 'harbour', '2h', '96k tokens')]
class Floor:
    def __init__(self, name, all, **more):
        d = self.d = hand.TMP / f'options-{name}' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); s = d.parent / 's'; s = s if len(str(s)) < 100 else hand.pathlib.Path(f'/tmp/floor-options-{os.getpid()}.s')
        self.f = d.parent / 'asks.json'; self.put(all); self.ph = hand.Ph(s); self.h = hand.Hand(d, 65, 47, PH_ASKS=str(self.f), PH_SOCK=str(s), **more); self.st = self.h.state; until(self.h, lambda: self.st().get('entries', '0') != '0')
    def put(self, all): n = self.f.with_suffix('.new'); n.write_text(json.dumps(all)); n.replace(self.f)
    def got(self): return [g[1] for g in self.ph.got if g[1].get('op') == 'answer' and g[1].get('text') != 'ready']
    def opens(self): self.h.does('g', 200); self.h.does('\r', 700); return until(self.h, lambda: self.st().get('screen') == 'entry')
    def page(self, code): return next((p.read_text() for p in (self.d / '.pages').glob(f'*{code}*.md')), '')
    def shows(self): return (self.d / '.shown.txt').read_text()
    def look(self, what): len(sys.argv) > 1 and self.h.shot(sys.argv[1] + f'-{what}.png')
right = lambda g, a, n: (g['name'], g['text'], base64.b64decode(g['data']).decode()) == (a['code'], str(n), a['text'])

def all_of_them():
    f = Floor('all', FOUR); h = f.h; ok('the same question in four sessions is one card', f.st().get('entries') == '1' and '4 sessions: go on from a summary?' in f.shows(), (f.st(), f.shows()[:400])); f.opens(); f.look('four')
    for k in ('1', '2', 'y', 'n', A + '1', A + '3'): h.does(k, 300)
    ok('no number answers, and no plain key', not f.got() and f.st().get('screen') == 'entry', (f.got(), f.st())); h.does(A, 400); f.look('lit'); keys = f.st().get('keys', ''); ok('with C-a there are only yes and no', 'y_send_yes' in keys and 'n_send_no' in keys and '1_' not in keys, keys); h.does('x', 200)
    h.does(A + 'y', 900); until(h, lambda: len(f.got()) == 4); g = f.got(); ok('yes is the summary, for each with its own code and its own words', len(g) == 4 and all(right(x, a, 1) for x, a in zip(g, FOUR)) and not any('yes' in x for x in g), g)
    ok('and the list is there', until(h, lambda: f.st().get('screen') == 'overview'), f.st()); f.put([]); ok('from which it goes', until(h, lambda: 'go on from a summary' not in f.shows()), f.shows()[:300]); h.kill()
def a_no():
    f = Floor('no', FOUR[:1]); h = f.h; ok('one session has its name in the title', 'docs: go on from a summary?' in f.shows(), f.shows()[:300]); f.opens(); f.look('alone'); h.does(A + 'n', 900); until(h, f.got); g = f.got(); ok('no is the whole session', len(g) == 1 and right(g[0], FOUR[0], 2), g)
    f.put([]); until(h, lambda: 'go on from' not in f.shows()); late = asks('z9', 'harbour', '5h', '90k tokens'); f.put([late]); until(h, lambda: 'harbour: go on from' in f.shows()); f.opens(); h.does(A + 'y', 900); ok('another session that asks later gets its own answer', until(h, lambda: len(f.got()) == 2) and right(f.got()[1], late, 1), f.got()); h.kill()
def alone():
    f = Floor('alone', FOUR[:1]); h = f.h; f.opens(); f.put(FOUR[:2]); ok('while one reads a second session may come to the same card', until(h, lambda: '2 sessions' in f.shows()) and f.st().get('screen') == 'entry', (f.st(), f.shows()[:300]))
    f.ph.reply = {'ok': False, 'err': 'the question has changed'}; h.does('\x7f', 500); f.opens(); h.does(A + 'y', 900); ok('what ph refuses is said, and stays', until(h, lambda: 'not sent' in f.shows()), f.shows()[:300]); h.kill()
def others():
    trust = [('Use this and all future servers', False, True), ('Use this server', False, True), ('Continue without', False, True)]; went = hand.TMP / 'options-went'; went.unlink(missing_ok=True); cli = hand.TMP / 'options-ph'; cli.write_text(f'#!/bin/sh\n[ "$1" = focus ] && echo "$2" >> {went}\nexit 0\n'); cli.chmod(0o755)
    new = {**asks('e5', 'garden', '', '', trust, 'servers', '  New server found in this project: lamps'), 'options': [], 'same': ''}; # so ph gives it, and a login too
    f = Floor('others', [*FOUR[:2], new, {**new, 'code': 'f6', 'pane': 'till', 'name': 'till'}], PH_BIN=str(cli)); h = f.h; ok('what no yes or no answers is a card for each session', f.st().get('entries') == '3', f.shows()[:500])
    def to(code): h.does('g', 200); [h.does('j', 200) for _ in range(4) if code not in f.st().get('id', '')]; return code in f.st().get('id', '')
    went_to = lambda: went.read_text().split() if went.exists() else []
    ok('it is in the list', to('e5'), f.st()); h.does('y', 300); h.does('n', 300); ok('no plain key does anything', not f.got() and not went_to(), (f.got(), went_to())); h.calm(); h.does('\r', 700); f.look('servers')
    page = f.shows(); ok('Enter opens it, and both say what they do', f.st().get('screen') == 'entry' and 'Opens its tab, where you choose. Nothing is answered from here.' in page and 'Nothing is pressed. The card moves down to Open, and the session goes on waiting.' in page, (f.st(), page[:900]))
    h.does(A, 400); keys = f.st().get('keys', ''); ok('the keys say the same', 'y_open_its_tab' in keys and 'n_move_it_down' in keys, keys); h.does('x', 200); h.does(A + 'y', 700); ok('yes opens its tab, and ph gets no answer', until(h, went_to) and went_to() == ['garden'] and not f.got(), (went_to(), f.got(), f.st()))
    if f.st().get('screen') != 'entry': to('e5'); h.calm(); h.does('\r', 700)
    h.does(A + 'n', 900); ok('no goes back to the list, and ph gets no answer', until(h, lambda: f.st().get('screen') == 'overview') and not f.got() and went_to() == ['garden'], (f.st(), f.got(), went_to())); kept = lambda: (f.d / '.low').read_text() if (f.d / '.low').exists() else ''
    ids = lambda: [h.does('g', 200)] and [f.st().get('id', '')] + [(h.does('j', 200), f.st().get('id', ''))[1] for _ in range(2)]; ok('it stands last now, and is remembered', 'e5' in ids()[-1] and 'e5' in kept(), (ids(), kept())); f.look('down')
    top = lambda: (f.d / '.order').read_text().split()[:5]
    f.put([*FOUR[:2], {**new, 'code': 'g7', 'since': 5000}, {**new, 'code': 'f6', 'pane': 'till', 'name': 'till'}]); ok('its next question is not moved down', until(h, lambda: any('g7' in i for i in ids()) and any('g7' in i for i in top())) and 'g7' not in kept(), (ids(), kept(), top())); h.kill()
def pairs():
    """The very lines that ph names. The screen of the first shows no names, so ph names no yes."""
    line = lambda n, w, lasting=False, **more: {'n': n, 'words': w, 'marked': n == 1, 'recommended': False, 'lasting': lasting, **more}
    one = lambda code, pane, text, *o: {**asks(code, pane, '', '', [], '', '  ' + text), 'options': list(o)}
    hooks = one('h8', 'garden', '3 hooks need review before they can run', line(1, 'Review hooks'), line(2, 'Trust all and continue', True), line(3, "Continue without trusting (hooks won't run)", **{'is': 'no'}))
    hooks['note'] = 'ph gave this session no hook of its own.'
    server = one('k9', 'till', 'New server found in this project: lamps', line(1, 'Use this server', True, **{'is': 'yes'}), line(2, 'Continue without using this server', **{'is': 'no'}), line(3, 'Use this and all future servers', True))
    twice = one('m2', 'attic', 'Which lamp is it?', line(1, 'The round one', **{'is': 'yes'}), line(2, 'The long one', **{'is': 'yes'}), line(3, 'None', **{'is': 'no'}))
    went = hand.TMP / 'pairs-went'; went.unlink(missing_ok=True); cli = hand.TMP / 'pairs-ph'; cli.write_text(f'#!/bin/sh\n[ "$1" = focus ] && echo "$2" >> {went}\nexit 0\n'); cli.chmod(0o755)
    cut = {**one('p4', 'cellar', 'New server found in this project: lam', line(1, 'Use this server', **{'is': 'yes'}), line(2, 'Continue without', **{'is': 'no'})), 'cut': True}
    f = Floor('pairs', [hooks, server, twice], PH_BIN=str(cli)); h = f.h; until(h, lambda: f.st().get('entries') == '3')
    def opens(code): h.does('g', 200); [h.does('j', 200) for _ in range(4) if code not in f.st().get('id', '')]; h.calm(); h.does('\r', 700); return f.shows()
    page = opens('k9'); f.look('server'); ok('both have the line of the screen, and the one that is remembered says so', "Answers: Use this server. It won't ask again." in page and 'Answers: Continue without using this server' in page and page.count("It won't ask again.") == page.count("Use this server. It won't ask again."), page[:900])
    h.does(A + 'y', 900); ok('yes goes to ph with its number and the whole text', until(h, f.got) and len(f.got()) == 1 and right(f.got()[0], server, 1), f.got()); f.put([hooks, twice]); until(h, lambda: f.st().get('entries') == '2')
    page = opens('h8'); f.look('hooks'); ok('without a yes from ph Yes opens the tab, and No has its line', 'Opens its tab, where you choose.' in page and "Answers: Continue without trusting (hooks won't run)" in page, page[:900])
    ok('what ph adds of its own stands there as that', 'ph adds: ph gave this session no hook of its own.' in f.page('h8').replace('*', '') and 'ph adds' not in f.page('m2'), f.page('h8')[:700])
    h.does(A + 'y', 700); ok('so yes is no answer', until(h, went.exists) and went.read_text().split() == ['garden'] and len(f.got()) == 1, f.got()); f.st().get('screen') == 'entry' or opens('h8'); h.does(A + 'n', 900); ok('and no goes to ph with its number', until(h, lambda: len(f.got()) == 2) and right(f.got()[1], hooks, 3), f.got())
    f.put([twice]); until(h, lambda: f.st().get('entries') == '1'); page = opens('m2'); ok('2 of one kind are no pair', 'Answers:' not in page and 'Opens its tab, where you choose.' in page, page[:900]); h.does(A + 'n', 900); ok('and nothing of it goes to ph', len(f.got()) == 2, f.got())
    f.put([cut]); until(h, lambda: 'p4' in f.shows() or 'cellar' in f.shows()); page = opens('p4'); ok('where it is cut Yes opens the tab, whatever ph names', 'Answers: Use this server' not in page and 'Opens its tab, where you choose.' in page and 'Answers: Continue without' in page, page[:900]); h.does(A + 'y', 700); ok('and nothing goes to ph', len(f.got()) == 2, f.got()); h.kill()
    # 1 card of the phantom for 2 sessions whose lines are not the same: neither line stands for both.
    f = Floor('differ', [server, {**server, 'code': 'q5', 'pane': 'attic', 'name': 'attic', 'options': [line(1, 'Use it for good', True, **{'is': 'yes'}), line(2, 'Not now', **{'is': 'no'})]}], PH_BIN=str(cli)); h = f.h
    (f.d / 'asks').mkdir(exist_ok=True); (f.d / 'asks/till+attic.md').write_text('# May both use their new server?\n\nBoth ask for one.\n'); ok('the phantom makes 1 card of 2', until(h, lambda: f.st().get('entries') == '1', 12), f.st()); f.opens(); page = f.shows(); ok('its Yes and No name no line that only 1 of them has', 'Answers:' not in page and 'Opens its tab, where you choose.' in page, page[:900]); h.does(A + 'y', 700); f.st().get('screen') == 'entry' or f.opens(); h.does(A + 'n', 900); ok('and nothing goes to ph', not f.got(), f.got()); h.kill()
def hooks():
    """The hooks card of Codex, each hook whole in its text and a yes from ph. If a hook changes after the yes, ph gives the question again, and that needs a yes of its own."""
    text = lambda last: '  Hooks need review\n  3 hooks need review before they can run\n\n' + '\n'.join(f'  Event: {e}\n  Matcher: Bash\n  Source: /garden/.codex/hooks.json\n  Command: {c}\n  Mode: sync\n  Timeout: 60\n  Trust: new\n' for e, c in (('PreToolUse', 'python3 count.py --lamps ' + 'long ' * 40 + 'end-of-first'), ('PostToolUse', 'sh tidy.sh'), ('Stop', last)))
    line = lambda n, w, is_, lasting=False: {'n': n, 'words': w, 'marked': n == 1, 'recommended': False, 'lasting': lasting, 'is': is_}
    card = lambda text, yes='yes', note='': {**asks('h8', 'garden', '', '', [], ''), 'agent': 'codex', 'text': text, 'note': note, 'options': [line(2, 'Trust all and continue', yes, True), line(3, "Continue without trusting (hooks won't run)", 'no')]}
    first, other = card(text('sh bell.sh')), card(text('sh horn.sh'), note='A hook has changed since your yes, so nothing was pressed.')
    f = Floor('hooks', [first], PH_BIN='/usr/bin/true', PH_ANSWERS=str(hand.TMP / 'options-hooks/answers.json')); h = f.h; f.opens(); f.look('trust'); page = f.shows()
    ok('Yes and No stand before the words of the question', -1 < page.find('Answers: Trust all and continue') < page.find('part 1: Question') < page.find('part 2: On the screen') and -1 < page.find('Answers: Continue without trusting') < page.find('part 1: Question') and 'Matcher:' in f.page('h8'), page[:900]); ok('each hook is there to its end', all(w in f.page('h8') for w in ('end-of-first', 'sh tidy.sh', 'sh bell.sh')), f.page('h8')[:1500])
    h.does(A + 'y', 900); ok('yes on the card answers it, with the number and all that it trusts', until(h, f.got) and len(f.got()) == 1 and right(f.got()[0], first, 2), f.got()); f.put([]); until(h, lambda: 'Hooks need review' not in f.shows())
    f.put([other]); ok('with another hook it is open again, though its code is the same', until(h, lambda: 'Hooks need review' in f.shows() and f.st().get('entries') == '1'), f.shows()[:500]); f.opens(); ok('and says why, with the hook as it is now', 'A hook has changed since your yes' in f.page('h8') and 'sh horn.sh' in f.page('h8') and 'sh bell.sh' not in f.page('h8'), f.page('h8')[:1500]); ok('nothing has gone out by itself', len(f.got()) == 1, f.got())
    h.does(A + 'y', 900); ok('a yes to it is one to the new text', until(h, lambda: len(f.got()) == 2) and right(f.got()[1], other, 2) and f.got()[1].get('id') != f.got()[0].get('id'), f.got()); f.put([]); until(h, lambda: 'Hooks need review' not in f.shows())
    f.put([card(text('sh drum.sh'), '', "ph can't read what a yes would trust here, so Yes opens the tab.")]); until(h, lambda: 'Hooks need review' in f.shows()); f.opens(); page = f.shows(); ok('where ph names no yes, Yes opens the tab and the sentence says why', 'Opens its tab, where you choose.' in page and "ph can't read what a yes would trust here" in f.page('h8'), page[:900]); h.does(A + 'y', 700); ok('and ph gets no answer', len(f.got()) == 2, f.got()); h.kill()
CASES = {'all': all_of_them, 'no': a_no, 'alone': alone, 'others': others, 'pairs': pairs, 'hooks': hooks}
if __name__ == '__main__':
    if case := os.environ.get('CASE'): CASES[case](); sys.exit(bool(bad))
    def one(c): r = subprocess.run([sys.executable, __file__, *sys.argv[1:]], env={**os.environ, 'CASE': c}, capture_output=True, text=True); print((r.stdout + r.stderr[-900:]).strip(), flush=True); return c if r.returncode else None
    with ThreadPoolExecutor(3) as ex: bad = [c for c in ex.map(one, CASES) if c]
    print('failed:', ', '.join(bad) if bad else 'none'); sys.exit(bool(bad))

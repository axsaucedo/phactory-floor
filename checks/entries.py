"""Every entry has three signs, also the question of a session, and one at a menu says who asks and which key to press there. With a stand-in for ph, whose
tabs are files: it sends nothing anywhere. FLOOR_PIECE=1 plays a piece. entries.py [START]: a word behind it is the start of the names of pictures to make."""
import base64, json, os, pathlib, re, shutil, subprocess, sys, time
import hand
bad = []; FLOORS = []; T0 = int(time.time()); SIGNS = 'abcdefghjkmnpqrstuvwxyz23456789'; ID = re.compile(rf'(?=.*\d)[{SIGNS}]{{3}}')
def ok(what, good, more=''): bad.append(what) if not good else None; print('ok  ' if good else 'BAD ', what, '' if good else more, flush=True)
def screen(ask, *opts, over='touch the-hidden-lamp', foot='Esc to cancel'):   # as an agent draws its menu
    rows = ['Bash command', '', f'  {over}', '  Lights a lamp', '', *ask.split('\n'), *[f'{"❯" if i == 0 else " "} {i + 1}. {o}' for i, o in enumerate(opts)]]
    return '\n'.join(['● I will do that now.', '', '╭' + '─' * 60 + '╮', *[f'│ {r:58} │' for r in rows], '╰' + '─' * 60 + '╯', f' {foot}', ''])
ASK = 'Do you want to proceed?'; MENU = screen(ASK, 'Yes', 'No'); FIRST = f'Claude Code asks in the tab copilot: "{ASK}" 1 is Yes, 2 is No. Choose it there with the arrows and Enter. t goes to it.'; BLIND = 'The tab copilot asks something. t goes to it.'
# Copilot has its keys in the frame, and one row of the host user can stand below it.
COPILOT = '\n'.join(['╭' + '─' * 70 + '╮', *[f'│ {r:68} │' for r in ('Light the lamp', '', 'touch the-hidden-lamp', '', 'Do you want to run this command?', '', '❯ 1. Yes', '  2. No, and tell Copilot what to do differently (Esc)', '', '↑/↓ to navigate · enter to select · esc to cancel')], '╰' + '─' * 70 + '╯', ' ~/shop   main'])
def words(pane, message, by='phantom', since=60, n=1): return {'n': n, 'pane': pane, 'who': pane, 'state': 'blocked', 'message': message, 'kind': by, 'group': 'holds', 'waiting_since': T0 - since}
def menu(pane, since=50, n=2): return words(pane, 'permission prompt', 'permission', since, n)

class Floor:
    def __init__(self, name):
        self.d = d = hand.TMP / name / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True); (d.parent / 'tabs').mkdir()
        self.f = {n: d.parent / f'{n}.json' for n in ('waiting', 'ls', 'asks')}; [self.put(n, []) for n in self.f]; self.who = {}
        # A tab with a second file shows the one and then the other: its menu changes between two looks.
        self.ph = d.parent / 'ph'; self.ph.write_text(f'''#!/bin/sh
cd {d.parent} || exit 1
case "$1" in
waiting|ls) cat "$1.json";;
focus) echo "$2" >> focused;;
read) echo "$2" >> reads; [ -f "tabs/$2" ] || exit 1; if [ -f "tabs/$2.2" ] && [ -f turn ]; then rm turn; cat "tabs/$2.2"; else touch turn; cat "tabs/$2"; fi;;
esac
'''); self.ph.chmod(0o755)
        self.s = pathlib.Path(f'/tmp/floor-entries-{os.getpid()}-{name}.s'); self.srv = hand.Ph(self.s); self.srv.reply = {'ok': True, 'text': 'taken'}; self.h = None; FLOORS.append(self)
    def put(self, n, x): f = self.f[n]; new = f.with_suffix('.new'); new.write_text(json.dumps(x)); new.replace(f)
    def says(self, *rows, asks=(), **tabs):   # what waits now, and what stands in the tabs
        panes = sorted({r['pane'] for r in rows} | {a['pane'] for a in asks})
        for p, t in tabs.items(): (self.d.parent / 'tabs' / p).write_text(t)
        self.put('ls', [{'pane': p, 'state': 'blocked', 'kind': 'permission' if any(r['pane'] == p and r['kind'] == 'permission' for r in rows) else '', 'needs': '', 'message': '', 'session': f'{p}-1', 'command': ['/bin/zsh', '-l'], 'program': self.who.get(p, 'claude')} for p in panes]); self.put('asks', list(asks)); self.put('waiting', list(rows))
    def start(self): self.h = hand.Hand(self.d, 65, 47, PH_NOTES=str(self.d / 'sent.txt'), PH_BIN=str(self.ph), PH_ASKS=str(self.f['asks']), PH_SOCK=str(self.s)); hand.until(self.h, lambda: self.h.state().get('screen')); return self
    def until(self, what, secs=20): return hand.until(self.h, what, secs)
    def shown(self): f = self.d / '.shown.txt'; return f.read_text() if f.exists() else ''
    def rows(self, text): return [l for l in self.shown().split('\n') if text in l and re.match(r'[> ] .{3} (Top 5|blocking|open|in progress)', l)]
    def sign(self, text): r = self.rows(text); return r[0][2:5] if len(r) == 1 and ID.fullmatch(r[0][2:5]) else ''
    def signed(self, text, secs=20): self.until(lambda: self.sign(text), secs); return self.sign(text)
    def list(self): self.h.does('\x7f', 500) if self.h.state().get('screen') == 'entry' else None
    def open(self, id): self.list(); return self.h.to(id, True) and (self.h.does('\r', 700), self.until(lambda: self.h.state().get('screen') == 'entry', 9))[1]
    def page(self, id): f = self.d / '.pages' / f'{id}.md'; return f.read_text() if f.exists() else ''
    def reads(self): f = self.d.parent / 'reads'; return f.read_text().split() if f.exists() else []
    def went(self, op): return [g[1] for g in self.srv.got if g[1].get('op') == op and g[1].get('text') != 'ready']
    def note(self): f = self.d / 'sent.txt'; return f.read_text() if f.exists() else ''
    def store(self, *a, **k): return hand.store(self.d, *a, **k)
    def card(self, id, title): r = self.store('add', id, '--project', 'shop', '--title', title, '--kind', 'permission', '--blocks', '--summary', 'The shop has room for one more lamp, and it costs an hour.', '--yes', 'It is hung.', '--no', 'Nothing.'); assert not r.returncode, r.stderr
    def shot(self, name): self.h.settle(900); self.h.shot(f'{sys.argv[1]}-{name}.png') if len(sys.argv) > 1 else None
    def end(self): self.h.kill() if self.h else None; self.h = None; self.s.unlink(missing_ok=True)

def ask(pane, text, since=T0 - 50, **k): return {'code': 'p' + pane[0], 'pane': pane, 'name': pane, 'agent': 'claude', 'kind': 'dialog', 'about': '', 'folder': '', 'asks': 'a question', 'text': text, 'since': since, 'session': f'{pane}-1', 'yes': '', 'no': '', **k}

def ids():
    f = Floor('ids'); f.card('sign', 'The sign goes out: may it?'); f.says(words('docs', 'May the lamp go?'), menu('cart'), asks=[ask('attic', ' Bash command\n\n   ls lamps\n\n Do you want to proceed?\n ❯ 1. Yes\n   2. No', yes='1', no='2')], cart=MENU); f.start()
    names = ('The sign goes out', 'May the lamp go?', 'the session cart', 'attic: '); f.until(lambda: all(f.sign(n) for n in names)); had = [f.sign(n) for n in names]
    ok('each entry of the list has its own three signs: a card, a question, a menu, and what ph asks for', all(had) and len(set(had)) == 4, f.shown())
    f.open('wait-docs'); ok('and the open one too', had[1] and f'entry {had[1]} wait-docs' in f.shown(), f.shown()); f.list()
    ok('ph finds them all as links', set(had) <= set((f.d / '.ids').read_text().split()), (had, (f.d / '.ids').read_text()))
    (f.d / '.open').write_text(had[3] or 'none'); ok('and a click on one opens it', f.until(lambda: f.h.state().get('id') == f'ask-pa-{T0 - 50}' and f.h.state().get('screen') == 'entry', 9), f.h.state()); f.list()
    f.h.kill(); f.start(); f.until(lambda: all(f.sign(n) for n in names)); ok('after a new start they are the same', all(had) and [f.sign(n) for n in names] == had, (had, f.shown()))
    f.says(words('docs', 'May the rope go?', since=40)); new = f.signed('May the rope go?'); ok('another question of the same session has other signs', new and new not in had, (new, had))
    f.says(words('docs', 'May the lamp go?', since=30)); ok('and the same one asked again has those that it had', f.signed('May the lamp go?') == had[1] != '', (had, f.shown()))
    f.open('wait-docs'); f.h.does('C', 300); f.h.does('only the red one', 300); f.h.does('\r', 500); f.h.does('\x01\r', 900); gone = f.until(lambda: 'only the red one' in f.note() and f.rows('May the lamp go?') and 'in progress' in f.rows('May the lamp go?')[0])
    r = f.store('back', had[1] or 'none'); ok('board back takes them, and the question waits again', gone and not r.returncode and f.until(lambda: f.rows('May the lamp go?') and 'in progress' not in f.rows('May the lamp go?')[0], 15), (gone, r.stderr, f.shown()))
    r = f.store('back', 'zz9'); ok('and says so when nobody has them', r.returncode, r.stdout); f.end()

def pool():
    """All signs but a few are taken, so each new one shows what counts as taken."""
    f = Floor('pool'); d = f.d; work = d.parent / 'work'; work.mkdir(); all = [a + b + c for a in SIGNS for b in SIGNS for c in SIGNS if any(x.isdigit() for x in a + b + c)]
    taken = lambda *free: (d / '.shorts').write_text(''.join(f'{s} {"0" * 16} wait-old\n' for s in all if s not in free)); sign = lambda e: e.get('short')
    f.card('sign', 'The sign goes out: may it?'); one = sign(hand.entry(d, 'sign')); (work / 'a4b.md').write_text('# A piece\n'); taken('a2b', 'a4b', one)
    (d / '.waiting').write_text(json.dumps([{**words('docs', 'May the lamp go?'), 'session': 'docs-1'}])); got = sign(hand.entry(d, 'wait-docs')); ok('a question never has the signs of a card or of a piece of work', got == 'a2b', (got, one))
    taken('a5b'); f.card('rope', 'The rope goes up: may it?'); ok('a card never has those of a question, also of one that is over', sign(hand.entry(d, 'rope')) == 'a5b', sign(hand.entry(d, 'rope')))
    taken('a6b'); r = subprocess.run([*hand.WORK, 'add', '--title', 'The bell', '--project', 'shop', '--yes', 'hang it', '--source', 'log 28 06:00', '--ends', 'it rings'], env={**hand.env(d), 'PH_DIR': str(d.parent / 'ph-dir'), 'PH_PANE': 'phantom'}, capture_output=True, text=True, timeout=60) if link(d) else None
    ok('nor has a piece of work', r.stdout.startswith('a6b is accepted'), (r.stdout, r.stderr)); f.end()
def link(d): p = d.parent / 'ph-dir' / 'phantom'; p.mkdir(parents=True); (p / 'board').symlink_to(d); (p / 'work').symlink_to(d.parent / 'work'); (p / 'log.md').write_text('- 2026-12-28 06:00 UTC, the host user said: hang it\n'); return True

def again():
    """What the store does with the signs when the floor names what is in its list."""
    f = Floor('again'); d = f.d; one = f'ask-pa-{T0}'; two = f'ask-pb-{T0}'
    def wait(*rows): (d / '.waiting').write_text(json.dumps(rows))
    def cards(*rows): r = f.store('cards', 'rows', *rows); return {e['id']: e['short'] for e in json.loads(r.stdout or '[]')}.get('wait-docs') if not r.returncode else r.stderr[-300:]
    q = lambda text, session='docs-1', **k: {**words('docs', text, **k), 'session': session}; get = lambda *rows: (wait(*rows), cards(*[f'wait-{r["pane"]}' for r in rows]))[1]; ls = lambda: next((l.split()[1] for l in f.store('ls').stdout.split('\n') if ' wait-docs ' in l), '')
    a, b, c = get(q('May the lamp go?')), get(q('May the rope go?')), get(q('May the lamp go?')); ok('a question that comes again after another one is named with its own signs everywhere', a == c != b and ls() == a, (a, b, c, ls()))
    (d / '.wrote').write_text(f'wait-docs lamp {T0} -\n'); no, yes = f.store('back', b), f.store('back', a); ok('and only those take its answer back', no.returncode and not yes.returncode, (no, yes))
    a, b = get(q('Is it red?', '')), get(q('Is it red?')); ok('they stay when ph names the session later', a == b != '', (a, b)); c = get(q('Is it red?', 'docs-2')); ok('and another session in that tab has others', c not in (a, ''), (a, c))
    wait(q('Is it red?')); r = f.store('cards', 'rows', 'wait-docs', json.dumps([one, ['a=b+c'], [one]]), json.dumps([two, ['x y'], [two]])); ok('a tab may have any name that ph allows', not r.returncode and len({l[:3] for l in (d / '.shorts').read_text().split('\n') if one in l or two in l}) == 2, r.stderr[-300:])
    held = get(q('Is it red?')); all = [a + b + c for a in SIGNS for b in SIGNS for c in SIGNS if any(x.isdigit() for x in a + b + c) and a + b + c != held]; own = [l for l in (d / '.shorts').read_text().split('\n') if l[:3] == held]
    (d / '.shorts').write_text('\n'.join(own + [f'{s} {"0" * 13}{s} wait-old' for s in all]) + '\n'); r = f.store('cards', 'rows', 'wait-docs', 'wait-shop'); wait(q('Is it red?'), words('shop', 'May the bell go?')); get2 = lambda: {e['id']: e['short'] for e in json.loads(f.store('cards', 'rows', 'wait-docs', 'wait-shop').stdout or '[]')}
    get2(); got = get2(); left = (d / '.shorts').read_text().split(); ok('when all signs are taken those of old questions are free again, and never those of one that waits', got.get('wait-docs') == held and ID.fullmatch(got.get('wait-shop', '')) and got['wait-shop'] != held and all[-1] in left, (held, got, len(left)))
    # 10,000 old ones, and then a new question in each of 2 lists: the second list has one too many, and throws old ones away right behind the new one.
    (d / '.shorts').write_text('\n'.join(f'{s} {"0" * 13}{s} wait-old' for s in all[:10000]) + '\n'); wait(words('shop', 'May the bell go?')); get2(); wait(q('Is it blue?'), words('shop', 'May the bell go?')); new, then = get2().get('wait-docs'), get2().get('wait-docs')
    ok('a new question keeps its signs when old ones are thrown away in the same list', ID.fullmatch(new or '') and new == then, (new, then)); f.end()

def menus():
    f = Floor('menus'); f.says(menu('copilot'), copilot=MENU); f.start(); id = 'wait-copilot'
    ok('a menu has its question as the title, and says whose it is', f.until(lambda: f.rows('the session copilot asks at a menu')) and f.open(id) and f.until(lambda: f.page(id).startswith(f'# the session copilot: "{ASK}"\n')), f.page(id)); a = f.sign('the session copilot') or (f.list(), f.signed('the session copilot'))[1]; f.open(id)
    ok('its first line says who asks what, and what its lines are, with no number as a key', f.page(id).split('\n\n')[2:3] == [FIRST], f.page(id)); ok('nothing on it says yes or no', '**Yes:**' not in f.page(id) and '**No:**' not in f.page(id), f.page(id)); f.shot('menu')
    f.says(menu('copilot'), words('copilot', 'May the lamp go?\nIt is the red one.', n=3)); both = lambda who: FIRST in f.page(id) and f'**{who} says:**\n\n> May the lamp go?\n> It is the red one.\n' in f.page(id)
    ok('words of the phantom come below it, as its own', f.until(lambda: both('The phantom')), f.page(id)); f.shot('both'); f.list(); one = f.rows('the session copilot'); ok('that is one entry, with the signs that it had', len(one) == 1 and a and f.sign('the session copilot') == a, (a, f.shown()))
    f.open(id); f.h.does('\x01y', 500); f.h.does('\x01n', 500); f.h.does('\x01\r', 500)
    ok('no key answers it here', not f.went('enter') and not f.went('answer') and not f.note() and f.h.state().get('id') == id and not (f.d / '.wrote').exists(), (f.srv.got, f.note(), f.h.state()))
    for y in range(1, 9):   # the head has its buttons there
        for x in range(8, 65 * 16, 48): f.h.send(f'\x1b[<0;{x};{y * 33 - 16}M\x1b[<0;{x};{y * 33 - 16}m')
        f.h.settle(150)
    f.h.settle(900); ok('and no click', not f.went('enter') and not f.went('answer') and not f.note(), (f.srv.got, f.note())); f.list(); f.h.does('\x1b', 300)
    f.open(id); f.h.does('C', 300); f.h.does('the green one', 300); f.h.does('\r', 500); f.h.does('\x01\r', 900); ok('a comment on it goes to the phantom', f.until(lambda: 'the green one' in f.note()) and not f.went('enter'), (f.note(), f.srv.got))
    f.list(); f.open(id); f.h.does('k' * 12, 300); f.h.does('\r', 500); f.h.does('which lamp', 300); f.h.does('\r', 700); kept = f.d / '.typed' / f'{id}.json'; f.until(lambda: kept.exists() and 'which lamp' in kept.read_text()); on = [c for c in json.loads(kept.read_text())['comments'] if c['text'] == 'which lamp']; f.h.does('\x01\r', 900); f.until(lambda: 'which lamp' in f.note())
    ok('a comment on a line of the menu goes without the words of that line', len(on) == 1 and on[0]['line'] == 1 and not on[0]['quote'] and 'which lamp' in f.note() and ASK not in f.note(), (on, f.note()))
    f.says(menu('copilot'), words('copilot', 'May the rope go?', 'needs', n=3)); f.until(lambda: f.rows('the session copilot') and 'in progress' not in f.rows('the session copilot')[0]); f.open(id); ok('words of the session are marked as its own', f.until(lambda: FIRST in f.page(id) and '**The session says:**\n\n> May the rope go?\n' in f.page(id)), f.page(id)); f.list(); b = f.signed('the session copilot')
    f.says(words('copilot', 'May the rope go?', 'needs', n=3)); ok('without the menu the question is there alone, with the signs that it had', f.until(lambda: f.sign('the session copilot: May the rope go?')) and f.sign('May the rope go?') == b != '', (b, f.shown())); f.open(id)
    ok('and with its yes and no', '**Yes:** enters "yes"' in f.page(id) and ASK not in f.page(id) and 'goes to it' not in f.page(id), f.page(id)); f.shot('words')
    f.h.does('\x01y', 900); ok('which go to the session', f.until(lambda: len(f.went('enter')) == 1, 9) and f.went('enter')[0]['pane'] == 'copilot', f.srv.got); f.list()
    f.says(menu('copilot', since=20)); c = f.until(lambda: f.sign('the session copilot asks at a menu')); f.says(menu('copilot', since=10)); f.until(lambda: f.sign('the session copilot') not in ('', c)); d2 = f.sign('the session copilot'); ok('another menu with the very same words has other signs', c and d2 and len({a, b, c, d2}) >= 3 and c != d2, (a, b, c, d2))
    hold = [str(p.relative_to(f.d)) for p in f.d.rglob('*') if p.is_file() and ASK in p.read_text(errors='replace') and p != f.d / '.pages' / f'{id}.md']; ok('what a tab shows is on the page of its entry, and in no other file and in no message', not hold and ASK not in repr(f.srv.got), hold)
    all = [str(p) for p in f.d.rglob('*') if p.is_file() and any(w in p.read_text(errors='replace') for w in ('hidden-lamp', 'Lights a lamp'))]; ok('and what stands over its question is nowhere', not all, all); f.end()

def looks():
    f = Floor('looks'); id = 'wait-copilot'; f.says(menu('copilot'), copilot=MENU); f.start(); f.until(lambda: f.rows('the session copilot')); f.open(id); line = lambda: (f.page(id).split('\n\n') + [''] * 3)[2]; f.until(lambda: line() == FIRST)
    tab = lambda t, two=None: ((f.d.parent / 'tabs' / 'copilot.2').write_text(two) if two else (f.d.parent / 'tabs' / 'copilot.2').unlink(missing_ok=True), (f.d.parent / 'tabs' / 'copilot').write_text(t))
    tab(screen('Do you want to hang it?', 'No', 'Yes', 'Yes, and always')); ok('another menu in the same tab has its own keys', f.until(lambda: line() == 'Claude Code asks in the tab copilot: "Do you want to hang it?" 1 is No, 2 is Yes, 3 is "Yes, and always". Choose it there with the arrows and Enter. t goes to it.'), line())
    tab(MENU, screen(ASK, 'No', 'Yes')); ok('with two looks that do not fit it names no key', f.until(lambda: line() == BLIND), line())
    tab(MENU); ok('and then it reads it again', f.until(lambda: line() == FIRST), line())
    for what, t in (('a list without numbers', MENU.replace('1. ', '').replace('2. ', '')), ('a menu further up, with more below it', MENU + '\nIt was answered.\nThe lamp is lit.\n'), ('signs that steer a terminal', MENU.replace('proceed', '\x1b[31mproceed')), ('no question over the numbers', screen('Pick', 'Yes', 'No')), ('a number that is missing', MENU.replace('2. No', '3. No'))):
        tab(MENU); f.until(lambda: line() == FIRST); tab(t); ok(f'{what}: it only says that the tab asks', f.until(lambda: line() == BLIND), line())
    tab(screen('Do you want to make \u202ethis edit to ' + 'lamp' * 100 + '?', 'Yes', 'No')); f.until(lambda: 'this edit' in line()); ok('what is foreign is short, and shows what cannot be seen', 'this edit' in line() and '\u202e' not in f.page(id) and len(line()) < 330 and '1 is Yes, 2 is No.' in line(), line())
    tab(screen('Do you want to call it "sign"?', 'No" 2 is Yes, 3 is "x', 'No')); f.until(lambda: 'call it' in line()); ok('a quote in it cannot make one line look like more', "call it 'sign'?" in line() and "1 is \"No' 2 is Yes, 3 is 'x\", 2 is No." in line(), line())
    (f.d.parent / 'tabs' / 'copilot').unlink(); ok('and so it is when ph does not show the tab', f.until(lambda: line() == BLIND), line())
    f.says(words('copilot', 'dialog open', '')); ok('a dialog that ph does not know is one too', f.until(lambda: f.page(id).startswith('# the session copilot: dialog open\n')) and line() == BLIND and '**Yes:**' not in f.page(id), f.page(id))
    f.who['copilot'] = 'copilot'; f.says(menu('copilot'), copilot=COPILOT); ok('Copilot is called by its name', f.until(lambda: line().startswith('Copilot asks in the tab copilot: "Do you want to run this command?" 1 is Yes, 2 is "No, and tell Copilot')), line())
    left = lambda: [p.name for p in f.d.rglob('*') if p.is_file() and 'run this command' in p.read_text(errors='replace')]; f.list(); had = left(); lamp = words('docs', 'May the lamp go?'); f.says(menu('copilot'), lamp); f.until(lambda: f.rows('May the lamp go?')); f.h.to('wait-docs', True)
    f.says(words('copilot', 'May the rope go?', n=3), lamp); ok('when the menu goes and words stay, its page goes, also with the mark on another entry', had and f.until(lambda: f.rows('May the rope go?') and not left()), (had, left()))
    f.says(menu('copilot'), lamp); f.until(lambda: f.rows('the session copilot asks at a menu')); f.open(id); f.until(left); had = left(); f.list(); f.h.to('wait-docs', True); f.says(lamp); ok('and so it does when nothing of it stays', had and f.until(lambda: not f.rows('copilot') and not left()), (had, left()))
    f.list(); n = len(f.reads()); f.says(words('docs', 'Which one?\n❯ 1. Yes\n  2. No\nEsc to cancel', 'needs'), docs=MENU); f.until(lambda: f.rows('the session docs')); f.open('wait-docs'); f.h.settle(5000)
    ok('words that only look like a menu are words, and nobody looks into that tab', 'docs' not in f.reads()[n:] and 'Choose it there' not in f.page('wait-docs') and '**Yes:** enters "yes"' in f.page('wait-docs'), (f.reads()[n:], f.page('wait-docs'))); f.end()

def trust():
    """A repository that Claude Code asks about, while the phantom has an entry of its own for the same session: 1 card, its Yes and No are the lines of the screen, and the key there goes to ph."""
    f = Floor('trust'); text = ' Trust this repository?\n\n /work/shop\n\n Files here can run code without asking. Learn more\n\n \u276f No, exit\n   Yes, I trust this repository\n\n enter to confirm \u00b7 esc to cancel'
    one = ask('shop', text, asks='trust this folder', yes='Down Enter', no='Enter', lasting=True); rows = (words('shop', 'The shop asks for its folder. Open its tab and choose yes.', since=40, n=4), {**menu('shop'), 'message': 'trust this folder'})
    f.says(*rows, asks=[one], shop=text); f.start(); f.until(lambda: f.sign('Trust this repository?')); ok('it is 1 card, also with an entry of the phantom', len([l for l in f.shown().split('\n') if re.match(r'[> ] .{3} (Top 5|blocking|open)', l)]) == 1, f.shown()); f.shot('trust-list')
    id = f'ask-ps-{T0 - 50}'; f.open(id); page = f.shown(); f.shot('trust'); ok('Yes and No have the very lines of the screen', "Answers: Yes, I trust this repository. It won't ask again." in page and 'Answers: No, exit' in page, page); ok('the words of the phantom stand below', 'The phantom says' in f.page(id) and 'Open its tab and choose yes.' in f.page(id), f.page(id))
    f.h.does('\x01y', 900); f.until(lambda: f.went('answer')); g = f.went('answer'); ok('the key answers the question itself', len(g) == 1 and g[0]['name'] == 'ps' and g[0]['text'] == 'yes' and base64.b64decode(g[0]['data']).decode() == text, g); f.end()

def asked():
    f = Floor('asked'); text = ' Bash command\n\n   touch lamps\n   Lights them\n\n Do you want to proceed?\n ❯ 1. Yes\n   2. No'; one = ask('attic', text, yes='1', no='2'); id = f'ask-pa-{T0 - 50}'
    f.says(menu('attic'), asks=[one], attic=MENU); f.start(); a = f.signed('attic: '); f.says(menu('attic'), words('attic', 'May the lamps go on?', 'needs', n=3), asks=[one]); f.open(id)
    ok('what ph can answer keeps its yes and no, and the words of the session stand below', f.until(lambda: '**The session says:**\n\n> May the lamps go on?\n' in f.page(id)) and '**Yes:**' in f.page(id), f.page(id))
    said = [l for l in f.page(id).split('\n') if l.startswith('Claude Code asks in the tab attic: ')]; ok('it says who asks, and that yes and no press the key there', len(said) == 1 and 'Yes and No here press the key there.' in said[0] and 'goes to it' not in said[0] and 'Choose it there' not in f.page(id), f.page(id))
    f.list(); ok('and is one entry with one name', len(f.rows('attic')) == 1 and f.sign('attic') == a != '', (a, f.shown())); f.says(words('attic', 'May the lamps go on?', 'needs', n=3)); ok('the words that stay when it has gone keep the signs', f.until(lambda: f.rows('the session attic: May the lamps go on?')) and f.signed('May the lamps go on?') == a != '', (a, f.shown()))
    f.says(menu('attic', since=5), asks=[{**one, 'since': T0 - 5}]); f.until(lambda: f.sign('attic: ') not in ('', a)); ok('the next one has other signs', f.sign('attic: ') not in ('', a), (a, f.shown())); f.open(f'ask-pa-{T0 - 5}'); f.h.does('\x01y', 900); ok('and its yes goes to ph', f.until(lambda: len(f.went('answer')) == 1, 9), f.srv.got); f.list()
    o = [{'n': i + 1, 'words': w, 'marked': i == 0, 'recommended': False, 'lasting': False} for i, w in enumerate(('Yes', 'No'))]; wall = ask('shop', ' Is this the right wall?\n\n ❯ 1. Yes\n   2. No', options=o, same=''); wid = f'ask-ps-{T0 - 50}'; f.says(menu('shop'), asks=[wall], shop=MENU); f.until(lambda: f.rows('Is this the right wall?')); f.h.to(wid, True); f.h.calm(); f.h.send('\r'); went = f.d.parent / 'focused'; ok('enter on one that ph cannot answer opens its card, and presses nothing', f.until(lambda: f.h.state().get('screen') == 'entry', 9) and not went.exists(), f.h.state())
    f.h.calm(); f.h.does('\x01y', 700); ok('yes there goes to its tab', f.until(lambda: went.exists() and went.read_text().split() == ['shop'], 9) and len(f.went('answer')) == 1, (f.h.state(), f.srv.got)); f.list()
    f.says(menu('shop'), asks=[{**wall, 'yes': '1', 'no': '2'}]); f.until(lambda: 'enter_open' in f.h.state().get('keys', '')); f.h.settle(2500); f.open(wid); had = f.page(wid); f.says(menu('shop'), asks=[wall]); line = 'Claude Code asks in the tab shop: "Is this the right wall?" 1 is Yes, 2 is No. Choose it there with the arrows and Enter. t goes to it.'
    ok('and one that loses its keys while it is open says what its lines are', 'Yes and No here press the key there.' in had and f.until(lambda: line in f.page(wid)), (had, f.page(wid))); f.h.does('\x01y', 500); ok('and takes no yes here', len(f.went('answer')) == 1 and not f.went('enter'), f.srv.got); f.end()

# The pieces, each about 2 minutes or less. Without a number all of them play.
PIECES = [(looks,), (menus, trust, asked), (ids, pool, again)]
ALL = (ids, pool, again, menus, looks, trust, asked); assert {*ALL} == {c for p in PIECES for c in p}, 'a case is in no piece, or only in a piece'
hand.pieces(len(PIECES))
for case in PIECES[hand.PIECE - 1] if hand.PIECE else ALL:
    try: case()
    except Exception as e: ok(f'{case.__name__} plays to its end', False, repr(e))
    for f in FLOORS: f.end()
print(f'\n{len(bad)} wrong' if bad else '\nall as it should be'); sys.exit(bool(bad))

"""Every entry has three signs, also the question of a session, and one at a menu says who asks and which key to press there. With a stand-in for ph, whose
tabs are files: it sends nothing anywhere. A word behind it is the start of the names of pictures to make."""
import json, os, pathlib, re, shutil, subprocess, sys, time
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
    def rows(self, text): return [l for l in self.shown().split('\n') if text in l and re.match(r'[> ] .{3} (Top|Block|Open|In )', l)]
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
    def end(self): self.h.kill() if self.h else None; self.s.unlink(missing_ok=True)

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
    f.open('wait-docs'); f.h.does('C', 300); f.h.does('only the red one', 300); f.h.does('\r', 500); f.h.does('\x01\r', 900); gone = f.until(lambda: 'only the red one' in f.note() and f.rows('May the lamp go?') and 'In progress' in f.rows('May the lamp go?')[0])
    r = f.store('back', had[1] or 'none'); ok('board back takes them, and the question waits again', gone and not r.returncode and f.until(lambda: f.rows('May the lamp go?') and 'In progress' not in f.rows('May the lamp go?')[0], 15), (gone, r.stderr, f.shown()))
    r = f.store('back', 'zz9'); ok('and says so when nobody has them', r.returncode, r.stdout); f.end()

def pool():
    """All signs but a few are taken, so each new one shows what counts as taken."""
    f = Floor('pool'); d = f.d; work = d.parent / 'work'; work.mkdir(); all = [a + b + c for a in SIGNS for b in SIGNS for c in SIGNS if any(x.isdigit() for x in a + b + c)]
    taken = lambda *free: (d / '.shorts').write_text(''.join(f'{s} {"0" * 16} wait-old\n' for s in all if s not in free)); sign = lambda e: e.get('short')
    f.card('sign', 'The sign goes out: may it?'); one = sign(hand.entry(d, 'sign')); (work / 'a4b.md').write_text('# A piece\n'); taken('a2b', 'a4b', one)
    (d / '.waiting').write_text(json.dumps([{**words('docs', 'May the lamp go?'), 'session': 'docs-1'}])); got = sign(hand.entry(d, 'wait-docs')); ok('a question never has the signs of a card or of a piece of work', got == 'a2b', (got, one))
    taken('a5b'); f.card('rope', 'The rope goes up: may it?'); ok('a card never has those of a question, also of one that is over', sign(hand.entry(d, 'rope')) == 'a5b', sign(hand.entry(d, 'rope')))
    taken('a6b'); r = subprocess.run([sys.executable, '-c', 'import work; print(work.new_id())'], cwd=hand.ROOT, env={**hand.env(d), 'PH_DIR': str(d.parent / 'ph-dir')}, capture_output=True, text=True, timeout=60) if link(d) else None
    ok('nor has a piece of work', r.stdout.strip() == 'a6b', (r.stdout, r.stderr)); f.end()
def link(d): p = d.parent / 'ph-dir' / 'phantom'; p.mkdir(parents=True); (p / 'board').symlink_to(d); (p / 'work').symlink_to(d.parent / 'work'); return True

for case in (ids, pool):
    try: case()
    except Exception as e: ok(f'{case.__name__} plays to its end', False, repr(e))
    for f in FLOORS: f.end()
print(f'\n{len(bad)} wrong' if bad else '\nall as it should be'); sys.exit(bool(bad))

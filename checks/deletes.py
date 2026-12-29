#!/usr/bin/env python3
"""What make and demo.py delete, and what they leave alone. Nothing is deleted here: each rm is a print, in made-up folders below tmp/checks/deletes."""
import os, pathlib, re, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parent.parent; D = ROOT / 'tmp/checks/deletes'; D.mkdir(parents=True, exist_ok=True); T = pathlib.Path(tempfile.mkdtemp(dir=D)); bad = []
def ok(what, good, got=''): print('ok  ' if good else 'FAIL', what, '' if good else got); good or bad.append(what)

(T / 'bin').mkdir(parents=True); says = T / 'bin/says'; says.write_text(f'#!{sys.executable}\nimport os, sys\nfor a in sys.argv[1:]:\n    if a[:1] != "-": print("DELETES", os.path.abspath(a))\n')
for n in ('git', 'cargo'): (T / 'bin' / n).write_text('#!/bin/sh\nexit 0\n')   # nothing is fetched and nothing is built
for f in (T / 'bin').iterdir(): f.chmod(0o755)
def floor(at):
    """A folder with our Makefile, in which each rm is that print."""
    at.mkdir(parents=True); text, n = re.subn(r'\brm(?= -)', str(says), (ROOT / 'Makefile').read_text()); assert n >= 3 and not re.search(r'^[^#\n]*\brm\b', text, re.M),'an rm is left'
    (at / 'Makefile').write_text(text); (at / 'store.py').write_text(''); return at
def make(*a, cwd):
    r = subprocess.run(['make', *map(str, a)], cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL, env={**{k: v for k, v in os.environ.items() if k not in ('MAKEFLAGS', 'MFLAGS', 'MAKELEVEL', 'EDITOR')}, 'PATH': f'{T}/bin:{os.environ["PATH"]}'})
    return r, [l[8:] for l in r.stdout.split('\n') if l.startswith('DELETES ')]

good = floor(T / 'good')
ok('setup deletes its own reader, and nothing else', make('setup', cwd=good)[1] == [f'{good}/deps/md-editor'], make('setup', cwd=good))
ok('clean deletes what was built and tried', make('clean', cwd=good)[1] == [f'{good}/{x}' for x in ('target', 'tmp/checks', 'tmp/try', 'tmp/film')], make('clean', cwd=good))
ok('try deletes the made-up cards of the last time', make('try', cwd=good)[1] == [f'{good}/tmp/try/board'], make('try', cwd=good))
ok('and so from another folder', make('-f', good / 'Makefile', 'clean', cwd=T)[1] == make('clean', cwd=good)[1], make('-f', good / 'Makefile', 'clean', cwd=T))
theirs = T / 'theirs'; theirs.mkdir()
for goal, name in (('setup', 'EDITOR'), ('clean', 'EDITOR'), ('setup', 'HERE'), ('clean', 'HERE')): got = make(goal, f'{name}={theirs}', cwd=good); ok(f'{goal}: a folder in {name} stays', got[1] and all(x.startswith(f'{good}/') for x in got[1]), got)
blank = floor(T / 'My Work/floor')
for goal in ('setup', 'clean', 'test'):
    for how, a, cwd in (('there', [goal], blank), ('from elsewhere', ['-f', blank / 'Makefile', goal], T), ('with -C', ['-C', blank, goal], T)):
        r, gone = make(*a, cwd=cwd); said = r.stderr.strip()
        ok(f'a blank in the path, {goal} {how}: it stops with one sentence and deletes nothing', r.returncode and not gone and 'blank' in said and '\n' not in said, (r, gone))
for name in ('R&D;x', "it's", "a'b'c", 'd"e', 'f(g)'):
    other = floor(T / name / 'floor'); (T / re.sub('[\'"]', '', name) / 'floor').mkdir(parents=True, exist_ok=True)   # where the shell would land that takes the quotes away
    for goal in ('setup', 'clean', 'try'): got = make(goal, cwd=other); ok(f'signs of the shell in the path, {name}, {goal}: it deletes there and nothing outside of it', got[1] and all(x.startswith(f'{other}/') for x in got[1]), got)

def demo(d):
    """demo.py with a print for its delete."""
    r = subprocess.run([sys.executable, '-c', 'import runpy, shutil, sys; shutil.rmtree = lambda p, **k: print("DELETES", p); sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name="__main__")', str(ROOT / 'checks/demo.py'), str(d)], capture_output=True, text=True); return r, 'DELETES' in r.stdout
cards = T / 'cards'; cards.mkdir(); (cards / 'real.json').write_text('{}'); r, gone = demo(cards)
ok('demo.py: a folder with other cards stays, and it says why in one sentence', r.returncode and not gone and '\n' not in r.stderr.strip() and [f.name for f in cards.iterdir()] == ['real.json'], (r, gone))
new = T / 'new/board'; r, gone = demo(new); ok('a new one is filled', not r.returncode and not gone and (new / 'logo.json').exists(), (r, gone))
ok('and only that one is emptied the next time', demo(new)[1], demo(new)); empty = T / 'empty'; empty.mkdir(); r, gone = demo(empty); ok('an empty one is filled', not r.returncode and not gone and (empty / 'logo.json').exists(), (r, gone))
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

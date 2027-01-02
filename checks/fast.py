#!/usr/bin/env python3
"""python3 checks/fast.py: the checks that decide a merge. It builds the test program once and plays all its checks side by side: a program for each part of a long one, and a few programs for all the short ones.

Each request of the board to store.py, and of a check to work.py, is played in a fork of this very process, which has both compiled: one for each connection, and the
script begins anew in it for each request, with nothing left of the last one. So no program starts for it, and it's the same store.py with the same words, files and lock. What these scripts start themselves, each other and ph, is played here too: ph is the stand-in
of src/board/ground.rs, which knows ls and tell.

A program that takes longer than LIMIT seconds (30), and 10 for each further check in it, is ended and red. A red chance sequence is not cut down here, since that takes up to half a minute: ANY_CUT=30 does it.
It says how much of the time was work, of the checks and of store.py. The rest was waiting: for an event, a file, or a core of a busy Mac.
quick leaves out the chance sequences and what cost half of the work and found next to nothing that the others don't (LEFT). It plays the suite work too, unless that was green on the same files (ALSO). NAME... plays only checks with that in their name. serve SOCKET is for a test program that nobody gave a server (cargo test)."""
import io, json, os, pathlib, random, socket, subprocess, sys, tempfile, time, traceback
import argparse, datetime, fcntl, functools, gzip, hashlib, re, runpy, shlex, signal, struct, warnings, zlib  # noqa: F401  store.py and work.py use these: a fork that has to load them needs 9 ms more
ROOT = pathlib.Path(__file__).resolve().parent.parent
CODE = {}
time.strptime('2026', '%Y')   # it loads its own module at its first use, 10 ms in each fork
real_run, real_popen = subprocess.run, subprocess.Popen


def code(script):
    if script not in CODE: CODE[script] = compile(pathlib.Path(script).read_text(), script, 'exec')
    return CODE[script]


KEPT, real_read = {}, pathlib.Path.read_bytes


def read_bytes(p):
    """A file is opened anew only if it is another one by now. On a full Mac each opening waits, and a list opens about 30, nearly all as they were. What is asked before it
    is read can only be too old, and then the next one reads it again."""
    s = os.stat(p); now = s.st_ino, s.st_mtime_ns, s.st_ctime_ns, s.st_size
    if KEPT.get(str(p), ('',))[0] != now: KEPT[str(p)] = now, real_read(p)
    return KEPT[str(p)][1]


def read_text(p, encoding=None, errors=None, newline=None): return io.TextIOWrapper(io.BytesIO(read_bytes(p)), encoding or 'utf-8', errors, newline).read()


def play(script, args, env, text):
    """The script as a program of its own, in this process, which is a fork: its exit code, and what it said on both ways."""
    os.environ.clear(); os.environ.update(env); random.seed(); sys.argv = [script, *args]; sys.path[0] = str(ROOT)
    sys.stdin, sys.stdout, sys.stderr = io.StringIO(text), io.StringIO(), io.StringIO(); subprocess.run, subprocess.Popen = run, popen
    try: exec(code(script), {'__name__': '__main__', '__file__': script}); n = 0
    except SystemExit as e:
        n = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
        if isinstance(e.code, str): print(e.code, file=sys.stderr)
    except BaseException: traceback.print_exc(); n = 1
    return n, sys.stdout.getvalue(), sys.stderr.getvalue()


def ours(a): return len(a) > 1 and a[0] == sys.executable and str(a[1]).startswith(str(ROOT))


def run(a, **k):
    """subprocess.run as store.py and work.py call it."""
    a = [str(x) for x in a]; env = {**(k.get('env') or os.environ)}; text = k.get('input') or ''
    if ours(a):
        r, w = os.pipe(); pid = os.fork()
        if not pid: os.close(r); os.write(w, b''.join(json.dumps(play(a[1], a[2:], env, text)).encode().splitlines())) ; os._exit(0)
        os.close(w)
        with os.fdopen(r) as f: n, out, err = json.loads(f.read() or '[1, "", "it ended without a word"]')
        os.waitpid(pid, 0); return subprocess.CompletedProcess(a, n, out, err)
    at = pathlib.Path(env.get('PH_BIN', '/')).parent.parent
    if a[0] == env.get('PH_BIN') and (at / 'bin/ph').is_file():
        if a[1:2] == ['ls'] and (at / 'ls.json').is_file(): return subprocess.CompletedProcess(a, 0, (at / 'ls.json').read_text(), '')
        if a[1:2] == ['tell']:
            with open(at / 'tells', 'a') as f: f.write(''.join(x + '|' for x in a[1:]) + '\n')
            return subprocess.CompletedProcess(a, 0, '', '')
        return subprocess.CompletedProcess(a, 1, '', '')
    return real_run(a, **k)


def popen(a, **k):
    """store.py starts itself once more behind an answer, and nobody waits for that. Its mark is there until it is through: ended() in ground.rs looks for it."""
    a = [str(x) for x in a]
    if not ours(a): return real_popen(a, **k)
    env = {**(k.get('env') or os.environ)}; mark = pathlib.Path(env['BOARD_DIR']).parent.parent / f'goes-on-{os.getpid()}'; mark.touch()
    if not os.fork():
        try: play(a[1], a[2:], env, '')
        finally: mark.unlink(missing_ok=True); os._exit(0)


def suite(name):
    """A suite that plays only commands, as it is, in this process: each store.py, work.py and pieces.py that it starts is a fork of it."""
    name, piece = name.split('-'); os.environ.update(FLOOR_SHORT='1', FLOOR_PIECE=piece); sys.argv = [f'quick-{name}.py']; sys.path[0] = str(ROOT / 'checks'); import hand
    [code(str(ROOT / f'{n}.py')) for n in COMMANDS]; warnings.filterwarnings('ignore', 'This process', DeprecationWarning)
    def start(a, **k):
        a = [str(x) for x in a]; env = dict(k.get('env') or os.environ)
        if a[0] == str(hand.BOARD): a[:1] = [sys.executable, str(ROOT / 'store.py')]; env['BOARD_STORE'] = a[1]; env.pop('BOARD_KEY', None)   # as bin/board does
        if a[0] == env.get('PH_BIN') and (f := pathlib.Path(a[0] + '.json')).exists():   # the stand-in of the suite, without a shell for each time
            j = json.loads(f.read_text()); there = a[1:2] == ['ls']
            if not there:
                with open(j['told'], 'a') as t: t.write(''.join(f'{x}|' for x in (env.get('PH_PANE', ''), *a[1:])) + '\n')
            return subprocess.CompletedProcess(a, 0, pathlib.Path(j['ls']).read_text() if there else '', '')
        if k.get('timeout') or not ours(a) or pathlib.Path(a[1]).stem not in COMMANDS: return real_run(a, **k)
        said = tempfile.TemporaryFile(); pid = os.fork()
        if not pid:
            try:
                global run, popen; run, popen = start, real_popen; [sys.modules.pop(n, None) for n in COMMANDS]; sys.path[:] = [str(ROOT), *[p for p in sys.path if not p.startswith(str(ROOT))]]; os.chdir(k.get('cwd') or '.')
                said.write(json.dumps(play(a[1], a[2:], env, k.get('input') or '')).encode()); said.flush()
            finally: os._exit(0)
        os.waitpid(pid, 0); said.seek(0); return subprocess.CompletedProcess(a, *json.loads(said.read() or '[1, "", "it ended without a word"]'))
    subprocess.run = start; runpy.run_path(str(ROOT / f'checks/{name}.py'), run_name='__main__')


def same(name):
    """All that such a suite depends on, as one number."""
    return hashlib.sha256(b''.join(p.read_bytes() for p in (*(ROOT / f'{n}.py' for n in COMMANDS), *sorted((ROOT / 'bin').iterdir()), *(ROOT / f'checks/{n}.py' for n in (name.split('-')[0], 'hand', 'fast'))))).hexdigest()


def serve(path, parent):
    """Ends with the process that wanted it."""
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)
    s = socket.socket(socket.AF_UNIX); s.bind(path); s.listen(128); s.settimeout(.5); [code(str(ROOT / n)) for n in ('store.py', 'work.py')]; pathlib.Path.read_bytes, pathlib.Path.read_text = read_bytes, read_text
    while os.getppid() == parent:
        try: c, _ = s.accept()
        except TimeoutError: continue
        if os.fork(): c.close(); continue
        signal.signal(signal.SIGCHLD, signal.SIG_DFL); s.close()
        try:
            with c.makefile('rb') as f:
                while head := f.read(4):
                    j = json.loads(f.read(int.from_bytes(head))); signal.alarm(0)
                    was = sum(os.times()[:4]); b = json.dumps(dict(zip(('code', 'out', 'err'), play(j['script'], j['args'], j['env'], j['in']))), ensure_ascii=False).encode()
                    with open(path + '.work', 'a') as w: w.write(f"{pathlib.Path(j['env'].get('BOARD_STATE', '/0/state')).parent.name} {sum(os.times()[:4]) - was:.4f}\n")
                    c.sendall(len(b).to_bytes(4) + b)
        finally: os._exit(0)
    os._exit(0)


def ended(p):
    """Whether this part is over, and then how long it has worked."""
    if p[1].returncode is None:
        pid, how, used = os.wait4(p[1].pid, os.WNOHANG)
        if pid: p[1].returncode = os.waitstatus_to_exitcode(how); p[5] = used.ru_utime + used.ru_stime
    return p[1].returncode is not None


# What one check does is shared by so many programs, so that none of them takes long. The list of the click repeats each 4 rows, so it is not 4 there.
SHARED = ('board::played::', 7), ('board::screens::', 7), ('board::decides::a_click_answers', 6)

# Of 41 faults that were hidden in the board the fast checks found 20, and quick finds the same 20. The click check found 3, each of them also found by another. Of the played keys 1 part found 1 that nothing else did.
LEFT = 'board::decides::a_click_answers', 'board::played::'
STAYS = '4/7'
# This suite of the whole run is in quick too, its 2 pieces side by side. Of 12 faults in work.py and store.py that the checks here missed it found the 3 that did harm, among them a done that does nothing. The suites store and
# pieces found none of them. If it was green on the very same files it isn't played again.
COMMANDS, ALSO = ('store', 'work', 'pieces'), ('work-1', 'work-2')

# The other checks are so short that these few programs play them, one after the other in each: 10 programs that start at once take 0.7 s only for that.
TOGETHER = int(os.environ.get('TOGETHER', 6))


def main():
    began = time.time(); quick = sys.argv[1:2] == ['quick']; wanted = sys.argv[1 + quick:]
    b = real_run(['cargo', 'test', '--no-run', '--locked', '--offline', '--quiet', '--message-format=json', '--bin', 'board'], cwd=ROOT, stdout=subprocess.PIPE, text=True)
    if b.returncode: sys.exit(b.returncode)
    program = [json.loads(l)['executable'] for l in b.stdout.splitlines() if '"executable":"' in l][-1]; built = time.time()
    (ROOT / 'tmp/ground').mkdir(parents=True, exist_ok=True); sock = ROOT / f'tmp/ground/{os.getpid()}.s'; me = os.getpid()
    if not os.fork(): serve(str(sock), me)
    while not sock.exists(): time.sleep(.002)
    there = real_run([program, '--list'], capture_output=True, text=True); names = [l[:-6] for l in there.stdout.splitlines() if l.endswith(': test')]
    if none := [w for w in wanted if not any(w in n for n in names)] if names and not there.returncode else ['any name']: sock.unlink(missing_ok=True); sys.exit(f'nothing was played: no check has {" or ".join(none)} in its name')
    long = 'board::ground::any::whatever_is_done_nothing_is_lost_and_nothing_goes_out_unasked'; names = [n for n in names if (not wanted or any(w in n for w in wanted)) and not (quick and n == long)]
    if not names: sock.unlink(missing_ok=True); sys.exit('nothing was played: quick leaves the chance sequences out')
    whole = os.environ.pop('WHOLE', '')   # to make the texts anew: tmp/screens.txt and tmp/played.txt then have all pieces
    parts = [([n], {}) for n in names if n.startswith(('board::played::', 'board::screens::'))] if whole else [([n], {'PART': f'{k}/{of}'}) for n in names for w, of in SHARED if n.startswith(w) for k in range(of)]
    short = [n for n in names if n != long and not n.startswith(tuple(w for w, _ in SHARED[:2 if whole else None]))]; parts += [(short[k::TOGETHER], {}) for k in range(min(TOGETHER, len(short)))]
    if quick and not wanted: parts = [p for p in parts if not p[0][0].startswith(LEFT) or p[1].get('PART') == STAYS and p[0][0].startswith(LEFT[1])]
    if quick and not wanted: parts[:0] = [([f'suite {n}'], {}) for n in ALSO if not (f := ROOT / f'tmp/green-{n}').exists() or f.read_text() != same(n)]
    parts += [([long], {'ANY_FROM': str(n), 'ANY_RUNS': '2'}) for n in range(1, 41, 2)] if long in names else []
    env = {'ANY_CUT': '0', **os.environ, 'FLOOR_FAST': str(sock)}; limit = float(os.environ.get('LIMIT') or 30); go, red, took, all_, cut, did, most = [], [], [], [], [], {}, int(os.environ.get('JOBS') or os.cpu_count())
    def end(p):
        p[3].seek(0); out = p[3].read().decode(errors='replace'); p[3].close(); bad = [b for b in re.findall(r'^    (\S+)$', out, re.M) if b in p[0][0]]; its = p[0][0][0].startswith('suite ') and p[0][0][0][6:]; code = p[1].returncode or int(not its and f'{len(p[0][0])} passed' not in out); its and not code and (ROOT / f'tmp/green-{its}').write_text(p[6]); out = '\n'.join(l for l in out.splitlines() if not its or not l.startswith('ok  ')); took.append((time.time() - p[2], (bad or p[0][0])[0].split('::')[-1] + (f' and {len(p[0][0]) - 1} more' if len(p[0][0]) > 1 and not bad else ''), p[0][1].get('ANY_FROM') or p[0][1].get('PART', ''))); all_.append([*took[-1][1:], round(p[2] - built, 2), round(time.time() - built, 2), code, p[4], 'the second time it is another text' in out and p[0][0][0].startswith(('board::screens::', 'board::played::')), round(p[5], 3), p[1].pid])
        for l in out.splitlines():
            if 'cut in view: ' in l: cut.append([int(x) for x in l.split('cut in view: ')[1].split()])
            if ' sequences from seed ' in l and l.endswith('}'):
                for k, v in json.loads(l[l.index('{'):]).items(): did[k] = did.get(k, 0) + v
        if code: red.append(f'== {" ".join(bad or p[0][0])} {p[0][1] or ""}{" OVER THE LIMIT" if p[4] else ""}\n{out}')
    while parts or go:
        while parts and len(go) < most:
            # Into a file: a pipe is full after 64 KB, and a red check of the screens says more than that.
            part = parts.pop(0); said = tempfile.TemporaryFile(); go.append([part, real_popen([sys.executable, '-B', __file__, *part[0][0].split()] if part[0][0].startswith('suite ') else [program, *part[0], '--exact', '--test-threads=1', '--nocapture'], cwd=ROOT, env={**env, **part[1]}, stdout=said, stderr=subprocess.STDOUT), time.time(), said, False, 0.0, part[0][0].startswith('suite ') and same(part[0][0][6:])])
        for p in go:
            if time.time() - p[2] > limit + 10 * (len(p[0][0]) - 1) and not ended(p): p[4] = True; p[1].kill()
        for p in [p for p in go if ended(p)]: go.remove(p); end(p)
        time.sleep(.003)
    # Each part of the made-up sequences is too short to say that enough happened in it. All of them together are not.
    few = [k for k in ('words', 'answers', 'comments sent', 'new starts', 'ph falters') if did.get(k, 0) < 5] if long in names and not any(k.startswith('ANY_') for k in os.environ) and not quick else []
    # So is each part of the click check: together they have to see more than 3 cards that are cut at the top, and at the bottom.
    clicks = [n for n in names if 'a_click_answers' in n]
    if clicks and not (quick and not wanted) and min((sum(x) for x in zip(*cut)), default=0) <= 3: red.append(f'== {clicks[0]}\ntoo few cards were cut at the top and at the bottom in all parts together: {cut}')
    if few: red.append(f'== {long}\ntoo little happened in all sequences together, of {", ".join(few)}: {did}')
    work = {}; said = pathlib.Path(f'{sock}.work')
    for l in said.read_text().splitlines() if said.exists() else []: pid, s = l.split(); work[pid] = work.get(pid, 0) + float(s)
    # Each part: its name, which part, begin, end, exit code, over the limit, a text that changes by itself, its own work and that of store.py for it.
    for a in all_: a[8] = round(work.get(str(a[8]), 0), 3)
    said.unlink(missing_ok=True); sock.unlink(missing_ok=True); print(*red, sep='\n'); (ROOT / 'tmp/fast.json').write_text(json.dumps({'build': built - began, 'checks': time.time() - built, 'parts': all_}))
    if os.environ.get('FLOOR_OTHER_MAC') and any('board::screens::' in n for n in names):
        was = (ROOT / 'checks/screens.txt').read_text(); print('left out, as FLOOR_OTHER_MAC says that this is not the Mac of checks/screens.txt: how the letters of a page are drawn, on', was.count('the page as the reader draws it: '), 'screens, and the number for all that the board draws itself, on', was.count('the rows as the board draws them: '))
    print('the longest:', ', '.join(f'{n}{f} {s:.2f} s' for s, n, f in sorted(took, reverse=True)[:6]))
    each = [sum(x) for x in zip(*((a[3] - a[2], a[7], a[8]) for a in all_))] or [0, 0, 0]
    print(f'all parts together: {each[0]:.1f} s, of these {each[1]:.1f} s work of the checks and {each[2]:.1f} s of store.py')
    print(f'{sum(not a[4] for a in all_)} parts green, {len(red)} red. Build {built - began:.1f} s, checks {time.time() - built:.2f} s'); sys.exit(bool(red))


if __name__ == '__main__':
    if sys.argv[1:2] == ['serve']: serve(sys.argv[2], os.getppid())
    if sys.argv[1:2] == ['suite']: sys.exit(suite(sys.argv[2]))
    main()

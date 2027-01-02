#!/usr/bin/env python3
"""python3 checks/fast.py: the checks that decide a merge. It builds the test program once and plays all its checks side by side: a program for each part of a long one, and a few programs for all the short ones.

The board, the store and ph work are in this one program, and ph is that of src/board/ground.rs, so no other program starts for a check.

A program that takes longer than LIMIT seconds (30), and 10 for each further check in it, is ended and red. A red chance sequence is not cut down here, since that takes up to half a minute: ANY_CUT=30 does it.
It says how much of the time was work. The rest was waiting: for an event, a file, or a core of a busy Mac.
quick leaves out the chance sequences and what cost half of the work and found next to nothing that the others don't (LEFT). It plays the suite work too, unless that was green on the same files (ALSO). NAME... plays only checks with that in their name."""
import hashlib, json, os, pathlib, re, runpy, subprocess, sys, tempfile, time
ROOT = pathlib.Path(__file__).resolve().parent.parent


def suite(name):
    """A suite of the whole run, in a folder of its own, since that may play beside this one."""
    name, piece = name.split('-'); os.environ.update(FLOOR_SHORT='1', FLOOR_PIECE=piece); sys.argv = [f'quick-{name}.py']; sys.path[0] = str(ROOT / 'checks'); runpy.run_path(str(ROOT / f'checks/{name}.py'), run_name='__main__')


def same(name):
    """All that such a suite depends on, as one number."""
    return hashlib.sha256(b''.join(p.read_bytes() for p in (*sorted((ROOT / 'bin').iterdir()), ROOT / 'target/release/board', *(ROOT / f'checks/{n}.py' for n in (name.split('-')[0], 'hand', 'fast'))))).hexdigest()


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
# This suite of the whole run is in quick too, its 2 pieces side by side. Of 12 faults in ph work and the store that the checks here missed it found the 3 that did harm, among them a done that does nothing. The suites store and
# pieces found none of them. If it was green on the very same files it isn't played again.
ALSO = ('work-1', 'work-2')

# The other checks are so short that these few programs play them, one after the other in each: 10 programs that start at once take 0.7 s only for that.
TOGETHER = int(os.environ.get('TOGETHER', 6))


def main():
    began = time.time(); quick = sys.argv[1:2] == ['quick']; wanted = sys.argv[1 + quick:]
    b = subprocess.run(['cargo', 'test', '--no-run', '--locked', '--offline', '--quiet', '--message-format=json', '--bin', 'board'], cwd=ROOT, stdout=subprocess.PIPE, text=True)
    if b.returncode: sys.exit(b.returncode)
    program = [json.loads(l)['executable'] for l in b.stdout.splitlines() if '"executable":"' in l][-1]; built = time.time()
    (ROOT / 'tmp/ground').mkdir(parents=True, exist_ok=True)
    there = subprocess.run([program, '--list'], capture_output=True, text=True); names = [l[:-6] for l in there.stdout.splitlines() if l.endswith(': test')]
    if none := [w for w in wanted if not any(w in n for n in names)] if names and not there.returncode else ['any name']: sys.exit(f'nothing was played: no check has {" or ".join(none)} in its name')
    long = 'board::ground::any::whatever_is_done_nothing_is_lost_and_nothing_goes_out_unasked'; names = [n for n in names if (not wanted or any(w in n for w in wanted)) and not (quick and n == long)]
    if not names: sys.exit('nothing was played: quick leaves the chance sequences out')
    whole = os.environ.pop('WHOLE', '')   # to make the texts anew: tmp/screens.txt and tmp/played.txt then have all pieces
    parts = [([n], {}) for n in names if n.startswith(('board::played::', 'board::screens::'))] if whole else [([n], {'PART': f'{k}/{of}'}) for n in names for w, of in SHARED if n.startswith(w) for k in range(of)]
    short = [n for n in names if n != long and not n.startswith(tuple(w for w, _ in SHARED[:2 if whole else None]))]; parts += [(short[k::TOGETHER], {}) for k in range(min(TOGETHER, len(short)))]
    if quick and not wanted: parts = [p for p in parts if not p[0][0].startswith(LEFT) or p[1].get('PART') == STAYS and p[0][0].startswith(LEFT[1])]
    if quick and not wanted: parts[:0] = [([f'suite {n}'], {}) for n in ALSO if not (f := ROOT / f'tmp/green-{n}').exists() or f.read_text() != same(n)]
    parts += [([long], {'ANY_FROM': str(n), 'ANY_RUNS': '2'}) for n in range(1, 41, 2)] if long in names else []
    env = {'ANY_CUT': '0', **os.environ}; limit = float(os.environ.get('LIMIT') or 30); go, red, took, all_, cut, did, most = [], [], [], [], [], {}, int(os.environ.get('JOBS') or os.cpu_count())
    def end(p):
        p[3].seek(0); out = p[3].read().decode(errors='replace'); p[3].close(); bad = [b for b in re.findall(r'^    (\S+)$', out, re.M) if b in p[0][0]]; its = p[0][0][0].startswith('suite ') and p[0][0][0][6:]; code = p[1].returncode or int(not its and f'{len(p[0][0])} passed' not in out); its and not code and (ROOT / f'tmp/green-{its}').write_text(p[6]); out = '\n'.join(l for l in out.splitlines() if not its or not l.startswith('ok  ')); took.append((time.time() - p[2], (bad or p[0][0])[0].split('::')[-1] + (f' and {len(p[0][0]) - 1} more' if len(p[0][0]) > 1 and not bad else ''), p[0][1].get('ANY_FROM') or p[0][1].get('PART', ''))); all_.append([*took[-1][1:], round(p[2] - built, 2), round(time.time() - built, 2), code, p[4], 'the second time it is another text' in out and p[0][0][0].startswith(('board::screens::', 'board::played::')), round(p[5], 3)])
        for l in out.splitlines():
            if 'cut in view: ' in l: cut.append([int(x) for x in l.split('cut in view: ')[1].split()])
            if ' sequences from seed ' in l and l.endswith('}'):
                for k, v in json.loads(l[l.index('{'):]).items(): did[k] = did.get(k, 0) + v
        if code: red.append(f'== {" ".join(bad or p[0][0])} {p[0][1] or ""}{" OVER THE LIMIT" if p[4] else ""}\n{out}')
    while parts or go:
        while parts and len(go) < most:
            # Into a file: a pipe is full after 64 KB, and a red check of the screens says more than that.
            part = parts.pop(0); said = tempfile.TemporaryFile(); go.append([part, subprocess.Popen([sys.executable, '-B', __file__, *part[0][0].split()] if part[0][0].startswith('suite ') else [program, *part[0], '--exact', '--test-threads=1', '--nocapture'], cwd=ROOT, env={**env, **part[1]}, stdout=said, stderr=subprocess.STDOUT), time.time(), said, False, 0.0, part[0][0].startswith('suite ') and same(part[0][0][6:])])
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
    # Each part: its name, which part, begin, end, exit code, over the limit, a text that changes by itself, and its own work.
    print(*red, sep='\n'); (ROOT / 'tmp/fast.json').write_text(json.dumps({'build': built - began, 'checks': time.time() - built, 'parts': all_}))
    if os.environ.get('FLOOR_OTHER_MAC') and any('board::screens::' in n for n in names):
        was = (ROOT / 'checks/screens.txt').read_text(); print('left out, as FLOOR_OTHER_MAC says that this is not the Mac of checks/screens.txt: how the letters of a page are drawn, on', was.count('the page as the reader draws it: '), 'screens, and the number for all that the board draws itself, on', was.count('the rows as the board draws them: '))
    print('the longest:', ', '.join(f'{n}{f} {s:.2f} s' for s, n, f in sorted(took, reverse=True)[:6]))
    each = [sum(x) for x in zip(*((a[3] - a[2], a[7]) for a in all_))] or [0, 0]
    print(f'all parts together: {each[0]:.1f} s, of these {each[1]:.1f} s work')
    print(f'{sum(not a[4] for a in all_)} parts green, {len(red)} red. Build {built - began:.1f} s, checks {time.time() - built:.2f} s'); sys.exit(bool(red))


if __name__ == '__main__':
    if sys.argv[1:2] == ['suite']: sys.exit(suite(sys.argv[2]))
    main()

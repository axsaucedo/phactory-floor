#!/usr/bin/env python3
"""How long a session worked is read out of ph's log, of which only today is in log.jsonl: each day before has a file of its own, packed or not yet."""
import gzip, json, os, shutil, sys, time
import hand
D = hand.TMP / 'days'; shutil.rmtree(D, ignore_errors=True); P = D / 'ph'; P.mkdir(parents=True); os.environ.update(PH_DIR=str(P), WORK_BOARD=str(P / 'phantom/board')); sys.path.insert(0, str(hand.HERE.parent)); import work
work.PH = P; NOW = work.NOW; bad = []; day = lambda n: time.strftime('%Y-%m-%d', time.gmtime(NOW - n * 86400))
line = lambda n, state, more=0: json.dumps({'pane': 'shop', 'state': state, 't': int((NOW - n * 86400 + more) * 1000)}) + '\n'
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
def pack(n, text): gzip.open(P / f'log-{day(n)}.jsonl.gz', 'wt').write(text)
def states():
    work.STATES.clear(); all = work.log_of('shop'); last = max((t for t, _ in all), default=None)
    if work.rests_since('shop') != last: ok('read from its end the log has the same last change', False, (work.rests_since('shop'), last))
    return [s for _, s in all]
ok('no log at all is no fault', states() == [])
(P / 'log.jsonl').write_text(line(0, 'done')); ok('only today, as it was', states() == ['done'], states())
pack(3, line(3, 'working')); pack(2, line(2, 'idle')); ok('packed days come before it, the oldest first', states() == ['working', 'idle', 'done'], states())
(P / f'log-{day(1)}.jsonl').write_text(line(1, 'blocked')); ok('a day that is not packed yet counts too', states() == ['working', 'idle', 'blocked', 'done'], states())
(P / f'log-{day(1)}.jsonl.gz').write_bytes(b'\x1f\x8b half'); ok('and it is taken when both are there', states() == ['working', 'idle', 'blocked', 'done'], states())
(P / f'log-{day(1)}.jsonl').unlink(); (P / f'log-{day(1)}.jsonl.gz').write_bytes(gzip.compress(b'')[:10] + b'\xff' * 30); (P / 'log.jsonl').write_bytes(b'{"cut": "\xe2\x82\n' + line(0, 'done').encode())
try: got = states()
except Exception as e: got = repr(e)
ok('nor does one that is broken inside, or a line that is cut inside a letter', got == ['working', 'idle', 'done'], got)
(P / 'log.jsonl').write_text(line(0, 'done')); (P / f'log-{day(1)}.jsonl.gz').write_bytes(b'\x1f\x8b half'); ok('a broken day takes no other with it', states() == ['working', 'idle', 'done'], states())
pack(1, line(1, 'blocked')); (P / 'log.jsonl').write_text(line(1, 'blocked') + line(0, 'done')); ok('what is moved while it is read keeps its order', states() == ['working', 'idle', 'blocked', 'blocked', 'done'], states())
pack(40, line(40, 'working')); ok('a day long ago is not read', len(states()) == 5, states())
pack(3, line(3, 'working')); pack(2, line(3, 'idle', 5400)); (P / f'log-{day(1)}.jsonl.gz').unlink(); (P / 'log.jsonl').write_text('')
w = {'started': time.strftime('%Y-%m-%d %H:%M', time.localtime(NOW - 3 * 86400)), 'session': 'shop'}; work.STATES.clear(); ok('a turn over the edge of two days has its whole length', abs(work.took(w)[0] - 90) <= 2, work.took(w))
print('failed:', ', '.join(bad) if bad else 'none'); sys.exit(bool(bad))

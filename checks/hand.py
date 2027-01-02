"""A terminal of our own: sends it what a terminal sends, reads what it draws, and can put the
pictures of its rows together into one PNG, which is what a terminal would show. All checks use it.
Nothing here reaches a real ph: a stand-in named ph is first in PATH for all that is started."""
import base64, fcntl, hashlib, json, os, pathlib, pty, re, select, signal, socket, struct, subprocess, sys, termios, threading, time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
# A suite starts itself once for each of its cases, and a case starts no suite. Deeper than that is a mistake that would fill the Mac with programs, so it ends here.
os.environ['FLOOR_DEEP'] = str(int(os.environ.get('FLOOR_DEEP', 0)) + 1)
if int(os.environ['FLOOR_DEEP']) > 2: sys.exit(f'FAIL {sys.argv[0]} starts itself again and again')
# A suite that is long is played in pieces, as FLOOR_PIECE=1 words.py. It is never an argument, since a case of pace is a number too.
PIECE = int(os.environ.get('FLOOR_PIECE', 0))   # 0 is the whole suite
SHORT = bool(os.environ.get('FLOOR_SHORT'))   # played by make quick (fast.py): what waits on purpose, or needs a real ph, is left to the whole run
TMP = ROOT / 'tmp' / 'checks' / (pathlib.Path(sys.argv[0]).stem + (f'-{PIECE}' if PIECE else ''))   # one for each suite and piece, since they run side by side
STORE = [str(ROOT / 'target/release/board')]   # the store, as the Floor itself calls it if BOARD_KEY is set
WORK = [*STORE, 'work']   # ph work, as bin/work starts it
BOARD = pathlib.Path(os.environ.get('FLOOR_OF') or ROOT) / 'bin' / 'board'   # slower.py plays the same check with the program of another commit
TIMES = bool(os.environ.get('FLOOR_TIMES'))   # only how long each key takes, once, for slower.py to compare
def pieces(n):
    """The Makefile lists each of the n pieces of this suite, or every piece is red: one that is not listed would be missed by nobody."""
    name = pathlib.Path(sys.argv[0]).stem; listed = re.search(r'^SUITES := (.*)$', (ROOT / 'Makefile').read_text(), re.M)[1].split(); mine = sorted(s for s in listed if s.split('-')[0] == name)
    if PIECE and mine != sorted(f'{name}-{i}' for i in range(1, n + 1)): sys.exit(f'FAIL {name} has {n} pieces, and the Makefile lists {mine}')
# All that a check starts has this home, with one made-up session in it: a real ph reads the whole history of the agents that it finds there.
HOME, SESSION = TMP / 'home', '00000000-0000-4000-8000-00000000000a'
os.environ['HOME'] = str(HOME); [os.environ.pop(k, None) for k in ('CLAUDE_CONFIG_DIR', 'CODEX_HOME', 'COPILOT_HOME', 'ZDOTDIR')]
# python3 may be a script that looks for the real one at each start, as that of pyenv does: the stand-ins find the real one first.
os.environ['PATH'] = f'{os.path.dirname(sys.executable)}:{os.environ["PATH"]}'
if not (made := HOME / '.claude/projects/-shop' / f'{SESSION}.jsonl').exists():
    made.parent.mkdir(parents=True, exist_ok=True); new = made.with_suffix(f'.{os.getpid()}'); new.write_text(json.dumps({'type': 'user', 'sessionId': SESSION, 'cwd': '/shop', 'timestamp': '2026-01-01T10:00:00.000Z', 'message': {'role': 'user', 'content': 'Which lantern becomes the sign?'}}) + '\n'); new.replace(made)
MOVES = re.compile(rb'(\x1b\[<35;[-\d;]*M)+')
ANSWERS = b'\x1b[6;33;16t\x1b_Gi=1;OK\x1b\\\x1b[?62;22c'   # a cell of 16 by 33 pixels, and pictures are shown
END = b'\x1b[?2026l'
MARKS = [c for a, b in re.findall(r'\((0x[0-9a-f]+), (0x[0-9a-f]+)\)', (ROOT / 'src/place.rs').read_text()) for c in range(int(a, 16), int(b, 16) + 1)]
PLACE, MARK = '\U0010eeee'.encode(), rb'(?:[\xc0-\xdf].|[\xe0-\xef]..|[\xf0-\xf7]...)'
ROW = re.compile(rb'\x1b\[\d+;1H\x1b\[\?7l(.*?)\x1b\[\?7h', re.S)   # the row of keys
SAYS = re.compile(rb'\x1b_G(?P<keys>[^;\x1b]*);?(?P<data>[^\x1b]*)\x1b\\|(?P<clear>\x1b\[2J)|\x1b\[(?P<y>\d+);(?P<x>\d+)H|\x1b\[38;2;(?P<r>\d+);(?P<g>\d+);(?P<b>\d+)m' + PLACE + MARK + rb'(?P<col>' + MARK + rb')(?P<more>' + PLACE + rb'(?:\x1b\[(?P<again>\d+)b)?)?', re.S)

def env(d, extra=None):
    """The surroundings of everything we start: a ph that is not ph, and folders of our own."""
    b = TMP / 'bin'; b.mkdir(parents=True, exist_ok=True); p = b / 'ph'
    p.write_text('#!/bin/sh\necho "stand-in ph, not the real one: $*" >&2\nexit 1\n'); p.chmod(0o755)
    t = TMP / 't'; t.mkdir(parents=True, exist_ok=True)
    e = {k: v for k, v in os.environ.items() if not k.startswith('PH_')}
    # bin/board finds the metrics of this Mac by itself: their strip would move every row, and count real work.
    return {**e, 'BOARD_METRICS': '/usr/bin/false', 'PATH': f'{b}:{e["PATH"]}', 'BOARD_DIR': str(d), 'TMPDIR': str(t), 'METRICS_DATA': str(TMP / 'metrics-data'), **(extra or {})}

def settled(f):
    """One that cannot be read gets no guess from here: the store has to refuse it by itself."""
    try: return json.loads(f.read_text())['state'] == 'done'
    except (OSError, ValueError, LookupError, TypeError): return False
def store(d, *a, inp='', place='99', guess='60', **extra):
    """A command of the phantom, or of the board itself. Never through the real ph. A new card goes behind the others, if it says no place, and has a guess, also one that was settled."""
    f = d / f'{a[1]}.json' if a[0] == 'add' else None
    if f and guess and '--guess' not in a and (not f.exists() or settled(f)): a += ('--guess', guess)
    if a[0] == 'add' and place and not {'--place', '--before', '--after'} & set(a): a += ('--place', place)
    return subprocess.run([str(BOARD), *a], input=inp, capture_output=True, text=True, env=env(d, extra))
def entries(d): return json.loads(store(d, 'cards').stdout)
def entry(d, id): return next(e for e in entries(d) if e['id'] == id)

def until(h, what, secs=20):
    """Until that is so, while the program goes on being read. On a busy Mac everything comes later, and only what never comes is a fault."""
    end = time.time() + secs
    def so():
        try: return bool(what())
        except FileNotFoundError: return False   # the program has not written it yet: that is not so, and no end of the whole suite
    while not (there := so()) and time.time() < end: h.take(80, quiet=80)
    return there or so()

def letters(text, cols):
    """The row of keys at the foot, which is the only text on the board: its letters and colours in the cells of a terminal."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('RGBA', (cols * 16, 33), (0, 0, 0, 255)); d = ImageDraw.Draw(im); x, ink, ground = 0, (236, 233, 246), None
    font = lambda *names: next((ImageFont.truetype(f'/System/Library/Fonts/{n}', 25) for n in names if os.path.exists(f'/System/Library/Fonts/{n}')), None) or ImageFont.load_default(25)
    usual, signs = font('SFNSMono.ttf', 'Menlo.ttc'), font('Apple Symbols.ttf')
    for m in re.finditer(r'\x1b\[([0-9;?]*)([A-Za-z])|(.)', text):
        if m[3]:
            if ground: d.rectangle((x, 0, x + 15, 33), fill=ground)
            d.text((x, 1), m[3], font=usual if m[3].isascii() else signs, fill=ink); x += 16
        elif m[2] == 'm':
            c = [int(n or 0) for n in m[1].split(';')]
            if c[0] == 0: ink, ground = (236, 233, 246), None
            elif c[0] == 38: ink = tuple(c[2:5])
            elif c[0] == 48: ground = tuple(c[2:5])
    return im

class Ph:
    """Stands in for ph's socket: keeps what it is told and by which process, and answers with `reply`, or with what `then` gives. One that is slow holds up no other."""
    def __init__(self, path):
        self.runs = {'ok': True}; self.slow = 0; self.typed, self.forgets, self.hangs, self.list = {}, False, {}, None; self.then = self.state = None; self.got, self.named, self.by, self.reply = [], [], [], {'ok': True, 'text': ''}; path.unlink(missing_ok=True); self.s = socket.socket(socket.AF_UNIX); self.s.bind(str(path)); self.s.listen(); threading.Thread(target=self.run, daemon=True).start()
    def run(self):
        while True:
            c, _ = self.s.accept(); threading.Thread(target=self.one, args=(c,), daemon=True).start()
    def one(self, c):
        h = c.recv(5, socket.MSG_WAITALL); b = c.recv(struct.unpack('>I', h[1:])[0], socket.MSG_WAITALL); j = json.loads(b)
        if j.get('op') == 'version': return self.says(c, self.runs)   # from which commits it was built, as ph work asks
        if j.get('op') in ('state', 'read'): return self.says(c, self.state() if self.state and j['op'] == 'state' else {'ok': False, 'err': 'unknown op'})   # asked every 4 seconds, and no answer of anybody
        # One that it has in its list counts from then on, also while it has not said so yet.
        if j.get('op') == 'whose' and self.list and self.hangs.get(j['id']) == j['text'].rstrip() and f'"{j["id"]}"' in self.list.read_text(): return self.says(c, {'ok': True, 'text': 'typed'})
        if j.get('op') == 'whose': return self.says(c, {'ok': False, 'err': 'unknown op whose'} if self.typed is None else {'ok': True, 'text': 'typed' if self.typed.get(j['id']) == j['text'].rstrip() else 'not known'})   # None is a ph from before
        names = j.get('text') == 'ready' and 'data' in j; names or self.by.append(struct.unpack('i', c.getsockopt(0, 2, 4))[0]); (self.named if names else self.got).append((h[:1], j))   # the letters that it names are no answer
        if j.get('op') == 'floor' and j.get('id'): self.hangs[j['id']] = j['text'].rstrip()
        r = self.then and self.then(json.loads(b)); time.sleep(self.slow); r = r if isinstance(r, dict) else self.reply
        if j.get('op') == 'floor' and j.get('id') and r.get('ok') and r.get('text') != 'not typed' and self.typed is not None and not self.forgets: self.typed[j['id']] = j['text'].rstrip()
        self.hangs.pop(j.get('id'), None)
        self.says(c, r)
    def says(self, c, r):
        r = json.dumps(r).encode()
        try: c.sendall(b'J' + struct.pack('>I', len(r)) + r)
        except OSError: pass   # who asked waits no more
        c.close()

def asked_as(b, id):
    """What a yes to this card is a yes to, as 16 signs. It is worked out here once more, from what docs/cards.md says of it, and not asked of the program."""
    e = json.loads((b / f'{id}.json').read_text()); text = lambda n: (b / n).read_text() if (b / n).exists() else ''
    return hashlib.sha256(json.dumps([e['title'], *[e.get(k) for k in ('yes', 'no', 'asks', 'go', 'enter', 'enter_no', 'ways', 'gives', 'ends', 'guess', 'work', 'step', 'project', 'parts', 'kind')], *[text(n) for n in (f'{id}.md', f'{id}.summary.md', *[p['file'] for p in e.get('parts', [])[:1]])]]).encode()).hexdigest()[:16]
SIGNS = 'abcdefghjkmnpqrstuvwxyz23456789'
def only(b, *free):
    """All IDs of three signs are taken by questions from before, but these. So what is made next says which of them the store holds for taken."""
    (b / '.shorts').write_text(''.join(f'{i} {"0" * 16} wait-old\n' for x in SIGNS for y in SIGNS for z in SIGNS if (i := x + y + z) not in free))
def typed(ph, b, id):
    """The answers in this file, which a check wrote there, count as typed: ph remembers them, and the file says what it is asked for."""
    b = pathlib.Path(b); f = b / f'{id}.answer.json'; asked = int(json.loads((b / f'{id}.json').read_text()).get('asked', 0) * 1000); a = json.loads(f.read_text()); all = a.get('each') or [a.get('yes')]; words = [c for k in ('comments', 'whole') for c in a.get(k) or []]; told = []
    for t in sorted({x['sent'] for x in [*all, *words] if x and x.get('sent')}):
        signs = ''.join('-' if not x or x.get('sent') != t else 'n' if x.get('is') == 'no' else 'y' for x in all); told.append({'sent': t, 'id': f'r{len(ph.typed)}' + (f'.{asked_as(b, id)}.{asked}.{signs}' if signs.strip('-') else ''), 'text': f'On the Phactory Floor, "X" (shop, entry {id}), the owner says:\n' + '\n'.join('    ' + c['text'] for c in words if c.get('sent') == t)}); ph.typed[told[-1]['id']] = told[-1]['text'].rstrip()
    f.write_text(json.dumps({**a, 'told': told}))

def floor(D):
    """What the Floor itself hands to the socket with an ID goes to the ph in this folder, as if `ph floor` had been called."""
    def then(j):
        if j.get('op') != 'floor': return
        r = subprocess.run([str(D / 'ph'), 'floor', '--id', j['id']], input=j['text'], capture_output=True, text=True); return {'ok': True, 'text': r.stdout.strip()} if not r.returncode else {'ok': False, 'err': r.stderr.strip()}
    return then

class Hand:
    def __init__(self, d, cols=100, rows=55, command=None, pictures=True, **extra):
        self.size, self.pictures, self.buf, self.images, self.rows, self.row = (cols, rows), pictures, b'', {}, {}, ''
        self.state_file = TMP / f'state-{os.getpid()}'
        self.state_file.unlink(missing_ok=True)   # that of the program before says nothing of this one
        self.d, self.before, self.gone = pathlib.Path(d), None, False
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execvpe((command or [str(BOARD)])[0], command or [str(BOARD)], env(d, {'BOARD_STATE': str(self.state_file), 'PH_PANE': 'a-check', **extra}))
        os.set_inheritable(self.fd, False)   # else the next program has this terminal too, and this one never ends when it is closed here
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0))
        os.kill(self.pid, signal.SIGWINCH)
        self.take(3000, until=b'\x1b[c'); self.send(ANSWERS); end = time.time() + 90
        while not command and not self.state().get('screen') and time.time() < end: self.take(100, quiet=100)   # on a busy Mac the first picture takes longer than a pause
        self.settle()

    def send(self, s):
        s = s if isinstance(s, bytes) else s.encode()
        if not MOVES.fullmatch(s): self.before = self.drawn()   # a pointer that only moves is often nothing to draw
        end = time.time() + 20; os.set_blocking(self.fd, False)
        try:
            while s:
                try: s = s[os.write(self.fd, s):]
                except BlockingIOError:
                    assert time.time() < end, f'the program took no key for 20 s, {self.unread()} bytes wait for it'
                    time.sleep(.01)
        finally: os.set_blocking(self.fd, True)

    def unread(self):
        """How many bytes of what was sent the program has not read yet. The terminal holds 1024, and a send waits then. The number is TIOCPTYGNAME of macOS, the name of the program's side, which Python gives only from 3.13 on."""
        name = fcntl.ioctl(self.fd, 0x40807453, bytes(128)).split(b'\0')[0]; side = os.open(name, os.O_RDWR | os.O_NOCTTY)
        try: return struct.unpack('i', fcntl.ioctl(side, termios.FIONREAD, bytes(4)))[0]
        finally: os.close(side)

    def take(self, ms, until=None, quiet=None):
        """Read until these bytes came, or nothing has come for so long, or the time is over. True if they came."""
        end, got = time.time() + ms / 1000, b''
        while time.time() < end:
            r, _, _ = select.select([self.fd], [], [], (quiet or ms) / 1000 if until is None else max(0, end - time.time()))
            if not r:
                if until is None: break
                continue
            try: b = os.read(self.fd, 1 << 16)
            except OSError: b = b''
            if not b: self.gone = True; break   # it has ended
            got += b
            if b'\x1b[c' in b and until != b'\x1b[c': os.write(self.fd, ANSWERS)   # it asks again after its window changed
            if until and until in got: break
        self.buf += got
        if self.pictures: self.read()
        else: self.buf = b''
        return bool(until) and until in got

    def read(self):
        """Take the pictures and the rows out of what came: of each row its pieces, as picture, column on the screen, first column of the picture and how many."""
        for m in ROW.finditer(self.buf): self.row = m[1].decode(errors='replace')
        last = 0
        for m in SAYS.finditer(self.buf):
            last = m.end()
            if m['keys'] is not None:
                k = dict(p.split(b'=') for p in m['keys'].split(b',') if b'=' in p)
                if k.get(b'a') == b'T':
                    try: self.images[int(k[b'i'])] = (int(k[b's']), int(k[b'v']), pathlib.Path(base64.b64decode(m['data']).decode()).read_bytes())
                    except OSError: pass
                elif k.get(b'a') == b'd': self.images.pop(int(k.get(b'i', 0)), None)
            elif m['clear']: self.rows = {}
            elif m['y']: self.y, self.x = int(m['y']), int(m['x']); self.rows[self.y] = []
            else:
                n = 1 if not m['more'] else 2 + int(m['again'] or 0)
                self.rows[self.y].append((int(m['r']) << 16 | int(m['g']) << 8 | int(m['b']), self.x, MARKS.index(ord(m['col'].decode())), n)); self.x += n
        self.buf = self.buf[last:]

    def settle(self, ms=450):
        """Until it has drawn nothing for so long: a movement is over then. What was sent before has to be taken first: on a full Mac that comes later than any pause."""
        self.taken(); self.take(8000, quiet=ms)

    def drawn(self):
        """The Floor writes this file anew with each picture, thus also after each key, whether that does something or not."""
        try: s = self.state_file.stat(); return s.st_ino, s.st_mtime_ns
        except OSError: return None

    def taken(self, secs=10):
        """Until there is a picture that is newer than the last key. The help writes only its words."""
        before, self.before = self.before, None
        if before is None: return
        end = time.time() + secs
        while self.drawn() == before and not self.gone and not self.helps() and time.time() < end: self.take(20, quiet=20)

    def helps(self):
        try: return (self.d / '.shown.txt').read_text().find('the keys are shown, in place of the screen') >= 0
        except OSError: return False

    def calm(self):
        """An answer, and Enter in the list, count once what they are for has stood there for 0.3 s. Nothing on the screen says so, thus this waits until the picture has not changed for longer than that."""
        self.settle()

    def does(self, keys, ms=450):
        opens = keys.strip('gGjk') == '\r' and 'enter_open' in self.state().get('keys', '')   # the foot of the list says what Enter does
        if '\x01' in keys or opens: self.calm()
        self.send(keys); self.settle(ms)
        assert not opens or until(self, lambda: self.state().get('screen') == 'entry'), f'the card did not open: {self.state()}'

    def to(self, id, whole=False):
        """The mark in the list goes to the row whose ID begins like this, or is this, wherever its place is. Each key is waited for: on a full Mac they pile up, and the mark would go on after it was read."""
        at = lambda: self.state().get('id', ''); self.does('g', 200); until(self, lambda: self.state().get('row') == '0')
        for _ in range(30):
            was = at()
            if was == id or not whole and was.startswith(id): return True
            self.does('j', 120)
            if not until(self, lambda: at() != was, 10): return False   # the end of the list
        return False

    def state(self):
        try: return dict(p.split('=', 1) for p in self.state_file.read_text().split())
        except OSError: return {}

    def shot(self, file, under=None):
        """What the terminal would show: the pictures with their alpha over its ground, or over a picture as the wallpaper."""
        from PIL import Image
        cols, rows = self.size
        out = Image.new('RGBA', (cols * 16, rows * 33), (0, 0, 0, 255)) if under is None else under.convert('RGBA').resize((cols * 16, rows * 33))
        for y in range(1, rows + 1):
            for id, x, first, n in self.rows.get(y, []):
                i = self.images.get(id)
                if i: out.alpha_composite(Image.frombytes('RGBA', (i[0], i[1]), i[2]).crop((first * 16, 0, (first + n) * 16, 33)), ((x - 1) * 16, (y - 1) * 33))
        out.paste(letters(self.row, cols), (0, (rows - 1) * 33))
        pathlib.Path(file).parent.mkdir(parents=True, exist_ok=True)
        out.convert('RGB').save(file, optimize=True)

    def kill(self, sig=signal.SIGKILL):
        os.kill(self.pid, sig); os.close(self.fd); end = time.time() + 30   # the terminal first: a program ends only once what it wrote is read or gone
        while not os.waitpid(self.pid, os.WNOHANG)[0]:
            if time.time() > end: raise TimeoutError(f'the program {self.pid} does not end, 30 seconds after signal {int(sig)}')
            time.sleep(.01)

    def close(self):
        self.send('\x7f'); self.settle(300); self.send('q')
        for _ in range(50):
            if os.waitpid(self.pid, os.WNOHANG)[0]: return
            self.take(100, quiet=100)
        self.kill()

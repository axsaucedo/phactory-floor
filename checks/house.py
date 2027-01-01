"""A ph of our own, and a window of it that does what Ghostty does with a picture: it opens the file when the picture is sent.
For checks inside ph. The owner's ph is not touched: folder, socket and the stand-in named ph are ours, and the daemon is ended by its id."""
import base64, ctypes, json, os, pathlib, re, select, shutil, signal, socket, subprocess, time
import hand
P = pathlib.Path(hand.TMP) / 'p'
PH = shutil.which('ph')

def me():
    """This program by its whole path. As PH_TERMINAL of a ph of our own its keys count there as those of a person at a terminal, and nowhere else."""
    b = ctypes.create_string_buffer(4096); ctypes.CDLL('/usr/lib/libproc.dylib').proc_pidpath(os.getpid(), b, 4096); return b.value.decode()

class House:
    def __init__(self, cols=130, rows=50):
        shutil.rmtree(P, ignore_errors=True); P.mkdir(parents=True)
        self.sock = pathlib.Path('/tmp') / f'floor-{os.getpid()}.s' if len(str(P / 's')) > 100 else P / 's'
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('PH_')} | {'PH_DIR': str(P), 'PH_SOCK': str(self.sock), 'PH_NOTIFY_DRY': str(P / 'banners'), 'PH_CAFFEINATE': '/usr/bin/true', 'PH_DEFAULT_CMD': '/bin/sh', 'PH_VIEW_OPEN': str(P / 'open'), 'BOARD_METRICS': '/usr/bin/false', 'PH_STORES': str(P / 'stores'), 'METRICS_DATA': str(P / 'metrics-data')}
        # Without this a ph of a check reads no history at all, and nobody would see if it read a real one.
        (P / 'stores').mkdir(); (P / 'stores/claude').symlink_to(hand.HOME / '.claude')
        (P / 'open').write_text(f'#!/bin/sh\necho "$1" >> "{P}/opened"\n'); (P / 'open').chmod(0o755)
        # A new ph starts its phantom, which is a real session. Here there is none, and if one came it would be a program that only waits.
        (P / 'settings.json').write_text('{"phantom": "off"}'); (P / 'bin').mkdir()
        (P / 'bin/claude').write_text('#!/bin/sh\nexec cat\n'); (P / 'bin/claude').chmod(0o755); self.env['PATH'] = f'{P / "bin"}:{self.env["PATH"]}'
        self.before(); assert self.env['HOME'] == str(hand.HOME), 'a ph of a check never starts in the home of a person'
        self.size = cols, rows; self.starts()

    def starts(self, *more):
        """The daemon, and a window of it."""
        self.daemon = subprocess.Popen([PH, 'daemon', str(self.sock), str(P / 'layout.json'), str(P / 'log.jsonl'), *more], env=self.env, cwd=P, stdin=subprocess.DEVNULL, stdout=open(P / 'daemon.log', 'a'), stderr=subprocess.STDOUT)
        for n in range(100):   # the socket of one that has ended may still be there
            self.s = socket.socket(socket.AF_UNIX)
            try: self.s.connect(str(self.sock)); break
            except OSError:
                self.s.close()
                if n == 99: raise
                time.sleep(0.1)
        facts = {'fg': '', 'bg': '', 'cursor': '', 'palette': [], 'cell_w': 16, 'cell_h': 33}
        self.frame(b'J', json.dumps({'op': 'ui', 'cols': self.size[0], 'rows': self.size[1], 'pane': '', 'ascii': False, 'kitty': True, 'shader': False, 'other_shader': False, 'pictures': True, 'tty': '', 'hint': None, 'cwd': str(P), 'facts': facts, 'v': 5}).encode())
        self.buf = b''; self.window(1)

    def again(self, between=lambda: None):
        """ph ends as at a logout, by the id of our own daemon, and starts with what it had: that is what `ph restart` does."""
        self.daemon.send_signal(signal.SIGTERM); self.daemon.wait(20); self.s.close(); between(); self.starts('restore')

    def before(self): """Something more before ph starts."""
    def frame(self, kind, b): self.s.sendall(kind + len(b).to_bytes(4, 'big') + b)
    def types(self, keys, wait=0.6): self.frame(b'I', keys if isinstance(keys, bytes) else keys.encode()); return self.window(wait)
    def ph(self, *a): return subprocess.run([PH, *a], env=self.env, cwd=P, capture_output=True, text=True)

    def window(self, seconds):
        """Read what the window gets for so long, and open the file of each picture as it comes: how many came, and how many had no file."""
        end = time.time() + seconds; came = gone = 0
        while (left := end - time.time()) > 0:
            if not select.select([self.s], [], [], left)[0]: break
            b = self.s.recv(1 << 16)
            if not b: break
            self.buf += b; last = 0
            for m in re.finditer(rb'\x1b_G([^;\x1b]*);([^\x1b]*)\x1b\\', self.buf):
                last = m.end(); keys = m[1].split(b',')
                if b't=f' in keys and b'a=T' in keys:
                    came += 1; gone += not os.path.exists(base64.b64decode(m[2]).decode())
            self.buf = self.buf[last:][-20000:]
        return came, gone

    def read(self):
        """The transcripts that this ph has read, by its own index."""
        self.ph('index'); return [str(pathlib.Path(s['path']).resolve()) for l in (P / 'index/sessions.jsonl').read_text().splitlines() if 'path' in (s := json.loads(l))]

    def close(self):
        read = self.read(); self.stop(); assert read == [str(hand.made.resolve())], f'it read {len(read)} transcripts, and not only the made-up one'

    def stop(self):
        self.daemon.send_signal(signal.SIGTERM)
        try: self.daemon.wait(5)
        except subprocess.TimeoutExpired: self.daemon.kill()
        self.sock.unlink(missing_ok=True)

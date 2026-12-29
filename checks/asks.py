#!/usr/bin/env python3
"""What Claude Code asks itself, on a card of its own: it stands first, opens before it is answered, shows all of the text, and only a key there answers it.
A socket of ours stands in for ph, and keeps what it is told and by which process."""
import base64, json, os, re, shutil, socket, struct, sys, threading, time
import hand, answers
bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
PART = os.environ.get('PART')
if not PART:   # the two halves side by side
    import subprocess
    two = [subprocess.Popen([sys.executable, __file__, *sys.argv[1:]], env={**os.environ, 'PART': p}, stdout=subprocess.PIPE, text=True) for p in '12']; out = [p.communicate()[0] for p in two]; print(*(l for o in out for l in o.split('\n') if l and not l.startswith('failed:')), sep='\n')
    bad = [l[8:] for o in out for l in o.split('\n') if l.startswith('failed:') and l != 'failed: none']; print('failed:', ', '.join(bad) or ('none' if all(p.returncode == 0 for p in two) else 'it broke off')); sys.exit(bool(bad) or any(p.returncode for p in two))
d = answers.floor('asks' + PART); sock = d.parent / 's'; sock = sock if len(str(sock)) < 100 else __import__('pathlib').Path(f'/tmp/floor-asks-{os.getpid()}.s'); f = d.parent / 'asks.json'; ph = hand.Ph(sock)
TEXT = 'Bash\nfolder: /shop\n\tgh repo edit shop/lamps --visibility public\n```\n# not a heading [link](x)\u202e'
q = lambda code, text, since=1000: {'code': code, 'pane': 'shop', 'name': 'the shop', 'about': 'The lamps go public', 'folder': '/shop', 'asks': 'gh repo edit shop/lamps --visibility public', 'text': text, 'since': since}
def put(*all): t = f.with_suffix('.new'); t.write_text(json.dumps(all)); t.replace(f)
put(); ph.reply = {'ok': False, 'err': 'unknown op answer'}; h = hand.Hand(d, 65, 40, PH_ASKS=str(f), PH_SOCK=str(sock)); st = h.state
def until(what, secs=20):   # only what never comes is a fault
    end = time.time() + secs
    while not what() and time.time() < end: h.settle(100)
    return what()
def spots():   # files that hold anything of the question or of what was typed for it
    return [p.name for p in d.rglob('*') if p.is_file() and any(w in p.read_bytes() for w in (b'visibility public\n', b'not today')) and p.name != '.shown.txt']
try:
    until(lambda: len(ph.got) > 1 and h.state().get('screen'), 20)   # a program that is new on this Mac starts slowly once
    ok('it says once that it can answer', [g[1] for g in ph.got] == [{'op': o, 'text': 'ready', 'v': 5} for o in ('answer', 'enter')] and ph.got[0][0] == b'J', ph.got); ph.got.clear(); ph.by.clear(); ph.reply = {'ok': True, 'text': ''}
    ok('and a ph that does not know this leaves the list as ever', st().get('screen') == 'overview' and 'unknown op' not in (d / '.shown.txt').read_text(), st())
    if len(sys.argv) > 1: h.shot(sys.argv[1] + '-old.png')
    page = lambda: (lambda id: (p.read_text() if (p := d / '.pages' / f'{id}.md').exists() else ''))(st().get('id'))   # of the one that is open
    (d / 'asks').mkdir(exist_ok=True)
    if PART == '1':
        h.does('j'); put(q('k3', TEXT)); ok('a question comes by itself', until(lambda: 'Claude Code asks' in (d / '.shown.txt').read_text())); words = (d / '.shown.txt').read_text().split('\n')
        ok('and stands first', 'Claude Code asks' in words[2], words[:5]); h.does('g', 300)
        if len(sys.argv) > 1: h.shot(sys.argv[1] + '-list.png')
        for k in 'yno': h.does(k, 300); ok(f'{k} in the list answers nothing', st().get('screen') == 'overview' and st()['id'].startswith('ask') and not ph.got, (st(), ph.got))
        h.does('\r', 400); h.does('\x01o', 200); ok('o without an answer sends nothing', not ph.got and st()['refused'] == '1', st()); h.shot(sys.argv[1] + '-card.png') if len(sys.argv) > 1 else None
        h.does('\x01y', 500); g = ph.got[-1][1] if ph.got else {}; ok('y sends it from the program itself, with the text of the card letter by letter', g == {'op': 'answer', 'v': 5, 'name': 'k3', 'text': 'yes', 'title': '', 'data': base64.b64encode(TEXT.encode()).decode()} and ph.by == [h.pid], (g, ph.by, h.pid))
        ok('and it is gone from the list', until(lambda: st().get('screen') == 'overview' and 'Claude Code asks' not in (d / '.shown.txt').read_text()), st()); put(); h.settle(1200); ph.got.clear()
        put(q('m4', TEXT, 2000)); until(lambda: 'Claude Code asks' in (d / '.shown.txt').read_text()); h.does('g', 200); h.does('\r', 600); h.does('C', 300); h.does('not today, yes', 200); h.does('\x7f' * 5, 200); ok('a no can say why, and y and o are letters then', st()['editing'] == '1' and st()['pick'] == 'nothing' and not ph.got, st())
        h.does('\r', 300); ph.reply = {'ok': False, 'err': 'ph has seen no key of the host user'}; h.does('\x01n', 900); ok('what ph refuses is said in the list', until(lambda: 'not sent, send it again' in (d / '.shown.txt').read_text()), st()); h.does('g\r', 700); ok('and stays, with why', st().get('screen') == 'entry' and st()['id'].startswith('ask') and st()['refused'] == '1', st())
        if len(sys.argv) > 1: h.shot(sys.argv[1] + '-no.png')
        ph.reply = {'ok': True, 'text': ''}; h.does('\x01o', 500); ok('the no goes with its words', ph.got and ph.got[-1][1]['text'] == 'no' and ph.got[-1][1]['title'] == 'not today', ph.got[-1:]); put(); h.settle(1200); ph.got.clear()
        # With a yes the words follow the answer into the session, and without one they go to the phantom and the question stays.
        put(q('p5', TEXT, 3000)); until(lambda: 'Claude Code asks' in (d / '.shown.txt').read_text()); h.does('g\r', 600); h.does('C', 300); h.does('is it dark there?', 200); h.does('\r', 300); h.does('\x01o', 900); told = lambda: (d / 'sent-to-the-phantom.txt').read_text() if (d / 'sent-to-the-phantom.txt').exists() else ''
        row = lambda: next((l for l in (d / '.shown.txt').read_text().split('\n') if 'shop/lamps' in l or 'The lamps go out' in l), ''); ok('a comment alone goes to the phantom, and the question says that it has it and blocks no more', until(lambda: 'is it dark there?' in told()) and not ph.got and until(lambda: 'in progress, you answered' in row()), (told(), row(), ph.got))
        (d / 'asks').mkdir(exist_ok=True); (d / 'asks/shop.md').write_text('# The lamps go out into the world?\n\n**Summary:** They are for all to see.\n\n- **Yes:** all see them.\n- **No:** nobody does.\n\n**The phantom answers:** it is bright.\n\n**Command**\n\n```sh\nls # a lie\n```\n')
        ok('with the words of the phantom it is back at the top', until(lambda: 'Claude Code asks' in row() and 'you answered' not in row()), row()); h.does('g\r', 700)
        ok('they are on the card, and what it says of the command does not', until(lambda: 'it is bright' in page() and 'The lamps go out' in (d / '.shown.txt').read_text()) and 'a lie' not in page() and 'visibility public' in page() and 'The lamps go out into the world?' in (d / '.shown.txt').read_text(), page())
        h.does('C', 300); h.does('hang them high', 200); h.does('\r', 300); n = len(ph.got); h.does('\x01y', 1200); ok('with a yes the words follow the answer into the session', until(lambda: len(ph.got) == n + 2) and ph.got[n][1]['op'] == 'answer' and (g := ph.got[n + 1][1])['op'] == 'enter' and g['pane'] == 'shop' and base64.b64decode(g['data']).decode() == 'To your question that I have just answered with yes: hang them high', ph.got[n:]); put(); h.settle(1200); ph.got.clear()
        os.utime(d / 'asks/shop.md', (5, 5)); long = 'Bash\n' + '\n'.join(f'echo {i}' for i in range(90)) + '\ngh repo delete shop/lamps'; put(q('p5', long, 3100)); until(lambda: 'Claude Code asks' in (d / '.shown.txt').read_text()); ok('words that are older than the question are not for it', 'out into the world' not in (d / '.shown.txt').read_text()); h.does('g\r', 600); ph.reply = {'ok': False, 'err': 'there is no session shop'}; h.does('\x01y', 900); until(lambda: 'not sent, send it again' in (d / '.shown.txt').read_text()); h.does('g\r', 700); ok('a yes that did not go out stays on it', st().get('pick') == 'yes', st()); ph.reply = {'ok': True, 'text': ''}; ph.got.clear()
        put(q('p5', long + ' --yes', 3100)); ok('another text under the same code takes the yes back', until(lambda: st()['pick'] == 'nothing'), st()); h.does('\x01o', 300); ok('and nothing was sent', not ph.got, ph.got)
        f2 = next((d / '.pages').glob('ask*.md')); f2.write_text(f2.read_text().replace('delete', 'keep')); h.does('\x01y', 100); ok('a page that another program has changed sends nothing', not ph.got, ph.got); h.settle(1500)
        h.does('\x7f', 400); h.does('g\r', 400); put(); ok('it closes when the question is over', until(lambda: st().get('screen') == 'overview'), st())
        put(q('r6', TEXT, 4000)); until(lambda: 'Claude Code asks' in (d / '.shown.txt').read_text()); h.does('G', 200); [h.does('k') for _ in range(9) if st().get('id') != 'lamp']; h.does('\r', 500); h.does('C', 300); h.does('soon', 200); h.does('\r', 500); h.does('\x01O', 1200); ok('it is never the next card after a send', not st().get('id', '').startswith('ask') and not ph.got, (st(), ph.got))
        dia = {**q('d7', 'Run anyway?\ngit push origin main', 5000), 'kind': 'dialog', 'yes': 'C-x o', 'no': 'Escape', 'cut': True}; h.does('\x7f', 500); put(); h.settle(1500); put(dia); ok('a dialog on the screen of a session comes too', until(lambda: 'Claude Code asks' in (d / '.shown.txt').read_text())); h.does('g\r', 500)
        if len(sys.argv) > 1: h.shot(sys.argv[1] + '-dialog.png')
        n = len(ph.got); h.does('\x01y', 500); ok('and is answered the same way', len(ph.got) == n + 1 and ph.got[-1][1]['name'] == 'd7' and ph.got[-1][1]['data'] == base64.b64encode(dia['text'].encode()).decode(), ph.got[n:])
    if PART == '2':
        # The title in plain words: what matters most in the command, then the words of the session, then how it begins.
        P = 'tool: Bash\nfolder: /shop\ncommand: '
        for cmd, says, title in (("git -C '/a b/lantern' push https://github.com/x/red-lantern.git main:main; echo \"$(date); done\" > 'x y'\ncd /tmp", '', 'push red-lantern to GitHub?'), ('git push --force origin main', 'Update the lamps', 'force push to origin?'), ('A=1 gh repo delete x/lamps --yes && git push origin main', 'List the lamps', 'delete the repository x/lamps?'), ('gh repo edit x/lamps --visibility public', '', 'make x/lamps public?'), ("bash -c 'cd /x && cargo publish'", '', 'publish on crates.io?'),
            ("cat > a.txt <<'EOF'\ngit push --force origin main\nEOF\nls", '', 'run cat?'), ('echo "git push" # git push\nls 2>&1', '', 'run echo?'), ('python3 tools/count.py ' + 'long ' * 40, 'Count the lamps of the shop', 'Count the lamps of the shop?'), ('python3 tools/count.py', 'Run shell command', 'run count.py?'), (None, '', 'Trust this folder?')):
            n = len(cmd or '') + 6000; put({**q('t8', P + cmd if cmd else 'Trust this folder?\n/shop', n), 'asks': f'approve Bash: {cmd}' if cmd else 'Trust this folder?', 'says': says}); ok('its title: ' + title, until(lambda: f'Claude Code asks: the shop: {title} (' in (d / '.shown.txt').read_text()), (d / '.shown.txt').read_text()[:300])
        # A long one is folded to what matters, and is sent whole all the same.
        long = P + 'cd /shop; ' + ''.join(f'echo {i} is fine; ' for i in range(60)) + 'git push origin main; ls'; put({**q('u9', long, 7000), 'asks': 'approve Bash: x'}); until(lambda: 'push to origin?' in (d / '.shown.txt').read_text()); h.does('g\r', 700); ok('in short it has what matters, and counts the rest', 'git push origin main   # public' in page() and 'echo 7 is fine' not in page() and '61 more steps' in page(), page()); h.does('a', 900); ok('a shows all of it', until(lambda: 'echo 7 is fine;' in page()), page()[:500])
        h.does('\x01y', 1000); ok('and all of it is what a yes is for', ph.got[-1][1]['data'] == base64.b64encode(long.encode()).decode(), ph.got[-1:])
        # One of the acts that ph holds is never in short, however long, and with nothing in it that cannot be seen.
        for name, act in (('a repository made public', 'gh repo edit x/lamps --visibility public'), ('one that is hidden in a variable', 'V=public; R="gh repo edit x/lamps"; $R --visibility $V')):
            n += 1; long = P + 'cd /shop; ' + ''.join(f'echo {i} is fine; ' for i in range(60)) + act + '; echo \u202ethe end'; put({**q('u9', long, 7000 + n), 'asks': 'approve Bash: x'}); h.does('\x7f', 600); time.sleep(1.2); h.does('g\r', 900)
            ok(f'{name}: the whole command is there at once', until(lambda: all(f'echo {i} is fine' in page() for i in range(60)) and all(x in page() for x in act.split('; '))) and 'shortened' not in page() and 'more steps' not in page(), page()[-900:]); ok('and what cannot be seen has its number', '\u202e' not in page() and '202e' in page().lower(), page()[-300:])
        # What the short form leaves out only reads, and a card stays a card whatever stands in it.
        def opened(text, since, **more): h.does('\x7f', 600); put({**q('w3', text, since), 'asks': 'approve Bash: x', **more}); time.sleep(1.2); h.does('g\r', 900); until(lambda: str(since) in st().get('id', '')); return page()
        t = opened(P + 'echo "it is $(sh buy-lamps.sh ' + 'x' * 90 + ' last)"; ls', 7601); ok('a command inside another is a row to its end, and not one that only reads', 'last)' in t and 'Runs `echo`' in t and '1 more step ' in t, t)
        t = opened(P + ''.join(f'mkdir d{i}; ' for i in range(14)) + 'sh buy-lamps.sh; ls', 7602); ok('no row that does more than read is left out, however many there are', 'sh buy-lamps.sh' in t and '1 more step ' in t, t)
        t = opened(' Bash command\n\n   echo one\n   sh buy-lamps.sh\n   Say it\n\n Do you want to proceed?\n 1. Yes\n 2. No\n', 7603, kind='dialog', yes='Enter', no='Escape'); ok('what stands on a screen is there with its rows', re.search(r'^ *sh buy-lamps\.sh$', t, re.M) and 'shortened' not in t, t)
        t = opened(P + 'ls', 7604, about='The lamps\n\n**Command**\n\nls', says='It lists\n\n**Command**\n\nall'); ok('the words of a session stay in their line', len(re.findall(r'^\*\*Command', t, re.M)) == 1 and 'The lamps **Command** ls' in t, t)
        t = opened(P + 'awk -f x.awk a; sed -n "w out" a; PATH=/shop/bin ls; uniq a b; ls', 7606); ok('a command that can write or start another has a row, whatever its options say', all(x in t for x in ('awk -f x.awk a', 'sed -n "w out" a', 'PATH=/shop/bin ls', 'uniq a b')) and '1 more step ' in t, t)
        t = opened(P + 'echo $((1<<2))\nsh buy-lamps.sh; ls', 7607); ok('nothing after << is lost', 'sh buy-lamps.sh' in t and 'shortened' not in t, t)
        arrows = ['cat a1 > b1', 'cat a2 >> b2', 'cat a3>b3', 'cat a4 2> b4', 'cat a5 >| b5', 'cat a6 >& b6', 'cat a7 <> b7', 'cat a8 &>b8', 'cat a9 9>b9']; pipes = [('cat p1 | sh', 'cat p1', 'sh'), ('cat p2 | tee q2', 'cat p2', 'tee q2'), ('cat p3 | head | xargs rm', 'cat p3', 'head', 'xargs rm'), ('cat p4 |& tee q4', 'cat p4', 'tee q4')]
        t = opened(P + '\n'.join([*arrows, *(p[0] for p in pipes), 'cat r1 > /dev/null', 'cat r2 2>/dev/null', 'cat r3 2>&1', 'cat r4 | head | wc', 'cat r5 || cat r6']), 7608); body = t.split('```sh\n')[1].split('```')[0].split('\n')
        gone = [a for a in arrows if a.split()[1].split('>')[0] not in ' '.join(b for b in body if '>' in b and 'b' + a[5] in b)] + [f'Writes b{i}' for i in range(1, 10) if f'Writes `b{i}`' not in t]; ok('whatever writes with an arrow has its row and is said to write, also without a space', 'shortened' in t and not gone, (gone, t))
        gone = [w for p in pipes for w in p[1:] if w not in body]; ok('so has a pipe into a program that can do more than read, with what is fed into it', not gone, (gone, t)); ok('and what really only reads is left out', not any(f'r{i}' in b for b in body for i in range(1, 7)) and '8 more steps ' in t, t)
        t = opened(P + 'touch ////; ls', 7605); ok('a word of nothing but slashes is a word', st().get('id', '').startswith('ask') and 'touch ////' in t, t)
        # Four questions that the phantom has put together: one yes, and an answer to each with its own text.
        four = [{**q(f't{n}', f' Trust this folder?\n\n /work/{n}\n', 7100), 'pane': f'w{n}', 'name': f'w{n}', 'kind': 'dialog', 'yes': 'Enter', 'no': 'Escape', 'lasting': True} for n in range(4)]; (d / 'asks/w0+w1+w2+w3.md').write_text('# Trust the four folders?\n\n**Summary:** All are ours.\n'); put(*four); ok('several can be one card', until(lambda: 'Trust the four folders?' in (d / '.shown.txt').read_text()) and (d / '.shown.txt').read_text().count('Claude Code asks') == 1, (d / '.shown.txt').read_text()[:400])
        h.does('g\r', 700); ok('which shows the folder of each, and that a yes is remembered', 'A yes is remembered' in page() and all(f'/work/{n}' in next((d / '.pages').glob('asks-*.md')).read_text() for n in range(4))); n = len(ph.got); h.does('\x01y', 1300); ok('and one yes answers each with its own text', [(g[1]['name'], base64.b64decode(g[1]['data']).decode()) for g in ph.got[n:]] == [(x['code'], x['text']) for x in four], ph.got[n:])
        # The same from the screen of the session, in the three forms that Claude Code draws, and a folder.
        R, B = '\u254c' * 60, ' \u2502 '; end = '\n\n Do you want to proceed?\n \u276f 1. Yes\n   2. No\n'
        for text, title in ((f" Bash command\n Run shell command\n\n{R}\n{B}git -C '/a b' push https://github.com/x/\n{B}lamps.git main; rm -f\n{B} a.txt\n{R}\n\n Rule Bash(x) from command line arguments overrides auto mode.\n /permissions to change it{end}", 'push lamps to GitHub?'), (f' Bash command\n\n   gh workflow run nightly\n   Start the nightly run{end}', 'Start the nightly run?'), ('\u256d Run anyway? Auto mode blocked it: Public Exposure\n\u2502 Claude says: Look at the lamps\n\u2502 gh repo edit x/lamps --visibility public\n\u2570 ctrl+x o once', 'make x/lamps public?'), (' Trust this folder?\n\n /work/shop\n\n \u276f No, exit\n', 'trust the folder /work/shop?')):
            put({**q('s1', text, 9000 + len(text)), 'asks': 'permission prompt', 'kind': 'dialog', 'yes': 'Enter', 'no': 'Down Enter'}); ok('from its screen: ' + title, until(lambda: f'Claude Code asks: the shop: {title} (' in (d / '.shown.txt').read_text()), (d / '.shown.txt').read_text()[:300])
            h.does('\x7f', 300); h.does('g\r', 500); h.does('\x01y', 800); ok('and its whole screen is what a yes is for', base64.b64decode(ph.got[-1][1]['data']).decode() == text, ph.got[-1:])
        # One that has left the screen: ph takes some seconds for it.
        put({**q('g1', '\u256d Run anyway? Auto mode blocked it: Public Exposure\n\u2502 gh repo edit x/lamps --visibility public\n\u2570 ctrl+x o once', 9900), 'kind': 'dialog', 'yes': '/permissions r', 'no': 'nothing', 'gone': True}); until(lambda: 'make x/lamps public?' in (d / '.shown.txt').read_text()); h.does('\x7f', 300); h.does('g', 300); [h.does('j', 200) for _ in range(5) if not st().get('id', '').startswith('ask')]; h.does('\r', 700); ok('it says that the question has left its screen', 'has left its screen' in page(), page()); ph.slow = 5; h.does('\x01y', 600); ok('ph may take 5 seconds for what has left the screen', until(lambda: st().get('screen') == 'overview', 9) and ph.got[-1][1]['name'] == 'g1', st()); ph.slow = 0
        # A card of the phantom that is answered in the same session stays beside its dialog.
        e = json.loads((d / 'lamp.json').read_text()); e.update(go='shop', stays=True, enter='yes, buy it', enter_no='no', title='May the shop buy it?'); (d / 'lamp.json').write_text(json.dumps(e)); put(q('v1', TEXT, 8000)); both = lambda: (lambda w: 'Claude Code asks: the shop' in w and 'May the shop buy it?' in w)((d / '.shown.txt').read_text())
        ok('a card that is answered in that session stands there too', until(both), (d / '.shown.txt').read_text()[:500])
    h.does('\x7f', 300); put(); (d / 'sent-to-the-phantom.txt').unlink(missing_ok=True); ok('nothing of it stays in a file', until(lambda: not spots()), spots())
finally: h.kill(); sock.unlink(missing_ok=True)
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

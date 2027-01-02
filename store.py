#!/usr/bin/env python3
"""Phactory Floor, for the phantom:

  board add ID --title "QUESTION?" --project NAME --summary "OVERVIEW" --kind KIND [--step STEP] --yes "WHAT THEN HAPPENS" --no "WHAT THEN HAPPENS"
            --guess MINUTES [--later MINUTES] --place N | --before ID | --after ID [--ask "NAME. DETAILS"]... [--file "NAME=/WHOLE/PATH"]... [< TEXT.md]
                 The title is the question, and the card shows it once. TEXT.md is optional: 1 sentence for what the title leaves out, at least 20 letters.
                 The same command with the same ID changes a card and opens it again.
       --summary the overview, in at most 20 lines and 1,900 letters. docs/cards.md has a template for each kind of card.
       --kind    review, decision or permission. A review has a --step: Research, ADRs or Verification, and --checked "2 of 4" says how much of a
                 Verification is proven.
       --guess   how long agents work after a yes, or 0 if it starts no work. A new card needs it, and it stands beside the robot in hours. --later
                 MINUTES is what may follow after another yes, and shows from 60 minutes up. A card that is open or in progress keeps both,
                 unless you give them. One that is settled needs its --guess again.
       --place   a new card needs its place: --place N, --before ID or --after ID. An open card that you change keeps its place.
       --ask     one of several things to approve. They can be answered by one yes, or each by itself.
       --ways "2" the overview has a numbered list, and a yes takes this number. A comment beside the yes goes along with it, and counts where it says
                 something else. A decision with a numbered list needs --ways or --ask.
       --work ID the piece of work that it belongs to. A yes goes to that piece.
       --holds PANE, --blocks, --from PANE   only for a permission that approved work needs: to publish, push, merge, delete, change a setting. With
                 --holds that session stands still at it, with --blocks none does. A review and a decision are always Open.
       --enter PANE "TEXT OF A YES" "TEXT OF A NO", in place of --yes and --no: the answer is entered in that session to the letter, as if the host
                 user had typed it there. The card shows both texts, and leaves when the session goes on. With --blocks it is for a session that does
                 not stand still at it: the card stays, and ph enters the words also while it works.
       --gives PANE --ends "WHERE IT ENDS", with a guess above 0: a yes makes the piece of work by itself, with the words and the card as its source, and
                 gives it to that session. You hear it in one line.
       --new /WHOLE/PATH, in place of --summary, --file and a text: a card that comes back after comments. The page says only what is new since they
                 saw it, with one link to all the rest. The comments that were sent are put aside, and none is lost.
  board top ID PLACE      move an open card to this place, 1 or more. The others move down
  board end ID "WHY"      it is settled: it goes from the list, and stands under Done
  board back ID PLACE     they answered with words, and it needs them again, at that place. For the question of a session: its short ID, or board back PANE
  board score ID NOW LATER   other numbers beside the robot, in hours. The guess stays, and the card isn't asked anew
  board ls                what is open, in its order. What the host user has written and not sent is not shown

Each entry also has a short ID of three signs, which the host user sees, the question of a session too. It never changes and is
not used for another, nobody chooses it, and each command takes it in place of the ID. The same question of the same session has the same one again.

How to write a card: docs/cards.md beside this file.
The floor itself uses cards, save ID and send ID. Entries are files in $BOARD_DIR, and what is sent is added to $PH_NOTES."""
import argparse, fcntl, functools, hashlib, json, os, pathlib, random, re, signal, socket, struct, subprocess, sys, time
DIR = pathlib.Path(os.environ.get('BOARD_DIR', '.')).absolute()
KINDS = ('review', 'decision', 'permission'); STEPS = ('Research', 'ADRs', 'Verification'); TOP = 5
SIGNS = 'abcdefghjkmnpqrstuvwxyz23456789'   # without those that look alike: 0 and o, 1 and l and i

def refuse(why): sys.exit(f'floor: refused, {why}')
SEEN = None   # while a list is made, what each file held when it was first read. Whoever makes it has the lock
def text_of(p, errors='strict'):
    b = p.read_bytes() if SEEN is None or p not in SEEN else SEEN[p]
    if SEEN is not None: SEEN[p] = b
    return b.decode('utf-8', errors).replace('\r\n', '\n').replace('\r', '\n')
def put(p, text):
    if SEEN is not None: SEEN.pop(p, None)
    if p.exists() and p.read_bytes() == text.encode(): return
    p.parent.mkdir(parents=True, exist_ok=True); t = p.with_name(p.name + '.tmp'); t.write_text(text); t.replace(p)
def dump(p, d): put(p, json.dumps(d, ensure_ascii=False, indent=1))
def file(id, kind=''):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,40}', id): refuse('an ID is small letters, digits and -')
    return DIR / f'{id}{kind}.json'
BAD = {}
def read(p, *needs):
    """A card or an answer, or nothing where the file cannot be read: BAD says why. Such a file is never written, and never taken for one that is not there."""
    try: d = json.loads(text_of(p))
    except OSError as e: BAD[p.name] = e.strerror
    except UnicodeDecodeError as e: BAD[p.name] = f'byte {e.start + 1} is no letter'
    except json.JSONDecodeError as e: BAD[p.name] = f'it breaks off or is wrong in line {e.lineno}'
    else:
        good = isinstance(d, dict) and all(k in d for k in needs) and isinstance(d.get('asked', 0), (int, float))
        if good and ('id' not in needs or d['id'] == p.name.removesuffix('.json')): return d
        BAD[p.name] = 'it holds the ID of another card' if good else 'it holds something else'
CARD = ('id', 'title', 'state', 'holds')
def sound(id):
    """Nothing is done to a card while its file or its answer cannot be read."""
    for p, needs in ((file(id), CARD), (file(id, '.answer'), ())):
        if p.exists() and read(p, *needs) is None: refuse(f'{p.name} cannot be read: {BAD[p.name]}. Nothing is written to {id}. Put {p} right by hand')
def load(id):
    """An entry with what the owner wrote. A piece of work comes from ph work and has no file here."""
    f = file(id); a = file(id, '.answer')
    e = read(f, *CARD) if f.exists() else next((x for x in works() if x['id'] == id), None)
    if e is None: refuse(f'there is no {id}')
    w = read(a) if a.exists() else {}
    if w is None: e['unread'] = True
    e['answer'] = w = {'comments': [], 'whole': [], 'yes': None, **(w or {})}
    # Comments that an older version put aside when an entry was asked anew stand with the others again.
    for c in [c for c in w.get('past', []) if 'text' in c]: w['past'].remove(c); w['comments' if c.get('part') else 'whole'].append(c)
    return e
def all_of_them(): return [e for p in sorted(DIR.glob('*.json')) if not p.name.endswith('.answer.json') and (e := read(p, *CARD))]
def bad_shorts():
    """The three signs of cards that cannot be read, as far as they still stand in the file."""
    return {m[1]: n[:-5] for n in BAD if not n.endswith('.answer.json') and (m := re.search(r'"short": *"(\w{3})"', words_of(DIR / n)))}
def shown(e):
    """As the floor gets it. One whose answer cannot be read says so, and a mark stays: the floor takes it for one without words (save, send). It asks nothing meanwhile: a yes
    could not be written down, and the floor would enter it in its session all the same, and once more after the file is put right."""
    l = load(e['id']); l.get('unread') and put(DIR / '.unread' / e['id'], ''); return {**l, **e, 'answer': l['answer'], **({**dict.fromkeys(('go', 'enter', 'enter_no', 'yes', 'no', 'ways'), ''), 'asks': [], 'asked_as': 'unread', 'title': f'Your marks and comments here cannot be read now: {e["title"]}'} if l.get('unread') else {})}

KEPT = 10000
def known():
    """The three signs that questions of sessions have had, the oldest first: a line in .shorts has the signs, what is asked as a number without its words, and
    the ID of the entry. Of several lines for the same the last one counts."""
    SEEN is None or SEEN.pop(DIR / '.shorts', None)   # signed() adds to it in the middle of a list
    return [l.split(' ', 2) for l in words_of(DIR / '.shorts').splitlines() if l.count(' ') > 1]
def pages(work):
    """Every page of ph work by its ID: in the folder of its workstream, in that of the day on which it ended, or right in work as before there were any."""
    out = {}   # the open ones are looked for first, so that one which ends meanwhile is not missed
    for at in ('*/???.md', '???.md', 'done/*/???.md'): [out.setdefault(p.stem, p) for p in sorted(work.glob(at))]
    return out
def ever(work):
    """The IDs that pieces of work have or had. Of those that ended long ago only a line is left, in the file of their week."""
    return {*pages(work)} | {i for p in (work / 'done').glob('*.md') for i in re.findall(r'^- (\w{3}) ', p.read_text(errors='replace'), re.M)}
def taken(): return {e.get('short') for e in all_of_them()} | {*bad_shorts()} | ever(DIR.parent / 'work') | {k[0] for k in known()}   # one pool for cards, work and questions
def a_new_one(taken):
    """With a digit in it, it is never a word. Empty if none is left, and then the next list looks again."""
    free = lambda s: s not in taken and any(x.isdigit() for x in s)
    # All of them are many thousands, so they are gone through only when hardly any is left.
    s = next((s for _ in range(100) if free(s := ''.join(random.choices(SIGNS, k=3)))), '') or random.choice([s for s in (a + b + c for a in SIGNS for b in SIGNS for c in SIGNS) if free(s)] or ['']); s and taken.add(s); return s
def shorts():
    """Three signs for each entry that has none yet. Those of ended entries stay taken, since their files stay."""
    new = [e for e in all_of_them() if not e.get('short')]; all = taken() if new else set()
    for e in new: e['short'] = a_new_one(all); dump(file(e['id']), e)
def signed(rows, asks, sure):
    """Three signs for each question of a session. An entry keeps those that it has while words come to its menu, and when the menu goes and the words stay.
    ASKS are the questions that the floor has from ph itself: the ID of the entry, its panes, and the questions in it. A row beside one of them is shown there.
    SURE is false for whoever does not know these: the entry of a row is not written down then."""
    old = known(); at = {k: (n, s, id) for n, (s, k, id) in enumerate(old)}; all, used, new, its, among, last = None, set(), [], {r['go']: r for r in rows}, {}, {id: (s, k) for s, k, id in old}
    def sign(id, keys, early=()):
        nonlocal all
        s = next((at[k][1] for k in sorted((k for k in keys if k in at), key=lambda k: -at[k][0]) if at[k][1] not in used), '')
        # Before ph had named the session it was known by its pane. Only the very last line of this entry can be that.
        if not s and id in last and last[id][1] in early and last[id][0] not in used: s = last[id][0]
        if not s: all = all or taken(); s = a_new_one(all)
        if not s: return ''
        used.add(s); had = len(new)
        for k in keys:
            if k not in at or at[k][1] != s or sure and at[k][2] != id: at[k] = (len(old) + len(new), s, id); new.append(f'{s} {k} {id}\n')
        # An earlier question that comes again is the last one of its entry once more.
        if sure and last.get(id, ('',))[0] != s and len(new) == had: new.append(f'{s} {keys[0]} {id}\n')
        return s
    for id, panes, of in asks:
        since = float(of[0].rsplit('-', 1)[1])
        # What ph has waiting comes some seconds later. Only with a menu that is not older than this question it is about the same.
        s = sign(id, of + [k for p in panes if p in its and its[p]['menu_since'] > since - 5 for k in its[p]['keys']]); among.update({p: s for p in panes})
    for r in rows: r['short'] = among.get(r['go']) or sign(r['id'], r['keys'], r['early']); del r['keys'], r['early']
    if new:
        with open(DIR / '.shorts', 'a') as f: f.write(''.join(new))
    free(used | {last[id][0] for id in last.keys() & {*(DIR / '.order').read_text().split()}}); return rows
def free(waits):
    """There are 17,624 signs, and each menu takes some. Those of the questions of sessions stay taken until KEPT newer ones have come, or as long as they wait."""
    old = known(); signs = list(dict.fromkeys(s for s, _, _ in reversed(old)))
    if len(signs) <= KEPT: return
    stay = {*signs[:KEPT // 10 * 9], *waits}; t = DIR / '.shorts.tmp'; t.write_text(''.join(f'{s} {k} {id}\n' for s, k, id in old if s in stay)); t.replace(DIR / '.shorts')
def named_by(short): return [id for id, s in {id: s for s, _, id in known()}.items() if s == short]
def whole(id):
    """The ID that belongs to three signs, or the one that was given."""
    if file(id).exists(): return id
    return next((e['id'] for e in all_of_them() if e.get('short') == id), bad_shorts().get(id) or (named_by(id) or [id])[-1])

def named(project, title):
    """The project first, once."""
    return title if not project or title.lower().startswith(project.lower() + ':') else f'{project}: {title}'
def project_of(pane):
    """The project of the piece that a session is at. The list can be of an older ph work, which had no at, by and branch: the floor writes it anew only once it runs."""
    try: rows = json.loads((DIR / '.work').read_text())
    except (OSError, ValueError): return ''
    return next((w['project'] for w in rows if w['session'] == pane and w.get('at')), '')
def kept_here(all, at=None, to=None):
    """The IDs of the cards that git keeps on this machine. A page of the Floor may go further than they do, but not where git keeps the whole
    folder here. Where git gives no answer it is all of them. TO is the folder that something of them is written into, if it is another one."""
    all, at = list(all), pathlib.Path(at or DIR).resolve()
    try: r = subprocess.run(['git', '-C', str(at), 'check-ignore', '--no-index', '-z', '--stdin'], input='\0'.join([str(at), *([str(pathlib.Path(to).resolve())] if to else []), *(f"{e['id']}{x}" for e in all for x in ('.json', '.md'))]), capture_output=True, text=True, timeout=20, env={**os.environ, 'LC_ALL': 'C'})
    except (OSError, subprocess.TimeoutExpired): return {e['id'] for e in all}
    if r.returncode not in (0, 1): return set() if 'not a git repository' in r.stderr else {e['id'] for e in all}
    gone = r.stdout.split('\0'); return (set() if not to or str(pathlib.Path(to).resolve()) in gone else {e['id'] for e in all}) if str(at) in gone else {p.rsplit('.', 1)[0] for p in gone if p}
def its_cards(w, all):
    """The cards of a piece, the older first: their IDs, their titles, and what became of each. They are those that name it, and those that its page names. They are
    looked up each time, and the piece keeps nothing of them. What is picked and not sent is no answer."""
    for e in sorted((e for e in all if w['id'] in str(e.get('work') or '').split() or e.get('short') and e['short'] in (w.get('cards') or '').split()), key=lambda e: e.get('asked') or 0):
        try:
            a = answer_of(e['id']); said = [x for x in [a['yes'], *(a.get('each') or [])] if x and x.get('is') and x.get('sent')]; many = [f"{n}: {x['is'] if x in said else 'open'}" for n, x in enumerate(a.get('each') or [], 1)]
            says = 'Your ' + ('answers ' + ', '.join(many) if len({x['is'] for x in said}) > 1 or len(said) < len(many) else said[0]['is'] + (f' to all {len(many)}' if len(many) > 1 else '')) if said else {'open': 'Waits for you', 'done': 'Done'}.get(e.get('state'), 'In progress')
            if at := max((x.get('sent') or 0 for x in said), default=0): says += time.strftime(', %Y-%m-%d %H:%M', time.gmtime(at))
        except (OSError, ValueError, TypeError, KeyError, AttributeError): says = 'Your answer cannot be read'
        yield e.get('short'), e['title'], says
@functools.cache   # each piece looks itself up here: without it each page was read once for each piece
def works():
    """The accepted work as ph work has it (the floor writes it down), each piece as a page to read and comment on. It stands on a screen of its own."""
    try: rows = json.loads((DIR / '.work').read_text())
    except (OSError, ValueError): return []
    out, there, cards = [], pages(DIR.parent / 'work'), all_of_them(); here = kept_here(c for c in [*cards] if c.get('work') or any(w.get('cards') for w in rows)) if cards else set(); cards = [{**c, 'title': 'It stays on this Mac.'} if c['id'] in here else c for c in cards]
    for n, w in enumerate(rows):
        if w['is'] == 'dropped' or w['is'] == 'done' and (w.get('place') or w['ended'][:10] != time.strftime('%Y-%m-%d', time.gmtime())): continue
        if not (p := there.get(w['id'])): continue
        w.setdefault('says', w['is'])   # the list can be of an older ph work, which had no words for it
        _, _, rest = words_of(p).partition('\n\n')
        facts = [('Your words', f"\"{w['yes']}\", {w['yes at']}, {w['source']}" if w['yes'] else ''), ('It ends when', w['ends']), ('Now', w['says']), ('Step', w['step'] + (f", {w['checked']} checked" if w['checked'] else '')), ('Its branch', w.get('branch')), ('Its page', f"[{w['page']}]({w['page']})" if w['page'].startswith(('/', 'http')) else w['page']), ('With', w['session']), ('Work', f"{w['took']} min, and {w['rest']} min of rest" if w['started'] and not w['imported'] else ''), ('After', w['after']), ('Found in', w['found in']), ('Proof', w['proof'] + (f", seen by {w['seen by']}" if w['proof'] else '')), ('Why it took so long, or so short', w['why'])]
        id = f"work-{w['id']}"; put(DIR / '.tasks' / f'{id}.md', f"# {w['title']}\n\n`{w['id']}` \u00b7 {w['project']}\n\n" + '\n'.join(f'- **{k}:** {v}' for k, v in facts if v) + '\n\n' + (f'## Its cards\n\n{has}\n\n' if (has := '\n'.join(f'- `{c}` {t} **{says}**' for c, t, says in its_cards(w, cards))) else '') + re.sub(r'## (?:Pieces, each with its check|Reports)\n\s*(?=##|\Z)', '', rest))
        out.append({'id': id, 'short': w['id'], 'project': w['project'], 'title': w['title'] if w.get('place') else named(w['project'], w['title']), 'asked': n, 'holds': False, 'state': 'work', 'work': w, 'parts': [{'name': 'The piece', 'file': f'.tasks/{id}.md'}], 'yes': ''})
    return out
PICTURES = ('.png', '.jpg', '.jpeg', '.gif', '.webp', '.heic')   # as in src/entry.rs, beside()
def words_of(p):
    """A page as it is. One that nobody can read is empty, and holds up no other card."""
    try: return text_of(p, 'backslashreplace')
    except OSError: return ''
def asked_of(id, e=None):
    """What a yes to this card is a yes to, with all that it sets in motion. If it is another one when the yes is sent, the yes does not count: the floor looks at
    their key (changed in src/board.rs). The time, the score and the place are not in it, and of the pages behind the card only their names: a session may still write on them."""
    if not file(id).exists(): return None   # the Phactory Work asks nothing
    e = e or json.loads(file(id).read_text()); words = [words_of(DIR / x) for x in (f'{id}.md', f'{id}.summary.md', *[p['file'] for p in e.get('parts', [])[:1]])]   # the first page is what is new, on a card that comes back
    return [e['title'], e.get('yes'), e.get('no'), e.get('asks'), *[e.get(k) for k in ('go', 'enter', 'enter_no', 'ways', 'gives', 'ends', 'guess', 'work', 'step', 'project', 'parts', 'kind')], *words]
def sign_of(of): return hashlib.sha256(json.dumps(of).encode()).hexdigest()[:16] if of else ''
def asked_as(id, e=None): return sign_of(asked_of(id, e))
def when(t): at = time.localtime(t); return time.strftime('%H:%M' if at[:3] == time.localtime()[:3] else '%-d %b %H:%M', at)   # as clock() in src/board.rs
def older(a, now):
    """That a yes or a no was to another text than the card has NOW (asked_as), or nothing. An answer from before they had a version (as) says nothing of it."""
    x = next((x for x in [a.get('yes'), *(a.get('each') or [])] if x and x.get('sent') and x.get('as', now) != now), None)
    return f"Your {'no' if x.get('is') == 'no' else 'yes'} of {when(x['sent'])} was to an older text of this card" if x else ''
def waits(es):
    """The sessions that stand still until the host user comes, from what ph says (the floor writes it down). None of one that goes on or is closed, no page that is open for reading, and none twice:
    what a session needs stands on its card if it has one. A menu in its tab is another thing, unless the card is about just that, and is one entry with what is asked beside it."""
    try: rows = json.loads((DIR / '.waiting').read_text())
    except (OSError, ValueError): return []
    holds, own = {e.get('pane') for e in es if e['holds']}, {e.get('pane') for e in es}; got = {}
    for w in sorted(rows, key=lambda w: w['n']):
        p, asks = w['pane'], w['kind'] in ('phantom', 'needs')
        if not p or w['kind'] == 'page' or w['state'] in ('working', 'gone') or p in holds or p in own and asks: continue
        if w['group'] == 'holds': got.setdefault(p, {})['words' if asks else 'menu'] = w
        elif w['kind'] == 'permission' and w['state'] == 'blocked': got.setdefault(p, {})['still'] = w   # ph names a session once, so with words its menu is only here
    out = []; key = lambda *k: hashlib.sha256(json.dumps(k).encode()).hexdigest()[:16]; said = lambda w: ' '.join(w['message'].split()) or 'It waits for you'
    for p, g in got.items():
        words = g.get('words'); menu = g.get('menu') or words and g.get('still'); w = words or menu
        if not w: continue
        who = w.get('session') or p
        out.append({'id': f'wait-{p}', 'project': w['who'], 'title': named(project_of(p), said(w) if len(said(w)) <= 180 else said(w)[:177] + '...'), 'asked': w['waiting_since'], 'holds': bool(menu), 'state': 'open', 'kind': 'waits', 'go': p, 'parts': [], 'yes': '', **{k: w.get(k, '') for k in ('about', 'message', 'does', 'does_no')},
                    'by': words['kind'] if words else '', 'menu_since': menu['waiting_since'] if menu else 0,
                    # The words of a menu are always the same, so it is known by when it came.
                    'keys': ([key(who, 'menu', menu['waiting_since'])] if menu else []) + ([key(who, words['message'])] if words else []),
                    'early': ([key(p, 'menu', menu['waiting_since'])] if menu else []) + ([key(p, words['message'])] if words else []),
                    # A menu takes a key and no words.
                    **({} if menu else {'enter': 'yes', 'enter_no': 'no'}), 'answer': {'comments': [], 'whole': [], 'yes': None}})
    return out
def unsent(id):
    """An answer that ph did not take yet, or a comment that was not sent, stays until the host user sends it or takes it back."""
    e = load(id); a = e['answer']; return 'unread' in e or any(c and not c.get('sent') for c in [a.get('yes'), *(a.get('each') or []), *a['comments'], *a['whole']])
def wrote(id):
    """Words on a card that are not sent. One that is ended stays in the list with them: only the host user sends them or takes them away."""
    e = load(id); a = e['answer']; return 'unread' in e or any(not c.get('sent') for c in a['comments'] + a['whole'])
def settled(e): return {**e, 'state': 'open', 'holds': False, 'over': True} if e['state'] == 'done' else e
def go_on(es):
    """A card that is answered in a session is over when its session waits no more, by what the floor wrote down after the card came."""
    f = DIR / '.waiting'
    try: still = {w['pane'] for w in json.loads(f.read_text()) if w['state'] != 'gone'}
    except (OSError, ValueError): return es
    over = [e for e in es if e.get('go') and not e.get('stays') and e['state'] != 'done' and e['go'] not in still and time.time() - e['asked'] > 15 and not unsent(e['id'])]
    for e in over: end(e['id'], 'the session goes on')
    return all_of_them() if over else es
def places():
    """The place of each piece in the one order of all work, or nothing where there is none."""
    f = DIR.parent / 'work/priority.md'; return {i: int(n) for n, i in re.findall(r'^(\d+)\. (\w{3}) ', f.read_text(errors='replace'), re.M)} if f.exists() else {}
def order(rows=None):
    """The one order of all that waits for the host user, an ID in each line of .order: the open cards, and the questions of sessions, which the floor names.
    Whatever has no place yet begins right behind the first five. What waits no more is not in it, so what comes after it has moved up. The floor makes its
    sections out of it (sorted in src/board.rs)."""
    f = DIR / '.order'; cards = {e['id']: e for e in sorted(all_of_them(), key=lambda e: e.get('asked', 0)) if e['state'] == 'open'}
    # The first time, by the places that the cards had, in the order in which they stood on the screen.
    had = f.read_text(errors='replace').split() if f.exists() else sorted((i for i in cards if cards[i].get('top')), key=lambda i: (0 if cards[i]['top'] <= TOP else 1 if cards[i]['holds'] else 2, cards[i]['top']))
    here = [i for i in had if i in cards or f'{i}.json' in BAD or (not (DIR / f'{i}.json').exists() if rows is None else i in rows)]
    here[TOP:TOP] = [i for i in [*cards, *(rows or [])] if i not in here]
    # The cards stand among themselves as their pieces do. What holds up a session, and what names no piece, keeps the place that it has.
    if at := places():
        place = {i: min(at[w] for w in str(cards[i].get('work')).split() if w in at) for i in here if i in cards and not cards[i].get('holds') and {*str(cards[i].get('work') or '').split()} & {*at}}
        slots = [n for n, i in enumerate(here) if i in place]; [here.__setitem__(n, i) for n, i in zip(slots, sorted((here[n] for n in slots), key=place.get))]
    put(f, ''.join(i + '\n' for i in here)); return here
def listed(rows=None):
    """ROWS are the questions of sessions that the floor has in its list. One that it has from ph itself is a list in JSON: its ID, its panes and its questions."""
    asks = [json.loads(r) for r in rows or [] if r[:1] == '[']; sure = rows is not None; rows = [r if r[:1] != '[' else json.loads(r)[0] for r in rows] if sure else None
    here = order(rows); es = sorted((settled(e) for e in go_on(all_of_them()) if e['state'] != 'done' or wrote(e['id'])), key=lambda e: (e['state'] != 'open', here.index(e['id']) if e['id'] in here else 0, e.get('asked', 0)))
    # Made of the very card that is shown, and not of its file once more.
    return [{'asked_as': sign_of(of), 'asked_of': of, 'older': older(one['answer'], sign_of(of)), **one} for e in es for of, one in [(asked_of(e['id'], e), shown(e))]] + signed(waits([e for e in es if not e.get('over')]), asks, sure) + [shown(f) for f in works()]

def stands_still(pane):
    """Whether a session waits, by what ph says and not by what anybody thinks."""
    try: panes = json.loads(subprocess.run([os.environ.get('PH_BIN', 'ph'), 'ls', '--json'], capture_output=True, text=True, timeout=20).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired): refuse('ph does not answer, so nobody can say whether that session stands still. Leave --holds out')
    p = next((p for p in panes if p.get('pane') == pane), None)
    if not p: refuse(f'there is no session {pane}')
    if p.get('state') == 'blocked' or p.get('needs'): return True
    # It goes on with something else meanwhile, and ph has it as holding up work.
    try: return any(w.get('pane') == pane and w.get('group') == 'holds' for w in json.loads(subprocess.run([os.environ.get('PH_BIN', 'ph'), 'waiting', '--json'], capture_output=True, text=True, timeout=20).stdout))
    except (OSError, ValueError, AttributeError, subprocess.TimeoutExpired): return False

def is_there(pane):
    try: return any(p.get('pane') == pane for p in json.loads(subprocess.run([os.environ.get('PH_BIN', 'ph'), 'ls', '--json'], capture_output=True, text=True, timeout=20).stdout))
    except (OSError, ValueError, AttributeError, subprocess.TimeoutExpired): return False

def add(v, given=''):
    p = argparse.ArgumentParser(prog='board add'); p.add_argument('id'); p.add_argument('--title', required=True); p.add_argument('--project', required=True); p.add_argument('--summary', default=''); p.add_argument('--kind', default=''); p.add_argument('--step', default='')
    p.add_argument('--yes', default=''); p.add_argument('--ways', default=''); p.add_argument('--no', default=''); p.add_argument('--ask', action='append', default=[]); p.add_argument('--holds', metavar='PANE'); p.add_argument('--blocks', action='store_true'); p.add_argument('--checked', default=''); p.add_argument('--work', default=''); p.add_argument('--from', metavar='PANE', dest='of', default=''); p.add_argument('--gives', metavar='PANE', default=''); p.add_argument('--ends', default=''); p.add_argument('--guess', type=int); p.add_argument('--later', type=int); p.add_argument('--enter', nargs=3, metavar=('PANE', 'YES', 'NO'), default=('', '', '')); p.add_argument('--before', default=''); p.add_argument('--after', default=''); p.add_argument('--place', type=int, default=0); p.add_argument('--new', metavar='PATH', default=''); p.add_argument('--file', action='append', default=[], metavar='NAME=PATH')
    a = p.parse_args(v); f = file(a.id); text = given.strip()
    if not f.exists() and re.fullmatch(rf'[{SIGNS}]{{3}}', a.id) and re.search(r'\d', a.id): refuse(f'there is no entry {a.id}. A new one gets its three signs by itself')
    if a.id.startswith('tasks-'): refuse('IDs that begin with tasks- are for the list of tasks')
    if a.new and (not f.exists() or a.file or a.summary or text): refuse('--new is for a card that comes back, and its page is all there is: no --summary, no --file and no text')
    if a.new and not (os.path.isabs(a.new) and os.path.isfile(a.new)): refuse(f'--new takes the whole path of a page that is there, and not {a.new}')
    if text and len(text) < 20: refuse('the text is what the title leaves out. Say it in a sentence, or leave it out: the title is the question')
    if any(one(x) != x for x in (a.project, a.yes, a.no, *a.ask)): refuse('--project, --yes, --no and each --ask are 1 line')
    if not 8 <= len(a.title) <= 90 or '\n' in a.title: refuse('a title is one line of 8 to 90 letters, and says what is asked')
    if a.kind not in KINDS: refuse(f'--kind is one of {", ".join(KINDS)}')
    go, enter, enter_no = (x.strip() for x in a.enter)
    if go and (a.yes or a.no or a.ask): refuse('what a yes and a no enter is what they do: leave --yes, --no and --ask out')
    if go and not (0 < len(enter) <= 300 and 0 < len(enter_no) <= 300 and (enter + enter_no).isprintable() and not any(x[0] in '/!#&' for x in (enter, enter_no))): refuse('--enter takes the pane and two texts of one line, up to 300 letters and without / ! # or & at the start: what a yes enters there, and what a no does')
    if (a.holds or a.blocks) and a.kind != 'permission': refuse('only a permission that approved work needs is Blocking. A review or a proposal is Open: leave --holds and --blocks out, and name the session with --from')
    if a.kind == 'permission' and not a.blocks: a.holds = a.holds or go
    if not go and not (a.yes.strip() and a.no.strip()): refuse('--yes and --no are missing: each card is a question, and both say in one line what happens then')
    if a.ways and (go or a.ask or not a.ways.strip() or len(a.ways) > 20 or not a.ways.isprintable()): refuse('--ways is what y takes, as "2", in up to 20 letters, on a card without --ask and --enter')
    if a.kind == 'decision' and not (a.ways or a.ask or a.new) and all(re.search(rf'^\s*{n}\. ', a.summary, re.M) for n in (1, 2)): refuse('its overview has a numbered list. If they choose one, say with --ways "N" which one a yes takes. If they approve several, each is an --ask')
    if len(a.ask) == 1 or len(a.ask) > 6: refuse('--ask is for 2 to 6 things that one card asks for')
    if a.step not in (*STEPS, '') or a.kind == 'review' and not a.step: refuse('--step is Research, ADRs or Verification, and a review needs one')
    had = str(json.loads(f.read_text()).get('work') or '').split() if f.exists() and not (a.work or a.gives) else []   # one that comes up again is about the same
    its, there = a.work.split() or (had if len(had) in (1, len(a.ask)) else []), pages(DIR.parent / 'work'); a.work = ' '.join(its)
    if none := [i for i in its if i not in there]: refuse(f'there is no work {none[0]}. ph work lists it')
    if over := [i for i in its if re.search(r'^ended: \S', there[i].read_text(errors='replace').split('\n\n')[0], re.M)]: refuse(f'{over[0]} has ended, so an answer would change nothing there. ph work add makes a new piece')
    if len(its) > 1 and len(its) != len(a.ask): refuse(f'--work names 1 piece, or 1 for each --ask in their order. There are {len(its)} for {len(a.ask)} --ask')
    if not (its or a.gives or a.holds or a.blocks or go) and places(): refuse('--work ID is missing: which piece of work it is about, or 1 for each --ask. A new thought gets its piece first: ph work add "TITLE" TAG')
    if a.gives and (go or a.work): refuse('--gives makes a new piece of work out of the yes: a card that enters its answer in a session, or that has its --work, needs none')
    was = json.loads(f.read_text()) if f.exists() else {}
    mine = was if was.get('state') != 'done' else {}   # one that is settled comes up as another question, with its own minutes
    if not mine and a.guess is None: refuse('--guess MINUTES is missing: how long agents work after a yes, or 0 if it starts no work')
    guess = mine.get('guess', 0) if a.guess is None else a.guess; score = mine.get('score')
    if a.later is not None and a.later < 60 and a.later != 0: refuse('--later shows from 60 minutes up: give 60 or more, or 0 for none')
    if (a.guess, a.later) != (None, None): now, later = score or (guess / 60, 0); score = scored([now if a.guess is None else guess / 60, later if a.later is None else a.later / 60])
    if bool(a.gives) != bool(a.ends.strip()) or a.gives and not guess: refuse('--gives PANE and --ends "WHERE IT ENDS" go together, with a --guess above 0')
    if a.gives and not is_there(a.gives): refuse(f'there is no session {a.gives} to give it to')
    if a.checked and not (a.step == STEPS[2] and re.fullmatch(r'\d+ of \d+', a.checked)): refuse('--checked is as "2 of 4", and only for a Verification')
    brief = a.summary.strip(); lines = [l for l in brief.splitlines() if l.strip()]; seen = re.sub(r'\]\([^)]*\)', ']', brief)
    if not a.new and (0 < len(brief) < 40 or not (brief or text)): refuse('--summary is missing or too short: whoever reads only that can answer. A short card may have a text in its place')
    if len(lines) > 20 or len(seen) > 1900: refuse(f'the summary has {len(lines)} lines and {len(seen)} letters. It has at most 20 and 1,900, so that whoever reads only that can answer')
    if a.holds and not stands_still(a.holds): refuse(f'{a.holds} does not wait: by ph it works or is done. Leave --holds out')
    parts = ([{'name': 'Summary', 'file': f'{a.id}.summary.md'}] if brief else []) + ([{'name': 'The question' if brief else 'Summary', 'file': f'{a.id}.md'}] if text else [])
    for named_file in a.file:
        name, _, path = named_file.partition('=')
        if not name or not os.path.isabs(path) or not os.path.isfile(path): refuse(f'--file takes NAME=/WHOLE/PATH of a file that is there, and not {named_file}')
        if not path.lower().endswith(PICTURES):
            try: open(path, encoding='utf-8').read()
            except (OSError, ValueError): refuse(f'--file {path} is no text and no picture that the floor shows ({", ".join(p[1:] for p in PICTURES)}). Give a page of Markdown with a link to it')
        parts.append({'name': name, 'file': path})
    if a.new: parts = [{'name': 'What is new', 'file': a.new}]
    w = file(a.id, '.answer')
    if was and w.exists():
        # It is asked anew, so it wants its own yes. The comments that were sent stay, but not under a page that says only what is new.
        old = load(a.id)['answer']
        if old['yes'] and old['yes'].get('sent'): old['past'] = old.get('past', []) + [old['yes']]; old['yes'] = None
        old['past'] = old.get('past', []) + [x for x in old.get('each', []) if x and x.get('sent')]; old['each'] = []
        if a.new:
            for k in ('comments', 'whole'): old['before'] = old.get('before', []) + [c for c in old[k] if c.get('sent')]; old[k] = [c for c in old[k] if not c.get('sent')]
        dump(w, old)
    at = where(a, was)
    if not a.new: brief and put(DIR / f'{a.id}.summary.md', brief + '\n'); text and put(DIR / f'{a.id}.md', text + '\n')
    dump(f, {'id': a.id, 'short': was.get('short', ''), 'project': a.project, 'title': a.title, 'asked': time.time(), 'holds': bool(a.holds or a.blocks), 'go': go, 'stays': bool(go and not a.holds), 'enter': enter, 'enter_no': enter_no, 'pane': a.holds or go or a.of or was.get('pane', ''), 'state': 'open', 'kind': a.kind, 'step': a.step, 'checked': a.checked, 'score': score, 'work': a.work, 'gives': a.gives, 'ways': a.ways.strip(), 'ends': a.ends.strip(), 'guess': guess, 'parts': parts, 'yes': a.yes, 'no': a.no, 'asks': a.ask})
    shorts(); n = stand(a.id, at) if at else order().index(a.id) + 1; print(f'{json.loads(f.read_text())["short"]} {a.id} is on the Phactory Floor, at place {n}' + (', opened again' if was else ''))
def scored(two):
    if not all(0 <= n < 1000 for n in two): refuse('a guess and a score are from 0 up, and below 1,000 hours')
    return list(two)
def where(a, was):
    """The place that a card is to have, or none if it keeps its own. A new one has to say it: nothing stands somewhere by its age."""
    here = [i for i in order() if i != a.id]; given = [x for x in (a.before, a.after, a.place) if x]
    if not given and was.get('state') == 'open': return
    if not given and not here: return 1
    if len(given) != 1: refuse('one of the arguments --before --after --place is required')
    if a.place: return a.place if a.place > 0 else refuse('a place is 1 or more')
    by = whole(a.before or a.after); by in here or refuse(f'{by} is not open')
    return here.index(by) + (1 if a.before else 2)
def stand(id, n):
    """At this place in the one order, and the others close up. Behind the last one if there are not so many."""
    here = [i for i in order() if i != id]; here.insert(n - 1, id); put(DIR / '.order', ''.join(i + '\n' for i in here)); return order().index(id) + 1   # a card with a piece goes to the place of that
def number(n): return int(n) if re.fullmatch(r'[1-9]\d*', n) else refuse('a place is a number, 1 or more')
def top(id, n):
    if id not in order(): refuse(f'{id} is not open')
    e = json.loads(file(id).read_text()) if file(id).exists() else {}
    if its := [i for i in str(e.get('work') or '').split() if i in places() and not e.get('holds')]: refuse(f'it stands where its piece does. ph work move {its[0]} PLACE moves both')
    stand(id, number(n)); show(open_only=True)
def aside(id):
    """What was answered before is kept in the file, and the card takes a new answer."""
    a = answer_of(id); old = [x for x in [a['yes'], *(a.get('each') or [])] if x and x.get('sent')]
    if old: dump(file(id, '.answer'), {**a, 'yes': None if (a['yes'] or {}).get('sent') else a['yes'], 'each': [None if x and x.get('sent') else x for x in a.get('each') or []], 'past': a.get('past', []) + old})
def back(id, n=''):
    """What has their answer waits for them again: a card, or the question of a session by its three signs or its pane."""
    its = named_by(id); id = whole(id)
    if file(id).exists(): n = n and number(n); aside(id); dump(file(id), {**json.loads(file(id).read_text()), 'state': 'open', 'asked': time.time()}); n and stand(id, n); return
    f = DIR / '.wrote'; all = f.read_text(errors='replace').splitlines() if f.exists() else []; left = [l for l in all if l.split(' ')[0] not in (f'wait-{id}', id, *its) and not l.startswith(f'ask-{id}-')]
    rows = {l.split(' ')[0] for l in all if l not in left and ' back ' not in l}
    if not rows: refuse(f'nothing of {id} has an answer here')
    put(f, ''.join(l + '\n' for l in left + [f'{r} back {time.time()} -' for r in sorted(rows)]))   # with that time the next answer has another ID: ph takes each only once
def end(id, why=''):
    e = json.loads(file(id).read_text()) if file(id).exists() else refuse(f'there is no {id}')
    dump(file(id), {**e, 'state': 'done', 'why': why, 'ended': time.time()})

def save(id, new):
    """What was sent stays as it was sent; only what is still a draft is replaced. Gives when it was written, by which a floor knows its own drafts."""
    old = load(id)['answer']; now = time.time()
    keep = lambda k: [c for c in old[k] if c.get('sent')]
    gone = {(c.get('at'), c['text']) for k in ('comments', 'whole') for c in keep(k)}   # a floor that ended while an answer was on its way does not know that it arrived
    fresh = lambda k: [{**c, 'at': c.get('at') or now, 'sent': None} for c in new.get(k, []) if not c.get('sent') and c['text'].strip() and (c.get('at'), c['text']) not in gone]
    yes = old['yes'] if old['yes'] and old['yes'].get('sent') else ({'at': now, 'sent': None, 'is': 'no' if new['yes'] == 'no' else 'yes'} if new.get('yes') else None)
    was = old.get('each') or []; each = [w if w and w.get('sent') else {'at': now, 'sent': None, 'is': 'no' if n == 'no' else 'yes'} if n else None for n, w in zip(new.get('each', []), was + [None] * 6)]
    if (mark := DIR / '.unread' / id).exists():
        # The floor had this card without what stands in the file. What it does not hand over it may not know, so the file is set aside whole before it is written.
        has = [(c.get('at'), c['text']) for k in ('comments', 'whole') for c in new.get(k, [])]
        if any(c and not c.get('sent') for c in [old['yes'], *was]) or any(not c.get('sent') and (c.get('at'), c['text']) not in has for c in old['comments'] + old['whole']):
            n = 1
            while (aside := DIR / f'{id}.answer.before-{n}').exists(): n += 1
            aside.write_bytes(file(id, '.answer').read_bytes())
        mark.unlink()
    dump(file(id, '.answer'), {**old, 'each': each, 'comments': keep('comments') + fresh('comments'), 'whole': keep('whole') + fresh('whole'), 'yes': yes})
    return file(id, '.answer').stat().st_mtime_ns
def one(s): return re.sub('[\n\r\x0b\x0c\x1c-\x1e\x85\u2028\u2029]', ' ', s)   # as ENDS in src/board.rs
def hand_over(text):
    """To a ph that knows no IDs. If it cannot take it, it goes into the file. One that knows them gets it from the floor itself."""
    notes = os.environ.get('PH_NOTES')
    if notes:
        try: r = subprocess.run([os.environ.get('PH_BIN', 'ph'), 'floor'], input=text, capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired): r = None
        if r and r.returncode == 0 and r.stdout.strip() in ('typed', 'not typed'): return
    with open(notes or DIR / 'sent-to-the-phantom.txt', 'a') as f: f.write(text)
def ask_ph(tries=2, **ask):
    """The text that ph answers over its socket, which starts no program. Nothing if it does not answer."""
    all = json.dumps({'v': 5, **ask}).encode()
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(5); s.connect(os.environ.get('PH_SOCK') or str(pathlib.Path(os.environ.get('PH_DIR') or pathlib.Path.home() / '.ph') / 'ph.sock')); s.sendall(b'J' + struct.pack('>I', len(all)) + all)
            with s.makefile('rb') as f: r = json.loads(f.read(struct.unpack('>I', f.read(5)[1:])[0]))
    except socket.timeout: return ask_ph(tries - 1, **ask) if tries else ''   # ph is slow for a moment
    except (OSError, ValueError, struct.error): return ''
    return str(r.get('text') or '') if isinstance(r, dict) and r.get('ok') is True else ''
def whose(id, text):
    """Whether the host user typed this answer, by ph's memory and by no file: typed, not typed or not known. Nothing if ph does not answer that."""
    said = ask_ph(op='whose', id=id, text=text); return said if said in ('typed', 'not typed', 'not known') else ''
def answer_of(id): f = file(id, '.answer'); return {'comments': [], 'whole': [], 'yes': None, **(json.loads(f.read_text()) if f.exists() else {})}
def is_booked(a, keys): return any(c and c.get('sent') == keys['sent'] for c in [a['yes'], *(a.get('each') or []), *a['comments'], *a['whole'], *a.get('past', [])])
def book(id, keys):
    """ph has it: what was in the message is written down as sent, and nothing else is, whatever they wrote and the phantom changed since. KEYS is what the floor wrote down at their key. A second time changes nothing."""
    if any([keys['yes'], *keys['each']]) and whose(keys.get('tell') or '', keys.get('text') or '') in ('not typed', 'not known'): refuse('ph has no proof that it was your key')   # to the letter NO_PROOF in src/board/asks.rs
    a = answer_of(id); now = keys['sent']; f = file(id); e = json.loads(f.read_text()) if f.exists() else {}; booked = is_booked(a, keys)
    asked = e.get('asked', 0) <= now; same = asked and keys['asked_as'] == asked_as(id); had = a.get('each') or []; past = a.get('past', [])
    if not booked:
        for k in ('comments', 'whole'):
            new = [{**c, 'sent': now} for c in keys[k]]; left = [c for c in a[k] if not c.get('sent')]; is_ = lambda c: [c.get(w) for w in ('part', 'quote', 'text')]   # its line can be another one since
            for c in new:
                fits = [n for n, d in enumerate(left) if is_(d) == is_(c)]   # of 2 that say the same on the same words, the one on this line or the nearest
                if fits: left.pop(min(fits, key=lambda n: abs(left[n].get('line', 0) - c.get('line', 0))))
            a[k] = [c for c in a[k] if c.get('sent')] + new + left
        picked = lambda k: {'at': now, 'sent': now, 'is': k, 'as': keys['asked_as'], 'asked': keys.get('asked', e.get('asked'))}   # which text of the card it was to, and since when that was asked
        if same:
            if keys['yes'] and not (a['yes'] or {}).get('sent'): a['yes'] = picked(keys['yes'])
            if keys['each']: a['each'] = [picked(k) if k and not (x or {}).get('sent') else x for x, k in zip(had + [None] * 6, keys['each'])]
        # It was the answer to another question, so it is kept and answers nothing.
        else: past = past + [picked(k) for k in [keys['yes'], *keys['each']] if k]
    got = [bool(x and x.get('sent')) for x in a.get('each') or []]   # what asks for several things stays until each has its answer
    if asked and e.get('state', 'done') != 'done' and (same or not any([keys['yes'], *keys['each']])) and not (any(got) and not all(got)): dump(f, {**e, 'state': 'progress', 'holds': False})
    # By what ph can be asked for it before any work begins. It proves nothing by itself.
    told = [*a.get('told', []), {'sent': now, 'id': keys.get('tell') or '', 'text': keys.get('text') or ''}]
    if not booked: dump(file(id, '.answer'), {**a, 'told': told, **({'past': past} if past else {})})
def unbook(id, keys):
    """ph does not have it, or nobody knows: its comments are drafts again, and its yes or no is only in the file. What was written since is one already."""
    a = answer_of(id)
    if is_booked(a, keys): return print('written down')
    if keys.get('asked_as') == asked_as(id) and load(id).get('asked', 0) <= keys['sent']:
        pale = lambda x, k: x or (k and {'at': keys['sent'], 'sent': None, 'is': k})
        a['yes'] = pale(a['yes'], keys['yes'])
        if keys['each']: a['each'] = [pale(x, k) for x, k in zip((a.get('each') or []) + [None] * 6, keys['each'])]
    for k in ('comments', 'whole'): a[k] = [c for c in a[k] if c.get('sent')] + [{**c, 'sent': None} for c in keys[k] if not any(not d.get('sent') and d['text'] == c['text'] and d.get('at') == c['at'] for d in a[k])] + [c for c in a[k] if not c.get('sent')]
    dump(file(id, '.answer'), a)
def send(id, keys):
    """What is new becomes one message. Its first line is not set in and the others are: so ph tells one from the next.
    KEYS is what was pressed in the floor for this card, and only such a yes or no goes out: one that is just in the file, anybody can have written.
    For a ph that knows IDs the floor makes the same message (message in src/board.rs)."""
    if os.environ.get('PH_ANSWERS') or keys.get('id'): refuse('the floor hands that over itself, at a key')
    if aside := next(iter(sorted(DIR.glob(f'{id}.answer.before-*'))), None): refuse(f'older words on this card were not sent, and are in {aside}: look there, and move it away')
    if (DIR / '.unread' / id).exists() and keys.get('asked_as') != asked_as(id): refuse('what was written here before can be read again: look at it, and send it once more')
    e = load(id); a = e['answer']; now = time.time(); names = {p['file']: p['name'] for p in e['parts']}; out = []
    left, found = False, a
    same = keys.get('asked_as') == asked_as(id)
    pressed = lambda k: {'at': now, 'sent': None, 'is': k, 'as': keys['asked_as'], 'asked': e.get('asked')} if same and k in ('yes', 'no') else None
    a = {**a, 'yes': a['yes'] if a['yes'] and a['yes']['sent'] else pressed(keys.get('yes')), 'each': [x if x and x['sent'] else pressed(k) for x, k in zip((a.get('each') or []) + [None] * 6, keys.get('each', []))]}
    left = not same and any(k in ('yes', 'no') for k in [keys.get('yes'), *keys.get('each', [])])
    if a['yes'] and not a['yes']['sent']: out.append(f'No: {e.get("no") or e.get("enter_no") or "not this, " + e["yes"]}' if a['yes'].get('is') == 'no' else f'Yes{", " + e["ways"] if e.get("ways") else ""}: {e["yes"] or e.get("enter")}' + (' (the comment beside it counts where it says something else)' if e.get('ways') and any(not c['sent'] for c in a['comments'] + a['whole']) else '')); a['yes']['sent'] = now
    each = a.get('each') or []; new = [x for x in each if x and not x['sent']]
    if all_one := new and len(new) == len(each) and len({x['is'] for x in new}) == 1: out.append(f'No to all: {e["no"]}' if new[0]['is'] == 'no' else f'Yes to all: {e["yes"]}')
    for name, x in zip(e.get('asks', []), each):
        if x and not x['sent']: all_one and e['no' if x['is'] == 'no' else 'yes'] or out.append(f'{"No" if x["is"] == "no" else "Yes"}, {name}'); x['sent'] = now
    out = [one(o) for o in out]; version = [f"To version {keys['asked_as'][:4]} of the card, asked {time.strftime('%Y-%m-%d %H:%M', time.gmtime(e.get('asked', 0)))} UTC"] if out else []   # only their own words have lines of their own
    for c in a['comments']:
        if not c['sent']: out.append(f'{one(names.get(c["part"], c["part"]))}, line {c["line"]}, on "{one(c["quote"])}": {c["text"]}'); c['sent'] = now
    for c in a['whole']:
        if not c['sent']: out.append(f'On the whole: {c["text"]}'); c['sent'] = now
    out += version
    if not out: refuse('the card has changed since: press y or n once more' if left else 'nothing new to send')
    # If this cannot be written down as sent, it is not sent: else it would go out twice.
    probe = DIR / '.can-write'; probe.write_text(''); probe.unlink()
    lines = [f'On the Phactory Floor, {one(e["short"]) + " " if e.get("short") else ""}"{one(e["title"])}" ({one(e["project"])}, entry {id}), the owner says:'] + [l for o in out for l in o.splitlines()]
    hand_over('\n    '.join(lines) + '\n')
    # What was not pressed stays as it was found: the floor shows it, and wants the key.
    dump(file(id, '.answer'), {**a, 'yes': a['yes'] or found['yes'], 'each': [x or y for x, y in zip(each, (found.get('each') or []) + [None] * 6)]})
    got = [bool(x) for x in each]   # what asks for several things stays until each has its answer
    if file(id).exists() and not left and not (any(got) and not all(got)): d = json.loads(file(id).read_text()); d['state'] == 'done' or dump(file(id), {**d, 'state': 'progress', 'holds': False})   # one that the phantom has ended stays ended

def again(id):
    """What was sent last on a card did not arrive as theirs: it is a draft again, and the card waits. What they picked wants its key."""
    e = load(id); a = e['answer']; all = [a.get('yes'), *(a.get('each') or []), *a['comments'], *a['whole']]; last = max((c['sent'] for c in all if c and c.get('sent')), default=None)
    for c in all:
        if c and c.get('sent') and c['sent'] == last: c['sent'] = None
    dump(file(id, '.answer'), a); d = json.loads(file(id).read_text()); d['state'] == 'done' or dump(file(id), {**d, 'state': 'open'})

def goes_on(id, at=''):
    """A yes that was just sent goes into the accepted work by itself: a new piece for the session that the card names, or the next step of the one it is about.
    AT is when it was sent: if the card was asked anew meanwhile no work begins by it, and the phantom hears of it."""
    e = load(id); a = e['answer']; said = [x for x in [a['yes'], *(a.get('each') or [])] if x and x.get('sent')]
    if not (e.get('gives') or e.get('work')) or not os.environ.get('PH_NOTES'): return
    if not any(x.get('is') != 'no' for x in said) and not (said and e.get('work')):   # a no is written on the page of its piece
        if any(str(x.get('sent')) == at and x.get('is', 'no') != 'no' for x in a.get('past') or []): subprocess.run([os.environ.get('PH_BIN', 'ph'), 'tell', 'phantom', f'The card {e["short"]} was asked anew before its yes was in the accepted work, so nothing began by that yes. Look whether it still counts'], capture_output=True)
        return
    try: r = subprocess.run([str(pathlib.Path(__file__).with_name('target') / 'release/board'), 'work', 'card', e['short']], capture_output=True, text=True, timeout=60, env={**os.environ, 'WORK_BOARD': str(DIR)}); line = '; '.join((r.stdout if r.returncode == 0 else r.stderr).split('\n')).strip('; ')
    except subprocess.TimeoutExpired: line = 'nothing came back for a minute'
    if line: subprocess.run([os.environ.get('PH_BIN', 'ph'), 'tell', 'phantom', f'ph work, by the {"yes" if any(x.get("is") != "no" for x in said) else "no"} on card {e["short"]}: {line}'], capture_output=True)

def words(score):
    """As the picture of a card says it (src/board/bot.rs)."""
    n = lambda x: f'{x:.0f}' if x >= 9.95 else f'{max(x, .1):.1f}'.removesuffix('.0') if x > 0 else '0'
    return f' (score {n(score[0])}' + (f', later {n(score[1])}' if score[1] >= 1 else '') + ')' if score else ''
def show(open_only=False):
    here = order(); es = {e['id']: e for e in all_of_them()}; signs = {id: s for s, _, id in known()}
    for n, i in enumerate(here, 1):
        e = es.get(i)
        if f'{i}.json' in BAD: print(f'{n}     {i:20} cannot be read, and keeps its place'); continue
        print(f'{n} {e.get("short", "")} {i:20} {"holds up work" if e["holds"] else "open":14} {e.get("project", "")}: {e["title"]}{words(e.get("score"))}' if e else f'{n} {signs.get(i, ""):3} {i:20} a question of a session')
    for e in es.values():
        if not open_only and e['state'] not in ('open', 'done'): print(f'  {e.get("short", "")} {e["id"]:20} {e["state"]:14} {e.get("project", "")}: {e["title"]}{words(e.get("score"))}{(says := older(load(e["id"])["answer"], asked_as(e["id"], e))) and f"  ({says})"}')
    [read(p) for p in DIR.glob('*.answer.json')]
    for n, why in sorted(BAD.items()): print(f'  {n} cannot be read: {why}. Put it right by hand, no command changes it')
    for p in sorted(DIR.glob('*.answer.before-*')): print(f'  {p.name} has older words that were not sent. Nothing of that card goes out until somebody has looked there and moved it away')

def given():
    """What stands on stdin. It is read before the lock is taken: one that never ends, as in a program that runs in the background, would hold up the floor and all others."""
    if sys.stdin is None or sys.stdin.isatty(): return ''
    signal.signal(signal.SIGALRM, lambda *_: refuse('nothing came on stdin for 10 seconds, and it is not closed. Without a text for the page, put < /dev/null behind the command')); signal.alarm(10)
    try: return sys.stdin.read()
    finally: signal.alarm(0)

def moved():
    """The folder gets its new name, whole and at once, and the old name leads to it. No file is opened. Who writes at that moment has the lock, and who waits for it, also a second Floor, goes on in the same folder."""
    old = DIR.with_name('board')
    while old.is_dir() or DIR.is_dir():
        try: lock = open((DIR if DIR.is_dir() else old) / '.lock', 'w')
        except FileNotFoundError: continue   # it was moved in this very moment
        with lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if old.is_dir() and not old.is_symlink():
                if os.path.lexists(DIR): refuse(f'{old} and {DIR} are both there. Nothing was moved: look at what is in them')
                old.rename(DIR)
            # A power cut can come between the two: then the next start does this.
            if DIR.is_dir() and not os.path.lexists(old): old.symlink_to(DIR.name)
        return

def main():
    global SEEN
    cmd, *a = sys.argv[1:] or ['help']
    if cmd == 'moved': return moved()
    # Between the two steps of moved() the old name is not there: a new folder of that name would stand in the way of the link.
    if not DIR.is_dir() and not (DIR.name == 'board' and DIR.with_name('floor').is_dir()): DIR.mkdir(parents=True, exist_ok=True)
    if cmd == 'goes-on' and a: return goes_on(*a[:2])
    text = given() if cmd in ('save', 'tell', 'send', 'unsent', 'add') else ''
    with open(DIR / '.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if cmd == 'cards': SEEN = {}
        shorts()
        if a and cmd in ('save', 'send', 'unsent', 'add', 'end', 'top'): a[0] = whole(a[0])
        if a and cmd in ('save', 'send', 'unsent', 'again', 'add', 'end', 'top', 'back', 'score'): sound(whole(a[0]))
        if cmd == 'cards': print(json.dumps(listed(a[1:] if a[:1] == ['rows'] else None), ensure_ascii=False))
        elif cmd == 'save': print(save(a[0], json.loads(text)))
        elif cmd == 'tell': hand_over(text)
        elif cmd == 'again' and a: again(a[0])
        elif cmd == 'send': before = answer_of(a[0]); keys = json.loads(text.strip() or '{}'); (book if keys.get('id') and os.environ.get('BOARD_KEY') else send)(a[0], keys)
        elif cmd == 'unsent' and a: unbook(a[0], json.loads(text))
        elif cmd == 'add': add(a, text)
        elif cmd == 'end' and a: end(*a[:2]); print(f'{a[0]} is settled')
        elif cmd == 'top' and len(a) > 1: top(*a[:2])
        elif cmd == 'back' and a: back(*a[:2]); print(f'{a[0]} waits for them again')
        elif cmd == 'score' and len(a) == 3:
            try: two = scored([float(x) for x in a[1:]])
            except ValueError: refuse('a score is two numbers from 0 up')
            f = file(whole(a[0])); f.exists() or refuse(f'there is no {a[0]}'); dump(f, {**json.loads(f.read_text()), 'score': two})
        elif cmd == 'ls': show()
        else: sys.exit(__doc__)
    # By itself: it writes to sessions, and that takes as long as they are busy. The next answer must not wait for it, since ph looks for its key.
    if cmd == 'send' and [answer_of(a[0]).get(k) for k in ('yes', 'each')] != [before.get(k) for k in ('yes', 'each')]: subprocess.Popen([sys.executable, os.path.abspath(__file__), 'goes-on', a[0], str(keys.get('sent', ''))], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

if __name__ == '__main__':
    try: main()
    except OSError as e: refuse(f'{e.strerror}: {e.filename}')

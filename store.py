#!/usr/bin/env python3
"""Phactory Floor, for the phantom:

  board add ID --title "QUESTION?" --project NAME --summary "OVERVIEW" --kind KIND [--step STEP] --yes "WHAT THEN HAPPENS" --no "WHAT THEN HAPPENS"
            --place N | --before ID | --after ID [--ask "NAME. DETAILS"]... [--file "NAME=/WHOLE/PATH.md"]... [< TEXT.md]
                 The title is the question, and the card shows it once. TEXT.md is optional: 1 sentence for what the title leaves out, at least 20 letters.
                 The same command with the same ID changes a card and opens it again.
       --summary the overview, in at most 20 lines and 1,900 letters. docs/cards.md has a template for each kind of card.
       --kind    review, decision or permission. A review has a --step: Research, ADRs or Verification, and --checked "2 of 4" says how much of a
                 Verification is proven.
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
       --gives PANE --ends "WHERE IT ENDS" --guess MINUTES: a yes makes the piece of work by itself, with the words and the card as its source, and
                 gives it to that session. You hear it in one line.
       --new /WHOLE/PATH, in place of --summary, --file and a text: a card that comes back after comments. The page says only what is new since they
                 saw it, with one link to all the rest. The comments that were sent are put aside, and none is lost.
  board top ID PLACE      move an open card to this place, 1 or more. The others move down
  board end ID "WHY"      it is settled: it goes from the list, and stands under Done
  board back ID PLACE     they answered with words, and it needs them again, at that place. For the row of a session that waits: board back PANE
  board ls                what is open, in its order. What the host user has written and not sent is not shown

Each entry also has a short ID of three signs, which the host user sees. It never changes and is not used again, and each
command takes it in place of the ID.

How to write a card: docs/cards.md beside this file.
The floor itself uses cards, save ID and send ID. Entries are files in $BOARD_DIR, and what is sent is added to $PH_NOTES."""
import argparse, hashlib, fcntl, json, os, pathlib, random, re, subprocess, sys, time
DIR = pathlib.Path(os.environ.get('BOARD_DIR', '.')).absolute()
KINDS = ('review', 'decision', 'permission'); STEPS = ('Research', 'ADRs', 'Verification'); TOP = 5
SIGNS = 'abcdefghjkmnpqrstuvwxyz23456789'   # without those that look alike: 0 and o, 1 and l and i

NAMES = {}   # the ID of what was sent, for the board
def refuse(why): sys.exit(f'floor: refused, {why}')
def put(p, text):
    if p.exists() and p.read_bytes() == text.encode(): return
    p.parent.mkdir(parents=True, exist_ok=True); t = p.with_name(p.name + '.tmp'); t.write_text(text); t.replace(p)
def dump(p, d): put(p, json.dumps(d, ensure_ascii=False, indent=1))
def file(id, kind=''):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,40}', id): refuse('an ID is small letters, digits and -')
    return DIR / f'{id}{kind}.json'
BAD = {}
def read(p, *needs):
    """A card or an answer, or nothing where the file cannot be read: BAD says why. Such a file is never written, and never taken for one that is not there."""
    try: d = json.loads(p.read_text())
    except OSError as e: BAD[p.name] = e.strerror
    except UnicodeDecodeError as e: BAD[p.name] = f'byte {e.start + 1} is no letter'
    except json.JSONDecodeError as e: BAD[p.name] = f'it breaks off or is wrong in line {e.lineno}'
    else:
        if isinstance(d, dict) and all(k in d for k in needs) and isinstance(d.get('asked', 0), (int, float)): return d
        BAD[p.name] = 'it holds something else'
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

def shorts():
    """Three signs for each entry that has none yet. Those of ended entries stay taken, since their files stay."""
    es = all_of_them(); taken = {e.get('short') for e in es} | {*bad_shorts()} | {f.stem for f in (DIR.parent / 'work').glob('???.md')}   # work has its own from the same pool
    for e in es:
        if e.get('short'): continue
        # With a digit in it, it is never a word.
        free = [s for s in (a + b + c for a in SIGNS for b in SIGNS for c in SIGNS) if s not in taken and any(x.isdigit() for x in s)]
        e['short'] = random.choice(free); taken.add(e['short']); dump(file(e['id']), e)
def whole(id):
    """The ID that belongs to three signs, or the one that was given."""
    if file(id).exists(): return id
    return next((e['id'] for e in all_of_them() if e.get('short') == id), bad_shorts().get(id, id))

def named(project, title):
    """The project first, once."""
    return title if not project or title.lower().startswith(project.lower() + ':') else f'{project}: {title}'
def project_of(pane):
    """The project of the piece that a session is at."""
    try: rows = json.loads((DIR / '.work').read_text())
    except (OSError, ValueError): return ''
    return next((w['project'] for w in rows if w['session'] == pane and w['is'] not in ('done', 'dropped', 'next')), '')
def works():
    """The accepted work as ph work has it (the floor writes it down), each piece as a page to read and comment on. It stands on a screen of its own."""
    try: rows = json.loads((DIR / '.work').read_text())
    except (OSError, ValueError): return []
    out = []
    for n, w in enumerate(rows):
        if w['is'] == 'dropped' or w['is'] == 'done' and w['ended'][:10] != time.strftime('%Y-%m-%d', time.gmtime()): continue
        if not (p := DIR.parent / 'work' / f"{w['id']}.md").exists(): continue
        _, _, rest = words_of(p).partition('\n\n')
        facts = [('Your words', f"\"{w['yes']}\", {w['yes at']}, {w['source']}" if w['yes'] else ''), ('It ends when', w['ends']), ('Now', w['step'] + (f", {w['checked']} checked" if w['checked'] else '')), ('Its page', f"[{w['page']}]({w['page']})" if w['page'].startswith(('/', 'http')) else w['page']), ('With', w['session']), ('Work', f"The guess is {w['guess']} min. Its begin was not seen, so its time is not measured" if w['imported'] else f"{w['took']} min, and {w['rest']} min of rest. The guess was {w['guess']} min" if w['started'] else f"The guess is {w['guess']} min"), ('After', w['after']), ('Found in', w['found in']), ('Proof', w['proof'] + (f", seen by {w['seen by']}" if w['proof'] else '')), ('Why it took so long, or so short', w['why'])]
        id = f"work-{w['id']}"; put(DIR / '.tasks' / f'{id}.md', f"# {w['title']}\n\n`{w['id']}` \u00b7 {w['project']}\n\n" + '\n'.join(f'- **{k}:** {v}' for k, v in facts if v) + '\n\n' + re.sub(r'## (?:Pieces, each with its check|Reports)\n\s*(?=##|\Z)', '', rest))
        out.append({'id': id, 'short': w['id'], 'project': w['project'], 'title': named(w['project'], w['title']), 'asked': n, 'holds': False, 'state': 'work', 'work': w, 'parts': [{'name': 'The piece', 'file': f'.tasks/{id}.md'}], 'yes': ''})
    return out
def words_of(p):
    """A page as it is. One that nobody can read is empty, and holds up no other card."""
    try: return p.read_text('utf-8', 'backslashreplace')
    except OSError: return ''
def asked_as(id):
    """What a yes to this card is a yes to, with all that it sets in motion. If it is another one when the yes is sent, the yes does not count. The time, the score
    and the place are not in it, and of the pages behind the card only their names: a session may still write on them."""
    if not file(id).exists(): return ''   # the Phactory Work asks nothing
    e = json.loads(file(id).read_text()); words = [words_of(DIR / x) for x in (f'{id}.md', f'{id}.summary.md', *[p['file'] for p in e.get('parts', [])[:1]])]   # the first page is what is new, on a card that comes back
    return hashlib.sha256(json.dumps([e['title'], e.get('yes'), e.get('no'), e.get('asks'), *[e.get(k) for k in ('go', 'enter', 'enter_no', 'ways', 'gives', 'ends', 'guess', 'work', 'step', 'project', 'parts')], *words]).encode()).hexdigest()[:16]
def waits(es):
    """The sessions that stand still until the host user comes, from what ph says (the floor writes it down). None of one that goes on or is closed, no page that is open for reading, and none twice:
    what a session needs stands on its card if it has one. A dialog in its tab is another thing, unless the card is about just that."""
    try: rows = json.loads((DIR / '.waiting').read_text())
    except (OSError, ValueError): return []
    holds, own = {e.get('pane') for e in es if e['holds']}, {e.get('pane') for e in es}; new = {}
    for w in sorted(rows, key=lambda w: w['n']):
        if w['group'] == 'holds' and w['kind'] != 'page' and w['pane'] and w['state'] not in ('working', 'gone') and w['pane'] not in holds and not (w['pane'] in own and w['kind'] in ('phantom', 'needs')): new[w['pane']] = w
    said = lambda w: ' '.join(w['message'].split()) or 'It waits for you'
    return [{'id': f'wait-{w["pane"]}', 'project': w['who'], 'title': named(project_of(w['pane']), said(w) if len(said(w)) <= 180 else said(w)[:177] + '...'), 'asked': w['waiting_since'], 'holds': w['kind'] not in ('phantom', 'needs'), 'state': 'open', 'kind': 'waits', 'go': w['pane'], 'parts': [], 'yes': '', **{k: w.get(k, '') for k in ('about', 'message', 'does', 'does_no')},
             # A dialog takes a key and no words.
             **({'enter': 'yes', 'enter_no': 'no'} if w['kind'] in ('phantom', 'needs') else {}),
             'answer': {'comments': [], 'whole': [], 'yes': None}} for w in new.values()]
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
def order(rows=None):
    """The one order of all that waits for the host user, an ID in each line of .order: the open cards, and the questions of sessions, which the floor names.
    Whatever has no place yet begins right behind the first five. What waits no more is not in it, so what comes after it has moved up. The floor makes its
    sections out of it (sorted in src/board.rs)."""
    f = DIR / '.order'; cards = {e['id']: e for e in sorted(all_of_them(), key=lambda e: e.get('asked', 0)) if e['state'] == 'open'}
    # The first time, by the places that the cards had, in the order in which they stood on the screen.
    had = f.read_text(errors='replace').split() if f.exists() else sorted((i for i in cards if cards[i].get('top')), key=lambda i: (0 if cards[i]['top'] <= TOP else 1 if cards[i]['holds'] else 2, cards[i]['top']))
    here = [i for i in had if i in cards or f'{i}.json' in BAD or (not (DIR / f'{i}.json').exists() if rows is None else i in rows)]
    here[TOP:TOP] = [i for i in [*cards, *(rows or [])] if i not in here]; put(f, ''.join(i + '\n' for i in here)); return here
def listed(rows=None):
    here = order(rows); es = sorted((settled(e) for e in go_on(all_of_them()) if e['state'] != 'done' or wrote(e['id'])), key=lambda e: (e['state'] != 'open', here.index(e['id']) if e['id'] in here else 0, e.get('asked', 0)))
    return [{'asked_as': asked_as(e['id']), **shown(e)} for e in es] + waits([e for e in es if not e.get('over')]) + [shown(f) for f in works()]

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

def add(v):
    p = argparse.ArgumentParser(prog='board add'); p.add_argument('id'); p.add_argument('--title', required=True); p.add_argument('--project', required=True); p.add_argument('--summary', default=''); p.add_argument('--kind', default=''); p.add_argument('--step', default='')
    p.add_argument('--yes', default=''); p.add_argument('--ways', default=''); p.add_argument('--no', default=''); p.add_argument('--ask', action='append', default=[]); p.add_argument('--holds', metavar='PANE'); p.add_argument('--blocks', action='store_true'); p.add_argument('--score', nargs=2, type=float, metavar=('NOW', 'LATER')); p.add_argument('--checked', default=''); p.add_argument('--work', default=''); p.add_argument('--from', metavar='PANE', dest='of', default=''); p.add_argument('--gives', metavar='PANE', default=''); p.add_argument('--ends', default=''); p.add_argument('--guess', type=int, default=0); p.add_argument('--enter', nargs=3, metavar=('PANE', 'YES', 'NO'), default=('', '', '')); p.add_argument('--before', default=''); p.add_argument('--after', default=''); p.add_argument('--place', type=int, default=0); p.add_argument('--new', metavar='PATH', default=''); p.add_argument('--file', action='append', default=[], metavar='NAME=PATH')
    a = p.parse_args(v); f = file(a.id); text = '' if sys.stdin.isatty() else sys.stdin.read().strip()
    if not f.exists() and re.fullmatch(rf'[{SIGNS}]{{3}}', a.id) and re.search(r'\d', a.id): refuse(f'there is no entry {a.id}. A new one gets its three signs by itself')
    if a.id.startswith('tasks-'): refuse('IDs that begin with tasks- are for the list of tasks')
    if a.new and (not f.exists() or a.file or a.summary or text): refuse('--new is for a card that comes back, and its page is all there is: no --summary, no --file and no text')
    if a.new and not (os.path.isabs(a.new) and os.path.isfile(a.new)): refuse(f'--new takes the whole path of a page that is there, and not {a.new}')
    if text and len(text) < 20: refuse('the text is what the title leaves out. Say it in a sentence, or leave it out: the title is the question')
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
    if a.work and not (DIR.parent / 'work' / f'{a.work}.md').exists(): refuse(f'there is no work {a.work}. ph work lists it')
    if a.gives and (go or a.work): refuse('--gives makes a new piece of work out of the yes: a card that enters its answer in a session, or that has its --work, needs none')
    if bool(a.gives) != bool(a.ends.strip()) or bool(a.gives) != (a.guess > 0): refuse('--gives PANE, --ends "WHERE IT ENDS" and --guess MINUTES go together')
    if a.gives and not is_there(a.gives): refuse(f'there is no session {a.gives} to give it to')
    if a.checked and not (a.step == STEPS[2] and re.fullmatch(r'\d+ of \d+', a.checked)): refuse('--checked is as "2 of 4", and only for a Verification')
    brief = a.summary.strip(); lines = [l for l in brief.splitlines() if l.strip()]; seen = re.sub(r'\]\([^)]*\)', ']', brief)
    if not a.new and (0 < len(brief) < 40 or not (brief or text)): refuse('--summary is missing or too short: whoever reads only that can answer. A short card may have a text in its place')
    if len(lines) > 20 or len(seen) > 1900: refuse(f'the summary has {len(lines)} lines and {len(seen)} letters. It has at most 20 and 1,900, so that whoever reads only that can answer')
    if a.holds and not stands_still(a.holds): refuse(f'{a.holds} does not wait: by ph it works or is done. Leave --holds out')
    parts = ([{'name': 'Summary', 'file': f'{a.id}.summary.md'}] if brief else []) + ([{'name': 'The question' if brief else 'Summary', 'file': f'{a.id}.md'}] if text else [])
    for one in a.file:
        name, _, path = one.partition('=')
        if not name or not os.path.isabs(path) or not os.path.isfile(path): refuse(f'--file takes NAME=/WHOLE/PATH of a file that is there, and not {one}')
        parts.append({'name': name, 'file': path})
    if a.new: parts = [{'name': 'What is new', 'file': a.new}]
    was = json.loads(f.read_text()) if f.exists() else {}; w = file(a.id, '.answer')
    if was and w.exists():
        # It is asked anew, so it wants its own yes. The comments that were sent stay, but not under a page that says only what is new.
        old = load(a.id)['answer']
        if old['yes'] and old['yes'].get('sent'): old['past'] = old.get('past', []) + [old['yes']]; old['yes'] = None
        old['past'] = old.get('past', []) + [x for x in old.get('each', []) if x and x.get('sent')]; old['each'] = []
        if a.new:
            for k in ('comments', 'whole'): old['before'] = old.get('before', []) + [c for c in old[k] if c.get('sent')]; old[k] = [c for c in old[k] if not c.get('sent')]
        dump(w, old)
    score = scored(a.score) if a.score else was.get('score')
    at = where(a, was)
    if not a.new: brief and put(DIR / f'{a.id}.summary.md', brief + '\n'); text and put(DIR / f'{a.id}.md', text + '\n')
    dump(f, {'id': a.id, 'short': was.get('short', ''), 'project': a.project, 'title': a.title, 'asked': time.time(), 'holds': bool(a.holds or a.blocks), 'go': go, 'stays': bool(go and not a.holds), 'enter': enter, 'enter_no': enter_no, 'pane': a.holds or go or a.of or was.get('pane', ''), 'state': 'open', 'kind': a.kind, 'step': a.step, 'checked': a.checked, 'score': score, 'work': a.work, 'gives': a.gives, 'ways': a.ways.strip(), 'ends': a.ends.strip(), 'guess': a.guess, 'parts': parts, 'yes': a.yes, 'no': a.no, 'asks': a.ask})
    shorts(); n = stand(a.id, at) if at else order().index(a.id) + 1; print(f'{json.loads(f.read_text())["short"]} {a.id} is on the Phactory Floor, at place {n}' + (', opened again' if was else ''))
def scored(two):
    if not all(0 <= n < 1000 for n in two): refuse('a score is two numbers from 0 up')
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
    here = [i for i in order() if i != id]; here.insert(n - 1, id); put(DIR / '.order', ''.join(i + '\n' for i in here)); return here.index(id) + 1
def number(n): return int(n) if re.fullmatch(r'[1-9]\d*', n) else refuse('a place is a number, 1 or more')
def top(id, n):
    if id not in order(): refuse(f'{id} is not open')
    stand(id, number(n)); show(open_only=True)
def back(id, n=''):
    """What has their answer waits for them again: a card, or the row of a session by its pane."""
    if file(id).exists(): n = n and number(n); dump(file(id), {**json.loads(file(id).read_text()), 'state': 'open', 'asked': time.time()}); n and stand(id, n); return
    f = DIR / '.wrote'; all = f.read_text(errors='replace').splitlines() if f.exists() else []; left = [l for l in all if l.split(' ')[0] not in (f'wait-{id}', id) and not l.startswith(f'ask-{id}-')]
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
def hand_over(text, id=''):
    """To ph, which knows whether a key of the host user was seen on our pane. With an ID it takes the same answer only once, so what it does not confirm is
    tried again, and what it does not take was not sent. A ph that knows no IDs gets it as before: if it cannot take it, it goes into the file."""
    notes = os.environ.get('PH_NOTES')
    if notes and id and os.environ.get('PH_ANSWERS'):
        why = 'ph does not answer'
        for wait in (3, 5, 8):
            try: r = subprocess.run([os.environ.get('PH_BIN', 'ph'), 'floor', '--id', id], input=text, capture_output=True, text=True, timeout=wait)
            except subprocess.TimeoutExpired: continue
            except OSError as e: refuse(f'{why}: {e.strerror}')
            if r.returncode == 0: return
            why = (r.stderr or r.stdout).strip().split('\n')[-1] or why; time.sleep(.5)
        refuse(why)
    if notes:
        try: r = subprocess.run([os.environ.get('PH_BIN', 'ph'), 'floor'], input=text, capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired): r = None
        if r and r.returncode == 0 and r.stdout.strip() in ('typed', 'not typed'): return
    with open(notes or DIR / 'sent-to-the-phantom.txt', 'a') as f: f.write(text)
def send(id, keys):
    """What is new becomes one message. Its first line is not set in and the others are: so ph tells one from the next.
    KEYS is what was pressed in the floor for this card, and only such a yes or no goes out: one that is just in the file, anybody can have written."""
    if aside := next(iter(sorted(DIR.glob(f'{id}.answer.before-*'))), None): refuse(f'older words on this card were not sent, and are in {aside}: look there, and move it away')
    if (DIR / '.unread' / id).exists() and keys.get('asked_as') != asked_as(id): refuse('what was written here before can be read again: look at it, and send it once more')
    e = load(id); a = e['answer']; now = time.time(); names = {p['file']: p['name'] for p in e['parts']}; out = []
    left, found = False, a
    same = keys.get('asked_as') == asked_as(id)
    pressed = lambda k: {'at': now, 'sent': None, 'is': k} if same and k in ('yes', 'no') else None
    a = {**a, 'yes': a['yes'] if a['yes'] and a['yes']['sent'] else pressed(keys.get('yes')), 'each': [x if x and x['sent'] else pressed(k) for x, k in zip((a.get('each') or []) + [None] * 6, keys.get('each', []))]}
    left = not same and any(k in ('yes', 'no') for k in [keys.get('yes'), *keys.get('each', [])])
    if a['yes'] and not a['yes']['sent']: out.append(f'No: {e.get("no") or e.get("enter_no") or "not this, " + e["yes"]}' if a['yes'].get('is') == 'no' else f'Yes{", " + e["ways"] if e.get("ways") else ""}: {e["yes"] or e.get("enter")}' + (' (the comment beside it counts where it says something else)' if e.get('ways') and any(not c['sent'] for c in a['comments'] + a['whole']) else '')); a['yes']['sent'] = now
    each = a.get('each') or []; new = [x for x in each if x and not x['sent']]
    if new and len(new) == len(each) and len({x['is'] for x in new}) == 1: out.append(f'No to all: {e["no"]}' if new[0]['is'] == 'no' else f'Yes to all: {e["yes"]}')
    for name, x in zip(e.get('asks', []), each):
        if x and not x['sent']: out.append(f'{"No" if x["is"] == "no" else "Yes"}, {name}'); x['sent'] = now
    for c in a['comments']:
        if not c['sent']: out.append(f'{names.get(c["part"], c["part"])}, line {c["line"]}, on "{c["quote"]}": {c["text"]}'); c['sent'] = now
    for c in a['whole']:
        if not c['sent']: out.append(f'On the whole: {c["text"]}'); c['sent'] = now
    if not out: refuse('the card has changed since: press y or n once more' if left else 'nothing new to send')
    # If this cannot be written down as sent, it is not sent: else it would go out twice.
    probe = DIR / '.can-write'; probe.write_text(''); probe.unlink()
    lines = [f'On the Phactory Floor, {e["short"] + " " if e.get("short") else ""}"{e["title"]}" ({e["project"]}, entry {id}), the owner says:'] + [l for o in out for l in o.splitlines()]
    # The same answer once more has the same ID, and another try after ph had no proof of a key has a new one.
    text = '\n    '.join(lines) + '\n'; name = 'c' + hashlib.sha256(json.dumps([id, e.get('asked'), a.get('tries', 0), text, [c.get('at') for c in a['comments'] + a['whole'] if c['sent'] == now]]).encode()).hexdigest()[:30]
    hand_over(text, name); NAMES[id] = name
    # What was not pressed stays as it was found: the floor shows it, and wants the key.
    dump(file(id, '.answer'), {**a, 'yes': a['yes'] or found['yes'], 'each': [x or y for x, y in zip(each, (found.get('each') or []) + [None] * 6)]})
    got = [bool(x) for x in each]   # what asks for several things stays until each has its answer
    if file(id).exists() and not left and not (any(got) and not all(got)): d = json.loads(file(id).read_text()); d['state'] == 'done' or dump(file(id), {**d, 'state': 'progress', 'holds': False})   # one that the phantom has ended stays ended

def again(id):
    """What was sent last on a card did not arrive as theirs: it is a draft again, and the card waits. What they picked wants its key."""
    e = load(id); a = e['answer']; all = [a.get('yes'), *(a.get('each') or []), *a['comments'], *a['whole']]; last = max((c['sent'] for c in all if c and c.get('sent')), default=None)
    for c in all:
        if c and c.get('sent') and c['sent'] == last: c['sent'] = None
    dump(file(id, '.answer'), {k: v for k, v in {**a, 'tries': a.get('tries', 0) + 1}.items()}); d = json.loads(file(id).read_text()); d['state'] == 'done' or dump(file(id), {**d, 'state': 'open'})

def goes_on(id):
    """A yes that was just sent goes into the accepted work by itself: a new piece for the session that the card names, or the next step of the one it is about."""
    e = load(id); a = e['answer']; said = [x for x in [a['yes'], *(a.get('each') or [])] if x and x.get('sent')]
    if not (e.get('gives') or e.get('work')) or not os.environ.get('PH_NOTES') or not any(x.get('is') != 'no' for x in said): return
    try: r = subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name('work.py')), 'card', e['short']], capture_output=True, text=True, timeout=60, env={**os.environ, 'WORK_BOARD': str(DIR)}); line = '; '.join((r.stdout if r.returncode == 0 else r.stderr).split('\n')).strip('; ')
    except subprocess.TimeoutExpired: line = 'nothing came back for a minute'
    if line: subprocess.run([os.environ.get('PH_BIN', 'ph'), 'tell', 'phantom', f'ph work, by the yes on card {e["short"]}: {line}'], capture_output=True)

def words(score):
    """As the picture of a card says it (src/board/bot.rs)."""
    n = lambda x: f'{x:.0f}' if x >= 9.95 else f'{max(x, .1):.1f}'.removesuffix('.0') if x > 0 else '0'
    return f' (score {n(score[0])}' + (f', later {n(score[1])}' if score[1] >= 1 else '') + ')' if score else ''
def show(open_only=False):
    here = order(); es = {e['id']: e for e in all_of_them()}
    for n, i in enumerate(here, 1):
        e = es.get(i)
        if f'{i}.json' in BAD: print(f'{n}     {i:20} cannot be read, and keeps its place'); continue
        print(f'{n} {e.get("short", "")} {i:20} {"holds up work" if e["holds"] else "open":14} {e.get("project", "")}: {e["title"]}{words(e.get("score"))}' if e else f'{n}     {i:20} a question of a session')
    for e in es.values():
        if not open_only and e['state'] not in ('open', 'done'): print(f'  {e.get("short", "")} {e["id"]:20} {e["state"]:14} {e.get("project", "")}: {e["title"]}{words(e.get("score"))}')
    [read(p) for p in DIR.glob('*.answer.json')]
    for n, why in sorted(BAD.items()): print(f'  {n} cannot be read: {why}. Put it right by hand, no command changes it')
    for p in sorted(DIR.glob('*.answer.before-*')): print(f'  {p.name} has older words that were not sent. Nothing of that card goes out until somebody has looked there and moved it away')

def main():
    cmd, *a = sys.argv[1:] or ['help']; DIR.mkdir(parents=True, exist_ok=True)
    if cmd == 'goes-on' and a: return goes_on(a[0])
    with open(DIR / '.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        shorts()
        if a and cmd in ('save', 'send', 'add', 'end', 'top', 'back'): a[0] = whole(a[0])
        if a and cmd in ('save', 'send', 'again', 'add', 'end', 'top', 'back', 'score'): sound(whole(a[0]))
        if cmd == 'cards': print(json.dumps(listed(a[1:] if a[:1] == ['rows'] else None), ensure_ascii=False))
        elif cmd == 'save': print(save(a[0], json.load(sys.stdin)))
        elif cmd == 'tell': hand_over(sys.stdin.read(), *a[:1])
        elif cmd == 'again' and a: again(a[0])
        elif cmd == 'send': before = load(a[0])['answer']; given = '' if sys.stdin.isatty() else sys.stdin.read().strip(); send(a[0], json.loads(given or '{}')); print(NAMES.get(a[0], ''))
        elif cmd == 'add': add(a)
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
    if cmd == 'send' and [load(a[0])['answer'].get(k) for k in ('yes', 'each')] != [before.get(k) for k in ('yes', 'each')]: subprocess.Popen([sys.executable, os.path.abspath(__file__), 'goes-on', a[0]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

if __name__ == '__main__':
    try: main()
    except OSError as e: refuse(f'{e.strerror}: {e.filename}')

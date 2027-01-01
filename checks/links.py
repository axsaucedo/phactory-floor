#!/usr/bin/env python3
"""A card opens by its ID, which ph writes into .open. A comment that somebody types is never lost by it. .ids has all cards that can be opened."""
import json, shutil, sys
import hand
until = hand.until; bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
d = hand.TMP / 'links' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); d.mkdir(parents=True)
def add(id): r = hand.store(d, 'add', id, '--project', 'shop', '--title', f'What becomes of {id}?', '--kind', 'permission', '--yes', 'It is done.', '--no', 'It is not.', '--summary', 'The shop has room for one more, for an hour of work.'); assert not r.returncode, r.stderr
IDS = [f'c{i:02}' for i in range(14)]; [add(i) for i in IDS]; short = {i: hand.entry(d, i)['short'] for i in IDS}
h = hand.Hand(d, 65, 47); st = h.state; until(h, lambda: st().get('entries') == '14')
def click(id): n = d / '.open.n'; n.write_text(id + '\n'); n.rename(d / '.open')
def is_open(id): return st().get('screen') == 'entry' and st().get('id') == id
listed = lambda: (d / '.ids').read_text().split() if (d / '.ids').exists() else []
# First: what is typed is never lost.
h.does('\r', 700); until(h, lambda: is_open('c00')); h.does('\r', 400); until(h, lambda: st().get('editing') == '1'); h.does('the red one, '); click(short['c05']); ok('a comment that is typed stays open, and the line says which card waits', until(h, lambda: f"#{short['c05']}_waits" in st().get('bar', '')) and is_open('c00') and st().get('editing') == '1', st())
h.settle(2500); h.does('not the blue one', 300); ok('all letters still go into it', st().get('editing') == '1' and is_open('c00'), st()); h.does('\r', 700); ok('once it is ended the other card opens', until(h, lambda: is_open('c05')), st())
ok('and the comment is whole, and kept', until(h, lambda: [c['text'] for c in hand.entry(d, 'c00')['answer']['comments']] == ['the red one, not the blue one']), hand.entry(d, 'c00')['answer']); ok('nothing was sent or answered by it', not (d / 'sent-to-the-phantom.txt').exists() and not hand.entry(d, 'c00')['answer'].get('yes'))
click(short['c02']); ok('from one card to another', until(h, lambda: is_open('c02')), st()); h.does('\x7f', 700); ok('and back to the list, at that card', until(h, lambda: st().get('screen') == 'overview') and st().get('id') == 'c02', st())
click(short['c13']); ok('one that is hidden in the list opens too', until(h, lambda: is_open('c13')), st()); h.settle(900); len(sys.argv) > 1 and h.shot(sys.argv[1] + '-open.png'); ok('the file is taken away', until(h, lambda: not (d / '.open').exists())); h.does('\x01y', 900); until(h, lambda: st().get('screen') == 'overview')
click(short['c13']); ok('and one that has its answer', until(h, lambda: is_open('c13')) and until(h, lambda: st().get('pick') == 'yes'), st()); h.does('\x7f', 700)
# On the last line before the question, which stands above the page. The same words are 2 lines higher too, and the session must not be told that line.
r = hand.store(d, 'add', 'c07', '--project', 'shop', '--title', 'What becomes of c07?', '--kind', 'permission', '--yes', 'It is done.', '--no', 'It is not.', '--summary', 'The old lamp in the window hangs askew:\n\nTake it away.\n\nTake it away.', inp='Shall the lamp go today?', place=''); assert not r.returncode, r.stderr
part = next(p['file'] for p in hand.entry(d, 'c07')['parts'] if p['name'] == 'Summary'); hand.store(d, 'save', 'c07', inp=json.dumps({'comments': [{'part': part, 'line': 5, 'quote': 'Take it away.', 'text': 'not this one'}], 'whole': []}))
h.settle(2500); click(short['c07']); until(h, lambda: is_open('c07')); h.does('C'); h.does('go on.'); h.does('\r', 700); c07 = lambda: hand.entry(d, 'c07')['answer']
ok('a comment on the last line before the question keeps its line once the card was opened and another was written', until(h, lambda: [c['text'] for c in c07()['whole']] == ['go on.']) and [(c['line'], c['text']) for c in c07()['comments']] == [(5, 'not this one')], c07()); h.does('\x7f', 700)
# A yes that is only in the file, with a comment that is not sent: the card says both, and still says the yes once the comment is out.
hand.store(d, 'save', 'c06', inp=json.dumps({'comments': [], 'whole': [{'text': 'is it dark there?', 'at': 1}], 'yes': True})); h.settle(2500); click(short['c06']); until(h, lambda: is_open('c06')); bar = st().get('bar', '')
ok('a yes from before is said beside a comment that is not sent', '1_not_sent_yet' in bar and 'Yes_from_before' in bar, bar); h.does('\x01\r', 900); row = lambda: next((l for l in (d / '.shown.txt').read_text().split('\n') if 'c06?' in l), '')
ok('and in the list once the comment is out, which takes no yes along', until(h, lambda: 'in progress' in row() and 'Yes from before' in row()) and not hand.entry(d, 'c06')['answer']['yes']['sent'] and 'is it dark there?' in (t := (d / 'sent-to-the-phantom.txt').read_text()).split('c06?')[1] and 'Yes' not in t.split('c06?')[1], row())
# On the heading of the 2nd part, which has 2 lines, so that it does not stand above the page.
r = hand.store(d, 'add', 'c09', '--project', 'shop', '--title', 'What becomes of c09?', '--kind', 'permission', '--yes', 'It is done.', '--no', 'It is not.', '--summary', 'The old lamp in the window hangs askew since May.', inp='Shall the lamp go today?\n\nThe ladder is there until noon.', place=''); assert not r.returncode, r.stderr
part = next(p['file'] for p in hand.entry(d, 'c09')['parts'] if p['name'] == 'The question'); c09 = lambda: [(c['part'], c['line'], c['text']) for c in hand.entry(d, 'c09')['answer']['comments']]
h.settle(2500); click(short['c09']); until(h, lambda: is_open('c09')); h.does('/The question\r'); h.does('\x0c\r'); h.does('which one?'); h.does('\r', 700); ok('a comment on the heading of a part belongs to that part', until(h, lambda: c09() == [(part, 1, 'which one?')]), c09())
h.does('\x7f', 700); click(short['c09']); until(h, lambda: is_open('c09')); h.does('gg'); h.does(']c'); s = st(); h.does('C'); h.does('go on.'); h.does('\r', 700); ok('and still does once the card was opened again and another was written', (s.get('part'), s.get('line')) == ('2', '1') and until(h, lambda: hand.entry(d, 'c09')['answer']['whole']) and c09() == [(part, 1, 'which one?')], (s, c09())); h.does('\x7f', 700)
# What sessions read of a card: where one is, and how many comments there are.
words = lambda: (d / '.shown.txt').read_text().split('\n'); click(short['c01']); until(h, lambda: is_open('c01')); h.does('G'); ok('the line for the whole card has its own words, and no number of a part', until(h, lambda: 'at the line for the whole card' in words()) and not any(l.startswith('at part') for l in words()), words())
h.does('C'); h.does('fine.'); h.does('\r', 700); one = until(h, lambda: 'on the whole: 1 comment' in words()); h.does('\x7f', 700); ok('1 comment is no 1 comments, on the card and in the list', one and until(h, lambda: any('c01?' in l and '(1 comment, 1 not sent' in l for l in words())), words())
ok('.ids has all of them, each in a line', until(h, lambda: sorted(listed()) == sorted(short.values())), listed()); hand.store(d, 'end', 'c04'); ok('and not one that is ended', until(h, lambda: short['c04'] not in listed() and len(listed()) == 13), listed())
# A picture that is given as a file is shown as the picture: its red is on the screen, and it is no part that cannot be read.
from PIL import Image
red = d.parent / 'red sketch.png'; Image.new('RGB', (400, 200), (255, 0, 0)).save(red)
r = hand.store(d, 'add', 'c08', '--project', 'shop', '--title', 'What becomes of c08?', '--kind', 'permission', '--yes', 'It is done.', '--no', 'It is not.', '--summary', 'The shop has room for one more, for an hour of work.', '--file', f'Sketch={red}', place=''); assert not r.returncode, r.stderr
h.settle(2500); click(short['c08']); until(h, lambda: is_open('c08')); page = (d / '.pages/c08.md').read_text(); f = d.parent / 'red.png'
def reds(): h.shot(f); return sum(p[0] > 240 and p[1] < 15 and p[2] < 15 for p in Image.open(f).convert('RGB').getdata())
ok('a picture as a file is shown as the picture', '![Sketch](' in page and 'cannot be read' not in page and until(h, lambda: reds() > 5000), page); h.does('\x7f', 700)
# A new card comes into the list also in normal mode, and one stays where one is. Only half a command and a comment that is typed hold it back.
r = hand.store(d, 'add', 'c10', '--project', 'shop', '--title', 'What becomes of c10?', '--kind', 'permission', '--yes', 'It is done.', '--no', 'It is not.', '--summary', 'The old lamp in the window hangs askew since May.', inp='Take the red lantern down today.\n\nThe ladder is there until noon.', place=''); assert not r.returncode, r.stderr
news = lambda id: f'What_becomes_of_{id}?' in st().get('bar', ''); normal = lambda: 'escape_back_to_reading' in st().get('keys', '')
def comes(id, secs=20): add(id); return until(h, lambda: news(id), secs)
h.settle(2500); click(short['c10']); until(h, lambda: is_open('c10')); h.does('/red lantern\r'); h.does('\x0c'); h.does('e'); h.does('e'); line = st().get('line'); was = normal()
ok('in normal mode a new card comes into the list', was and comes('d01'), st()); ok('and the card, the line and the mode stay', is_open('c10') and st().get('line') == line and normal(), (line, st()))
h.does('g'); ok('half a command holds it back', not comes('d02', 5), st()); h.does('e'); ok('until it is whole', until(h, lambda: news('d02')), st())
h.does('e'); h.does('v'); h.does('b'); h.does('\r'); h.does('this word'); ok('a comment that is typed holds it back', not comes('d03', 5) and st().get('editing') == '1', st()); h.does(' only'); h.does('\r', 700); ok('until it is there', until(h, lambda: news('d03')), st())
c10 = lambda: [(c['quote'], c['text']) for c in hand.entry(d, 'c10')['answer']['comments']]; ok('the cursor was where it had been, and the comment is whole', until(h, lambda: c10() == [('lantern', 'this word only')]), c10()); h.does('\x7f', 700)
# A card changes while a comment on it is typed. Each comment gets the line where its words stand now, on the screen and in what goes out.
def lines(*all): r = hand.store(d, 'add', 'c11', '--project', 'shop', '--title', 'What becomes of c11?', '--kind', 'permission', '--yes', 'It is done.', '--no', 'It is not.', '--summary', 'The shop has room for one more, for an hour of work.', inp='\n\n'.join(all), place=''); assert not r.returncode, r.stderr
def begin(on, text): h.does(f'/{on}\r'); h.does('\x0c\r'); h.does(text)
c11 = lambda: {c['text']: c['line'] for c in hand.entry(d, 'c11')['answer']['comments']}; on_page = lambda: sorted(int(l.split('on line ')[1].split(',')[0]) for l in words() if 'comment on line' in l); sent = lambda: (d / 'sent-to-the-phantom.txt').read_text().split('c11?')[-1]
lines('The bell.', 'The lamp.', 'The post.', 'The rope.'); h.settle(2500); click(short['c11']); until(h, lambda: is_open('c11')); begin('The bell', 'how loud?'); h.does('\r', 700); begin('The rope', 'how long?'); h.does('\r', 700); begin('The lamp', 'how red?')
new = ['The door.', 'The bell.', 'The lamp.', 'The post.', 'The bell.']; lines(*new); h.settle(2500); h.does('\r', 700)
ok('a comment has the line of its words once its card has changed: one from before, the nearer of 2 places, and one that was typed meanwhile', until(h, lambda: c11() == {'how loud?': 3, 'how red?': 5, 'how long?': 7}), c11()); ok('and the page says the same', until(h, lambda: on_page() == [3, 5, 7]), words())
lines('The roof.', *new)
for _ in range(5):
    h.does('\x01\r', 900)
    if until(h, lambda: 'how loud?' in sent(), 6): break   # a second Enter would open the next card in the list, if the first one was only late
ok('and what goes out right after another change has the lines of that one', all(t in sent() for t in ('line 5, on "The bell.": how loud?', 'line 7, on "The lamp.": how red?', 'line 7, on "The rope.": how long?')), sent()); until(h, lambda: st().get('screen') == 'overview')
click(short['c04']); ok('which says that it is settled', until(h, lambda: f"#{short['c04']}_is_settled" in st().get('bar', '')) and not (d / '.open').exists() and st().get('screen') == 'overview', st()); h.does('w', 500); click(short['c03']); ok('from the Work too', until(h, lambda: is_open('c03')), st())
click('../x'); ok('what is no ID opens nothing', until(h, lambda: not (d / '.open').exists()) and is_open('c03'), st()); h.kill(); print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

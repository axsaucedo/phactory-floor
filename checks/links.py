#!/usr/bin/env python3
"""A card opens by its ID, which ph writes into .open. A comment that somebody types is never lost by it. .ids has all cards that can be opened."""
import json, os, shutil, sys, time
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
click(short['c13']); ok('one that is hidden in the list opens too', until(h, lambda: is_open('c13')), st()); len(sys.argv) > 1 and h.shot(sys.argv[1] + '-open.png'); ok('the file is taken away', not (d / '.open').exists()); h.does('\x01y', 900); until(h, lambda: st().get('screen') == 'overview')
click(short['c13']); ok('and one that has its answer', until(h, lambda: is_open('c13')) and until(h, lambda: st().get('pick') == 'yes'), st()); h.does('\x7f', 700)
ok('.ids has all of them, each in a line', until(h, lambda: sorted(listed()) == sorted(short.values())), listed()); hand.store(d, 'end', 'c04'); ok('and not one that is ended', until(h, lambda: short['c04'] not in listed() and len(listed()) == 13), listed())
click(short['c04']); ok('which says that it is settled', until(h, lambda: not (d / '.open').exists() and f"#{short['c04']} is settled" in (d / '.shown.txt').read_text()) or until(h, lambda: 'is settled' in h.row, 3), (st(), h.row[-200:])); h.does('w', 500); click(short['c03']); ok('from the Work too', until(h, lambda: is_open('c03')), st())
click('../x'); ok('what is no ID opens nothing', until(h, lambda: not (d / '.open').exists()) and is_open('c03'), st()); h.kill(); print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))

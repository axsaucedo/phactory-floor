#!/usr/bin/env python3
"""Fills a folder with three made-up entries, for checks and for pictures in this repository: demo.py FOLDER/board"""
import json, pathlib, shutil, sys, time
H = pathlib.Path(__file__).resolve().parent; D = pathlib.Path(sys.argv[1]).absolute()
# It empties only a folder that it has filled itself, which it knows by its mark.
if (D / '.made-up').is_file(): shutil.rmtree(D)
elif D.exists() and (not D.is_dir() or any(D.iterdir())): sys.exit(f'{D} is not a folder that demo.py has filled, so it stays as it is: name another one')
D.mkdir(parents=True, exist_ok=True); (D / '.made-up').write_text('')
(D/'logo.md').write_text((H/'demo/logo.md').read_text().replace('LANTERNS', str(H/'demo/lanterns.png'))); shutil.copy(H/'demo/look.md', D/'look.md')
(D/'done.md').write_text('# The three spikes are finished\n\nNothing to decide. The page says what each of them showed.\n')
def e(id, project, title, hours, parts, **k): (D/f'{id}.json').write_text(json.dumps({'id': id, 'project': project, 'title': title, 'asked': time.time() - 3600 * hours, 'holds': False, 'state': 'open', 'parts': [{'name': n, 'file': str(x)} for n, x in parts], 'yes': '', **k}))
e('logo', 'lantern-shop', 'Which lantern becomes the sign?', 2, [('The lanterns', 'logo.md')], holds=True, yes='Lantern 2 becomes the sign.', no='The door stays without a sign.')
e('look', 'the board', 'How is the board drawn?', 5, [('The question', 'look.md'), ('The findings', H/'demo/findings.md')], state='progress')
e('done', 'the board', 'The three spikes are finished', 1, [('The question', 'done.md')])
(D/'look.answer.json').write_text(json.dumps({'comments': [{'part': 'look.md', 'line': 7, 'quote': '2D engine', 'text': 'why is it slow?\nis it the engine or the board?', 'at': time.time() - 3600, 'sent': time.time() - 3500}], 'whole': [], 'yes': None}))

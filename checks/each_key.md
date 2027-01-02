# Each key and button of the Floor, and what times it

Each has to change the screen within 100 ms. `at_once.py` starts the program anew for each of its cases. `each_key.py` presses many in one program and so lasts seconds. Both are red only if a key does nothing. `make slower` plays them with 2 commits in turns on one Mac and is red if a key got slower, or if a new one takes more than 100 ms.

## In the list

- `j`: at_once.py. `k`, `g`, `G`, `C-d`, `C-u`: each_key.py. The arrows, Home and End run the same line as `j`, `k`, `g` and `G`, so nothing times them alone.
- `j` at the last card and `k` at the first show nothing. That is meant: a key that has nothing to do stays silent.
- PageDown, PageUp: nothing yet. The branch that lets them go by a screen brings their times.
- The wheel, down and up: each_key.py.
- Enter: at_once.py. `l` and Right run the same line.
- `y`, `n`, `o`, which say that the card has to be opened first: at_once.py.
- Tab (all of a section), `v`: at_once.py.
- `p`, both ways: each_key.py. When the strip comes back its rows are there at once, and its picture when the metrics have drawn it.
- `t`: each_key.py, for the words at the foot. How soon the tab is there is up to ph.
- `q`: each_key.py, alone and beside the phantom.
- A click on a card, on Yes and on No: at_once.py.
- A click on the keys at the foot of the list runs what the key runs, so nothing times it alone.

## The row of keys, on every screen but an open card

- `w`: at_once.py. `f`, `?` and any key back from there, Backspace out of the Work: each_key.py.
- `m` and `s`: each_key.py, until the Floor has left the screen to that program. How soon the map or the metrics draw is their own affair.
- A click on a key of the row: each_key.py, on the Work.

## On an open card

- `j`, `C-d`, Tab, `/`, Backspace, Enter for a comment, a letter in it, Enter at its end: at_once.py.
- `C-a`, and then `y`, `n`, Enter or `O`, also by the signs of ph, and a click on Yes and No: at_once.py.
- `G`, `gg`, the wheel both ways, a click on a line: each_key.py. `k` and `C-u` go the other way through the same lines as `j` and `C-d`.
- Down to a link, Enter on it, Backspace out of that page: each_key.py.
- `C`, a paste, Escape in a comment, in a search, with something marked and with the cursor: each_key.py.
- `v`, a drag over words, `e`: each_key.py. All other keys of the cursor are the reader's own, and its project times them.
- The arrows to Yes, No and to 1 of several things, `C-a` `y` there, Enter there, Shift-Tab: each_key.py. A click on the yes of 1 of several runs the same line as `C-a` `y` there, and nothing times it alone.
- A click on the way back at the top: each_key.py. A click on a part in the head or on Send runs what Tab and Enter run, and nothing times it alone.
- `t`: each_key.py, for the words at the foot, as in the list.
- `a`, which shows all of a long command: each_key.py.

## What to know

- Escape is pressed as `ESC [ 27 u`, as a terminal sends it once the Floor has asked for that. A terminal that does not know this sends a bare `ESC`, and the reader waits 100 ms for what may follow, so there Escape is always late.
- The time ends when the program has written, not when the terminal has drawn it.
- The build of the quick checks (`fast.py`) paints no pictures and its clock stands still, so no time of a key can come from there.

## When ph is broken

- Slow, refusing or gone, for the question of an agent, a card and a comment: at_once.py, with a stand-in for ph.
- A real ph that restarts while the Floor is open: restarts.py. The Floor ends and starts with it. Its row says "2 not sent" for a comment that was ended and one that was still typed, and "it may have gone out already" for a yes that ph had. The next key brings each to the phantom once.

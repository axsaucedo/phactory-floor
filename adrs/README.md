# How the floor is, and why

The Phactory Floor stands in ph beside the phantom. It shows what needs the host user, who is the person that the sessions work for: cards to answer, to comment on and to allow. On `w` it shows the Phactory Work, the accepted work that `ph work` keeps.

## Where it is

- `bin/board` is the floor, and the phantom's command for cards ([cards.md](../docs/cards.md), with how to write one). `make build`, `make test`, `make try` (made-up cards, nothing is sent).
- `src/board.rs`: the list, cards, head, moves and sending. `src/entry.rs`: one page of all parts of a card, and its comments. `src/draw.rs`: the few things that we draw. `store.py`: the files.
- `src/board/asks.rs`: what a session asks on its screen, as a page, and the answer to it. `src/board/acts.rs`: what a command does, in words.
- `bin/work` and `work.py`: `ph work`, called by the plugin in `plugin/work`. `src/board/work.rs`: its screen.
- All text of a card is drawn by `md-editor`, as a library, which `make setup` fetches at one commit.

## What is open

- The floor becomes a plugin of ph, after the editor.
- Reports of `ph work` wake the phantom one by one. ph will collect them.

## How the work goes

- **Nothing real goes into this repository:** no card, comment or word of a person, also not in a commit message, a test or a picture. Checks use made-up work.
- **Before a card is changed or ended,** look whether something unsent is on it. It stays, and nobody is told what it says.
- **Checks** are in `checks/`, and each ends with "failed: none". Each has a folder of its own, so `make test` plays them side by side, 11 at once and the longest first: about 3 minutes. `make test ONLY="top keys"` plays those. They never reach the ph that is in use: a stand-in for `ph` comes first in PATH, and a ph of our own has its phantom off.
- **What is deleted is ours.** The Makefile goes to its own folder first and names a fixed one in it, and `checks/demo.py` empties only a folder with its own mark. Nothing that somebody hands in is deleted. `checks/deletes.py` plays it with a print for each delete.
- **What the floor shows is pictures,** so `ph read` gives nothing. The program writes it in words to `.shown.txt` beside the cards: the list or the card, its parts, the line, and where comments are, never what an unsent one says. Its first line has the process ID.

## Rules of the design

**The look**

- **The editor stays as it is.** The list, cards, buttons, the head and all movements are the board's. What the board needs from the editor is a general feature that `ph view` can use too, or it is not built.
- **No ground of our own.** The terminal's background stays wherever nothing has to stand out, so a wallpaper shows as in the pane beside it.
- **A row with a selection has bold cells,** else ph's shader does not look there and the selection has no look. `checks/shader.py` runs the floor through ph's real shader.
- **Speed:** at most 5 of 100 keys over 16 ms. Measure in turns with an older build, and not on an idle Mac, which lowers its clock.

**The keys**

- Each key does one thing: Tab the card and the parts, Down and Up the links, Backspace one step back, Escape the end of typing or marking. No key asks a second question. `checks/keys.py`.
- **No letter answers without C-a.** Somebody who begins to write with nothing chosen would else say yes to something. On an open card C-a turns the buttons Send, Yes and No into their keys, and they glow: then `y` sends yes and `n` no, with all comments, Enter sends the comments and what is marked. ph keeps `C-a o`, the pane before. Any other key ends it, and so do 5 seconds. A plain `y`, `n` or `o` does nothing anywhere, and the line at the foot says what to press. In the list Enter opens the card first. ph keeps the first C-a for itself and passes on the second, so there it is pressed twice. A ph that knows it gets our letters on an open card, and hands them over after one C-a by signs of its own: then nothing else answers. `checks/guard.py`.
- **What a session asks at its start** is a yes or a no too. Whether Claude Code goes on from a summary: Yes is the answer that it recommends, No is the other one, the whole session. The same question in several sessions is one card with one answer, and each gets it with its own code and text. What changes a setting for good is never a Yes: such a question has no buttons, and Enter goes to its tab. `checks/options.py`.
- **A word is never a command.** Enter ends a comment, and a click on the way back leaves the card, so somebody may go on writing there. With a comment that is not sent, letters less than 0.3 s apart count as a word: they open nothing and delete nothing. On an open card `f`, `w`, `m` and `s` are the reader's, as `w` to the next word. `checks/typed.py`.
- **One row of keys at the foot of every screen,** in the same place and order: the Floor, the Work, the map, the metrics, all keys, the way back. The one that is open is lit, and each key and each click leads there from every other screen. No other screen uses them for something else. Only an open card has none of them but the keys and the way back, since its letters are the reader's. While something is typed they are letters. `src/board/row.rs`, `checks/row.py`.
  - A program that has our pane for a while gets the row ready made: `FLOOR_ROW` is the text for its last row, and `FLOOR_KEYS` a JSON list of `[key, from column, to column, whether it is the open one]`. It ends with 10 and the place of the key in that list, and with 0 for the way back. The 2D engine does that for all that run in it.
  - A new screen is one line in `SCREENS` and one in `go_to`.
- **The pace of the day stands at the very top,** over the list and the Work: seven rows, two in a window below 30 rows, none below 16. When a card opens it leaves to the top with the list, in the same movement, and the page has the whole pane from the first picture on. It comes back with the list, and a key pressed meanwhile lands it at once. `p` switches it, and `.pace` remembers that. `checks/pace.py`.
  - phactory-metrics counts and draws it: `strip WIDTH HEIGHT OUT`, in pixels, writes `OUT.rgba` and then `OUT.json`, at once from the numbers that it has and again once it has counted. The Floor asks for it at the start, after a change of size and every 5 minutes, since one count takes about 5 seconds of a processor. While it has none it asks again every 10 seconds, and the chart takes its place when it comes: when ph starts, all sessions start at once, and the first answer may be late or fail. The first line of `.shown.txt` says `chart there`, `chart missing` or `no chart`. `checks/pace.py`.
  - The Floor draws only what the pointer finds: a line, a dot and a box with the words of that point. Leaving the pane says nothing, so the box goes after 10 seconds.
  - All else counts itself fewer rows, as for the row of keys, and knows nothing of it. Metrics that are missing or do not know it cost no room.
- **A yes takes one way, and a comment may choose another.** A card with several ways says with `--ways` which one its yes takes, and the line on what a yes does begins with that. The buttons say only Yes and No. A comment beside it goes out in the same message, which says that it counts where it says something else. Where an answer is entered in a session, the comments beside it go along in the same message, so it never acts on a yes that they had narrowed. `checks/ways.py`.
- **What has an answer says so, and leaves what waits.** A comment alone is an answer too. The card, the row of a session or the question of an agent goes to in progress at once, with "you answered 14:05, the phantom is on it". There what is on its way stands first, and then what was answered last, so an answer is still in sight. It comes back with another question, with new words of the phantom, or by `board back`. A dot alone is no answer and is not sent. `checks/answered.py`.
- **Every action answers at once, and says so when it fails.** `checks/at_once.py` measures it.
  - A key or a click changes the screen within 100 ms. Nothing that waits for another program runs on the thread of the screen: answers go out beside it, and `Reply` brings back what became of them.
  - What a helper found is drawn as soon as it is there (`FRESH`), and not at the next full second. ph is asked every 4 seconds which sessions wait, so a row can be that much later than the question.
  - An answer has a state with its time: sending, then that it has arrived. Its card leaves what waits at once.
  - One that does not go out says so in a sentence, on its card and at the foot. The card stands again where it stood, with the words and the yes or no, and it can be sent again. What cannot be written down as sent is not sent, so nothing goes out twice. The work that an answer sets in motion runs by itself.
  - What was read before somebody went on writing is never laid over their words.
  - What somebody types or picks is on the disk before anything else happens, in `.typed` beside the cards, since `store.py` may be long in coming to it. It goes from there once `store.py` has it. A Floor that ended in the middle hands it over at the next start, as not sent. The words on the question of a session stay there until ph has them, and are on its row again after a start: that it was answered is said only where ph knows the answer. There is a saving for each letter, and one with a newer behind it is left out. What is sent goes before the drafts of other cards.
  - What the disk did not take stays on the screen, and is written again every 5 seconds until it has it. No answer goes out without the words that were written on its card. While it is on its way nothing is saved over what goes out: what is written on the card meanwhile stays in `.typed` until it is known whether the answer arrived. `checks/kept.py`.
  - **An answer is with ph at the key.** ph looks for their key only for some seconds, and `store.py` can take longer on a busy machine. So the Floor makes the whole message and its ID itself (`message` in `src/board.rs`), writes both to `.typed/ID.sent`, and hands them to ph's socket from a thread of their own. What the disk does not take is not sent. `store.py send` then only writes down as sent what was in that message, and it is tried until it works. `checks/at_key.py`.
  - **A message that may have gone out is in doubt, until their next key.** That is so when the Floor ended in between, or when ph did not answer. It is kept as `.typed/ID.doubt`. Its comments are drafts again, its yes or no is shown pale, and the card says "it may have gone out already, press once more". At that key the Floor looks up in `PH_ANSWERS` what ph has. Only what is new goes out, and another answer than before says "in place of the yes of 21:07". If nothing is new, the same words go out under the same ID, which ph takes only once. If the list cannot be read, nothing goes out and the card says so. ph keeps only its last 50 answers there, and an older one counts as not there.
  - The list only decides what is left out of a message. It never writes a yes down, since any program can write that file. Only for a key of the Floor that still runs, a message that turns up at ph later is written down by itself.
  - A ph without `PH_ANSWERS` gets the message from `store.py send`, as before, in its place in the queue.
  - A ph that gives a program `PH_ANSWERS` knows each answer by an ID. The same answer has the same ID, so what is not confirmed is tried again and never arrives twice. The card says what ph says of it: which number it is, that the phantom works on something else first, that the phantom or the session has it. What did not get in, or has no proof of a key, comes back to the card with the words. `checks/states.py`.
  - An answer that presses keys in a session is not done with the key. Its row stays and says that ph looks what comes of it, then what shows that it is done. It leaves about a minute after the key. If nothing came of it, or ph says nothing for that long, the question waits again with the reason. Nothing is sent or pressed again without a key of the host user. A Floor that is closed meanwhile and opened again does not know that row any more: then the card of the question has the reason, and the phantom has been told.
  - A card that the phantom ends while words on it are not sent stays in the list, says that it is settled, and takes no yes or no. It goes when they are sent or taken away, and stays ended. If ph says later that they did not get in, it is there again with them. `checks/kept.py`.
  - A question that is over takes no word and no answer with it: the row stays until the words are sent, or until it is read why an answer did not get in. When its session asks something else, the words are on that row and say which question they were written on, there and where they go: `On your earlier question "TITLE": ...`. When it asks the same again they are as they were written, and its next question never counts as answered by the answer to the one before. A yes or no goes out once: a comment that is written after it goes to the phantom by itself. One that the phantom brings back (`back PANE`) takes another, with an ID of its own. After a start they are on no row until the session asks something. `checks/kept.py`. What Claude Code refused by itself, while its session went on, is no longer Blocking and says when that was.
- **An act that ph holds is shown whole,** to the last letter: who can see a repository, creating or deleting one, a release, a push by force. Any other long command is in short first, and `a` shows all of it. In short each command that can do more than read has a row: one that is not on the list of those that only read, one with an arrow into a file, however it is written, and all that is fed by a pipe into such a one. One that can run another inside it stands there to its end. What comes from the screen of a session is shown whole, since its rows cannot be told from lines, and so is a command with a text after `<<`, since only the shell knows where that ends. `checks/asks.py`.
- `v` shows lines in place of cards, `C` comments on the whole card. Beside the phantom `q` goes over to the talk.

**The list**

- **One order over all that waits,** by priority: the cards, and the questions of sessions. It is one file, `.order`, with an ID in each line, and no card has a place of its own. The sections are made out of it at each change (`sorted` in `src/board.rs`): the first five are the Top 5, then comes what is blocking among the rest, then Open, and then what is in progress. So when one has its answer, the next one is up in the same drawing.
  - The phantom gives the order (`--place`, `--before`, `--after`, `board top`). Age plays no part: a new card says its place or is refused. Whatever has no place yet, as the question of a session, begins right behind the first five.
  - What asks nothing any more, a settled card or a question that is over, and is only there for the words on it, stands behind all open ones and never in the Top 5. `checks/kept.py`.
  - Each stands in one place only. All sections but the first show five rows and how many more there are, and Tab opens and closes a section. `checks/top.py`.
- A card in the list is four rows: its ID, the pill "Blocking", its kind with the step, the score and the age; the title in full; the project; Yes and No. What an answer does stands on the page.
- **The score says how much agents have to work,** and stands beside the age and in the head of the open card: a number, our robot, and a second number. The first is what a yes starts at once, the second what may come after another yes, and only from 1 up. It has no unit on the screen. The phantom gives both with each new card (`--score`), and the order of the cards does not follow it. The robot is a list of boxes in `src/board/bot.rs`, so it needs no font. In words it is "score 4, later 1". `checks/scores.py`.
- **Blocking is only a permission that approved work needs,** or a dialog on a session's screen. Reviews and proposals are Open, also when their session waits.
- Sessions that wait come by themselves, from `ph waiting`: a dialog as Blocking, a question as Open.

**The card**

- The title is the question, then a summary that is enough to decide, then the pages. Three signs such as `6w2` name it. Nothing is said twice: the title comes again below the head only where the head cuts it. `checks/questions.py`.
- **Only the head stays, and it is as high on every card:** the title, cut if it is long, the signs, the sections, and a small yes and no with how many are answered. What the title leaves out, what a yes and a no do, and each thing with its own yes and no are the first section, and it scrolls out with the text.
  - It is a picture of ours above the page of the reader. The reader has all rows below the head, so its lower ones may not be seen: the rows that look different after a key say where one is, and so much goes out at the top.
  - The last row of a card has the keys that work where one is, and no others. In a narrow window the least needed go first, never what answers. `checks/keys.py`.
  - One line over it says what is marked and what sends it, or what went wrong. It takes a row only while there is something to say. In the list, what was sent stands at the right end of the keys.
- It is a question with Yes and No, and both say what happens then. A card for several things (`--ask`) takes one answer for all, or one for each: with the arrows on one of them C-a and `y` or `n` only mark that, and C-a and Enter sends. An answer for all goes to those that have none: it never goes over another one that is there. `checks/answers.py`.
- What was sent stays at its line in green, also when the card is asked anew or its page changes. `checks/again.py`.
- The steps are RAV: Research, ADRs, Verification. V closes its own loop: build a piece, check it against the real thing, mend, check again until it passes. A person is one check, at the end.

**The yes**

- **A yes on a card is the permission** for exactly what the card says, and it does whatever is needed. `--enter PANE YES NO` has ph enter the very words of the card in that session. No card sends anybody to a tab to type. What ph refuses stays picked and not sent.
- **Only a yes that was pressed in the running floor goes out.** One that is just in the file, where any program can write it, is shown and wants the key again, also after a new start or when the card has changed since. The same holds for what the last Floor had on its way, and for `board send` with an ID. At the key the card in its files is compared with the one that was read, value by value, and if one differs nothing goes out. What is sent goes to ph from the Floor's own process, and ph notes whether a key was seen on our pane.
- **An answer counts for the card that is shown.** Each key and click that answers goes through one place (`press` in `src/board.rs`): the card, with what it asks and where the list is, has to be what was drawn last, and has to have stood there for 0.3 s. A click also needs a pointer that has moved to it since, or 1 s. The time begins when the picture is written, and anew when the card itself or its place changes, not for another card. Else nothing goes out, the words and marks stay, and the line says to look again. What was pressed already comes before a new reading of the list, which still comes when keys keep coming. C-a is for the card that it was pressed on. `checks/seen.py`.
  - Each such key has a line in `.pressed` beside the cards: when, what, on which card with which title, how long that had stood, and whether it went out. It has no word of a comment and no text of an agent's question, stays on this Mac, and keeps about 2000 lines.
- **What a coding agent asks itself is a card that only a key on it answers.** ph holds the question (`PH_ASKS`), and the floor answers from its own process with the very text of the card. No file is read for it, since any program can change a file. `checks/asks.py`.
- Such a permission is a page like every card: what it does step by step, why it asks, and last the command. The phantom's words come from `asks/PANE.md` beside the cards and stand on top, marked as its own.

**The work**

- `ph work` keeps a page for each accepted piece. The phantom adds, orders and ends, the session that has a piece reports. `checks/work.py` plays it with a stand-in for ph and at the end in a real one. Two commands that write wait for each other, and none waits for what ph does with a report.
- The screen is the list of the floor in a second mode, so moving, opening, comments and the way back are the same. `checks/screen.py`.

**The names on the screen:** the Phactory Floor is what needs a person, the Phactory Work what they accepted, and the Phactory Backlog what is not decided. In code and file names the word board stays.

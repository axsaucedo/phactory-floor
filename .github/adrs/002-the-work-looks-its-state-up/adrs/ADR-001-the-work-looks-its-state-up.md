# ADR-001: `ph work` looks its state up

Accepted by the host user on 29 December 2026.

## What it is

The Phactory Work is the memory of the sessions: one file for each piece of accepted work. The Floor asks the host user, and the Work says what a question belongs to. A piece has many cards, and a card names the pieces it is about.

When states were typed, most of them were old within a day. So a file holds only what nobody can look up, and `ph work` looks up the rest each time somebody asks.

| Written by hand | Looked up |
|---|---|
| the yes, with its words and its source | whether it waits for the host user: from its cards |
| who has it | whether it is at work or stands still: from ph's sessions |
| its branch, once | whether it is built or merged: from git |
| "done" where no commit shows it | its step: from its newest card, or a yes in the chat |
| the end, with its proof and who looked at it | the times of begin and end, which are written by themselves |

What a session reports stays in the file as history. No state is made of it, but for a "done" or a "waits" that is its last word.

## Which source counts

The first line that fits says where a piece is.

1. **It has ended or was dropped.**
2. **waits for the host user:** a card that names it is open. A card that only is the source of its yes does not count.
3. **waits for the host user** or **at work:** its session asks something or works, and is at this piece. It is, if it has no other open one, or if what it says of itself (`ph about`, `ph needs`) names this one.
4. **unknown:** its session works, has several open pieces and names none of them, and its last word on this one is neither "done" nor what it waits for, and no report of the last 20 minutes.
5. **not in use** or **to be ended:** all of its branches are in main. It is not in use while what runs on this Mac does not have them yet (see below). Else the command that ends it stands under it, filled in as far as it can be looked up.
6. **waits for the host user:** its session asks something and does not say about which piece. One whose last word is "done" does not wait for that.
7. **stands still:** its session was closed. A branch with commits that main does not have, a last word "done" and a missing yes count before that.
8. **waits for a test run** or **waits for another piece:** the last word of its session says so (`ph work ID waits`), that session is still there, and so is that piece. If its session is at this piece and says "waits for" in `ph about`, it waits for what stands behind that. In "aa2: waits for bb2" it is at aa2, and not at bb2.
9. **waits for a merge:** its branch has commits that main does not have. If the piece it comes after is open, and its session has not said "done", it **waits for another piece**.
10. **not in use** or **to be ended:** the last word of its session is "done".
11. **needs a card:** it has no yes.
12. **next:** no session has it.
13. **waits for another piece:** the one it comes after is open.
14. **at work:** its session reported on it in the last 20 minutes and since it was given, or is at this piece and has rested for no longer than that. A turn that has just ended is no stop.
15. **stands still:** nothing has come for longer, or its session is at another piece.

In the one order of all work, on the Floor and on the page of a piece everybody reads only 8 states, made of these in 1 place (`in_words` in `src/work/look.rs`):

- **Running WHO:** its session is at work on it, or was in the last 20 minutes. Also what is to be ended, until its proof is in, whoever had it: that is the phantom's wording, with the host user's yes.
- **Waits for WHAT:** a test run, a merge, what its session names, or another piece by its ID, also one that nobody has begun.
- **You:** with the card or the session that asks, and without either if it has no yes and no card yet.
- **Ready:** it has its yes, and nobody has it.
- **Nobody has it, WHY:** it had begun and its session was closed, or it never had one. What it still needs stands behind that, such as its proof or a merge, and it is never Running. With an open card it is a You. The first line of the list has their number. ph itself tells the phantom at the moment when such a session closes.
- **Finished, not in use:** its commit is in main, and what runs here is older.
- **Stopped, WHY:** it had begun, and nothing has come for more than 20 minutes. Also where nobody can tell, with what could not be looked up.
- **Done:** it leaves the list, and its page stays.

Where there is no order yet, `ph work` and the Floor still list the pieces in groups by the names above.

**What runs here** says itself from which commits it was built: ph in its answer to `version`, with those of its md-editor and the 2 engines, and the Floor in the first line of `.shown.txt`. If one of them is a commit of the piece's repository, its branch has to be in that commit too, and `ph work end` refuses a proof that isn't. A repository of which nothing runs here, a file or a page has nothing to arrive and ends as ever, a change of only tests or texts beside the program too (but not `docs/cards.md`, which sessions read here), whatever others have in main before it, and so does all where an older ph and Floor say nothing. Merged by a squash or written anew, a branch can't be found in main, so such a piece waits for a merge until somebody ends it with the commit. Not taken: a table of which project is which program, and the date of a build, which says nothing of what is in it. `checks/where.py`.

So what is true now counts before what was said once, and a piece whose session says what holds it up never looks like one at work. `ph work check` names pieces that wait for each other.

A source that is needed for a line and cannot be read gives **unknown**, with the reason, and no later line is looked at. A card that cannot be read is named at the top of the list, since any piece may be on it. A page that cannot be read hides no other piece: the list names it, `ph work check` says why, no command changes it, its ID stays taken, and what comes after it isn't ready. An answer that cannot be read is never taken for none: the step is unknown, its card stays when the piece ends, and a yes there makes no piece before the file is put right. `checks/unread.py` plays each kind.

A branch without a commit of its own says nothing. Main is the local one or the one of origin, whichever has the commit.

## What was not taken

- **States in the files that a program keeps up to date:** they are old again when it does not run.
- **The branch looked up from the folder of the session:** a session has several pieces and changes its folder. A wrong branch would say "merged" of work that is not.
- **Copying cards into the file:** two copies drift apart. `ph work ID` prints the file and then its cards with their answers.
- **Ending a piece by itself once it is merged:** somebody who did not build it has to have looked.

## What it costs

A branch has to be named once, or a piece that is built stands under "stands still". A branch that was squashed into main is never seen as merged, and is ended by hand. One that was deleted after its merge gives "unknown", and is ended by hand too.

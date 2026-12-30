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

What a session reports stays in the file as history. No state is made of it, but for a "done" that is its last word.

## Which source counts

The first line that fits says where a piece is.

1. **It has ended or was dropped.**
2. **waits for the host user:** a card that names it is open. A card that only is the source of its yes does not count.
3. **waits for the host user** or **at work:** its session asks something or works, and is at this piece. It is, if it has no other open one, or if what it says of itself (`ph about`, `ph needs`) names this one.
4. **unknown:** its session works, has several open pieces and names none of them, and its last word on this one is not "done".
5. **waits for a merge:** its branch has commits that main does not have.
6. **to be ended:** all of its branches are in main, or the last word of its session is "done". The command that ends it stands under it, filled in as far as it can be looked up.
7. **waits for the host user:** its session asks something and does not say about which piece.
8. **next:** no session has it.
9. **stands still:** its session rests for more than 10 minutes, was closed, or is at another piece.

A source that is needed for a line and cannot be read gives **unknown**, with the reason, and no later line is looked at. A card that cannot be read is named at the top of the list, since any piece may be on it. A page that cannot be read hides no other piece: the list names it, `ph work check` says why, no command changes it, its ID stays taken, and what comes after it isn't ready. An answer that cannot be read is never taken for none: the step is unknown, its card stays when the piece ends, and a yes there makes no piece before the file is put right. `checks/unread.py` plays each kind.

A branch without a commit of its own says nothing. Main is the local one or the one of origin, whichever has the commit.

## What was not taken

- **States in the files that a program keeps up to date:** they are old again when it does not run.
- **The branch looked up from the folder of the session:** a session has several pieces and changes its folder. A wrong branch would say "merged" of work that is not.
- **Copying cards into the file:** two copies drift apart. `ph work ID` prints the file and then its cards with their answers.
- **Ending a piece by itself once it is merged:** somebody who did not build it has to have looked.

## What it costs

A branch has to be named once, or a piece that is built stands under "stands still". A branch that was squashed into main is never seen as merged, and is ended by hand. One that was deleted after its merge gives "unknown", and is ended by hand too.

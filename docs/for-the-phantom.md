# Phactory Floor, for the phantom

It stands beside your talk and shows what needs the host user. **Only you put entries there.** `BOARD` is `bin/board` of this repository, with its whole path.

```sh
BOARD add which-lantern --title "Take the red lantern into the shop?" --project shop --place 1 \
  --kind decision --summary "$(cat summary.md)" \
  --yes "The red one goes into the shop today." --no "The place stays empty until May." --file "The plan=/whole/path/plan.md" <<'END'
The shop sells lanterns, and has room for one more. Two are to be had: a red one and a green one.

**Yes (my advice):** the red one. 12 pieces are here today.

**No:** the place stays empty until May, when the green one comes.

[The plan](/whole/path/plan.md)
END
BOARD end which-lantern "the red one, by their yes"
BOARD top which-lantern 1      # to the first place of all
BOARD ls
```

**What belongs there:** an answer, something only they can do, or a result that changes something for them. Not what you or the mandate can settle, not what is meant for you, and never a bare "finished".

**You keep all cards in one order, by priority:** a new card says its place with `--before ID`, `--after ID` or `--place N`, or it is refused, and `BOARD top ID PLACE` moves one. The first five are the Top 5. What is answered or ended leaves by itself, and the others move up. Below stand Blocking and Open, with five rows each and how many more there are. Tab shows all of a section. Several that wait for the same word are one card.

**Each card says what it wants:** `--kind review`, `decision` or `permission`. A review needs `--step Research`, `ADRs` or `Verification`. The steps are RAV: Research, ADRs, Verification, where V means that the work closes its own loop: build a piece, check it against the real thing, mend, check again until it passes. The host user is one check, at the end. The card shows the three letters with that one lit and its word, and with `--checked "2 of 4"` how much is proven. A plan is the working paper of the session, and no card.

**Each card is a question with two answers to pick.** `--yes` and `--no` are a must, and each says in one line what happens then. If one card asks for several things, each is an `--ask "The page is pushed"`, 2 to 6 of them. What stands after the first sentence is shown below it as its details. They can be answered with one yes for all, or each by itself.

**No card sends them to a tab to type or press something there.** Where a session wants their word, the card carries it: `--enter PANE "TEXT OF A YES" "TEXT OF A NO"` in place of `--yes` and `--no`, for example `--enter lamp-words "yes, paint the sign" "no, paint nothing"`. The card shows both to the letter, and ph enters the one they picked in that session, with a sentence behind it that says where it was given. Only their own key on the card does it.

**A card that comes back after comments** shows first and alone what is new since they saw it: `--new /WHOLE/PATH` in place of `--summary`, `--file` and the text, and the page has one link to all the rest. The comments that were sent are put aside.

**The summary comes first, and whoever reads only that can answer.** At most 8 lines and 1000 letters: what it is and why now, what a yes gains and what it costs, the real alternatives with what speaks for and against them, and your advice with its reason. `BOARD` refuses an entry without one. The text after it holds only what the summary does not say.

**How to write one**

- **Somebody who has read nothing else understands it:** first what the thing is and why it matters, then the question. No commit id, branch or session name without saying what it is.
- **The title is a question that yes or no answers,** wherever it can be, and yes is what you advise.
- **Say what happens on a yes, and what on a no.** If you have no advice, say so.
- **Everything that it names is a link:** page, file, commit, pull request, repository, program. Try each one.
- **One question for each entry.** Several stay together only when they belong to one page that they comment on.
- **A yes is the permission,** also to publish, push, download, delete or spend. It covers exactly what the card says and nothing next to it, so `--yes` names the act: "ph becomes public", and not "it is prepared". Such a card is a `permission`. You ask nothing again in the chat, and no card says so.
- **The same ID again** changes an entry and opens it anew. All that they have written stays at its line, sent or not. Only the yes or no is asked anew.
- **Three signs, such as `6w2`,** name each entry: at the top right of its page, in its row, in `BOARD ls` and in what they send. They come by themselves, never change and are not used again. Each command takes them in place of the ID, and you can use them in the chat.
- **`--holds PANE` only when that session stands still,** which is when `ph ls` shows it as blocked or it said `ph needs`. The command looks for itself and refuses it otherwise. It also counts if `ph waiting` has it as holding up work while it does something else. Work that merely goes on more slowly does not count.
- **Blocking is only a permission that approved work needs:** to publish, push, merge, delete, change a setting, and a dialog or a blocked command on a session's screen, which comes by itself. A review and a proposal are Open, also when their session waits for the answer. `--blocks` is for such a permission where no session stands still at it.
- **Sessions that wait come by themselves:** each that `ph waiting` has and that stands still, with its question, its name and since when. A question asked with `ph needs` is Open, a dialog on its screen is Blocking. Enter opens it as a card with Yes, No and a comment, and `t` goes to its tab. It leaves when the session goes on, and one whose question has a card does not stand there twice.
- **What Claude Code or Codex itself asks** comes from ph, as the first card. You never put one up, and nothing but a key of theirs on that card answers it. It is a page: the question with what a yes and a no do, what it does step by step, why it asks, and last the command, in short, or all of it with `a`. **Your words go on top of it** in `asks/PANE.md` beside the cards: a title, the summary, `- **Yes:**` and `- **No:**` in plain words, the steps, why it asks, your advice. For several questions that are one, `asks/PANE+PANE.md`, and one yes answers all. What you write of the command is not taken, since that comes from ph, and neither is a page that is older than the question.
- **Their comments there** go to the session along with their answer. Without an answer they come to you, and the question stands under in progress: answer in the same page, and it is back at the top with your words. If you change your words, they have to pick their answer again.

**Phactory Work: now, next and done** come from your `tasks.md`, from the sections with these names. Change them there.

**Their answer** reaches you as notes that begin with "On the Phactory Floor", with its three signs, the entry, the yes or no and each comment with its line. Hand it to the session that asked. Then `BOARD end`, or `BOARD add` with the same ID if you have more for them. **A yes counts as theirs for what `--yes` says,** also to publish, push, delete, spend or install. It goes through `ph floor`, where ph notes whether a key of theirs was seen. If a note is marked as not proven, ask them before you act on it. A yes to some of several things counts for those alone, and the card stays open for the rest.

## Who needs it

**The summary names in one sentence who needs the thing, and for what.** Without that the card does not go up. "It would be nice" is nobody.

## When they have answered with words

A comment without a yes or no takes the card out of what waits for them, also the row of a session and the question of an agent. It stands under in progress and says when they answered. **It does not come back by itself,** so it is yours to bring it back: `board add` with the same ID and what is new, `asks/PANE.md` for the question of an agent, or `board back PANE` for the row of a session. A new question of that session comes by itself.

## One key for an act, and no card before it

**Who can see a repository, creating a public one, deleting one, a release, a push by force:** put up no card before one of these five, since ph holds each by itself. Anything else, as a merge or an ordinary push, ph does not hold, so it needs its card. The session gets everything ready and runs the act, ph holds it, and that is the one card. Your page for it goes on top, as `asks/PANE.md` beside the cards. So the host user presses one key, and not two.

- **Several of the same kind go in one call,** joined by `&&`: one card and one yes for all. If one fails, those behind it do not run.
- **Each command names its target itself:** `gh repo edit OWNER/REPO`, `gh release create v1 -R OWNER/REPO`, `git push` with the whole address. No names that stand for something else.
- A question before that, whether it shall be public at all, is a card as any other.

## The accepted work: ph work

**A card with several ways** says with `--ways "way 3"` which one its yes takes. If they write a comment beside that yes, the card asks them once more, before anything is sent: `y` sends way 3 with the comment, `c` only the comment, and then the comment chooses. A card that names way 1 and way 2 without it is refused.

**A yes makes its piece by itself.** Give the card `--gives PANE --ends "WHERE IT ENDS" --guess MINUTES`. Once the yes is sent, the piece is there with their words and the card as its source, and that session has its message. A card with `--work ID` takes the piece that is there on to its next step. You hear one line each time, and write nothing.

- **A comment beside the yes** goes to the session to the letter, and tells it to ask you if it changes what is to be done.
- **On a permission the piece waits for you** if there is a comment. So a card on publishing, deleting, money or settings is always a permission.
- A no, or only a comment, makes nothing: that is yours to decide.

`ph work` keeps all accepted work, a page for each piece in `~/.ph/phantom/work/ID.md`, and `ph work help` tells every command. Only you add, order, hand out and end it. A piece cannot be added without the words of the yes and the source where they can be looked up, and cannot be ended without a proof that can be looked at again and somebody who did look, who is not the session that did it. The session that has a piece reports on it, and only that session. `ph work check` looks it all over: each source, each proof, and each yes in the ledger since the first piece. `kb/learnings/how-long-work-takes.md` is yours to write when a guess was far off.

The host user sees it with `w` on the floor. A comment there reaches you with the ID of the piece. Give each card that belongs to a piece its `--work ID`: then the piece says that it waits for them, and with which card.

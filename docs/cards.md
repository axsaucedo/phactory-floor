# Guide: cards of the Phactory Floor

Read this before you put up, change or end a card, or act on an answer. `board` stands for the program that your own instructions name with its whole path.

## Before you add one

- Who needs it, and for what? If nobody does, it goes to the backlog.
- Can you or the mandate decide it, or does it fit on another card? The plan of approved work and a bare "finished" are no cards.
- Place it by priority: first what holds up approved work, then the answer that moves the most, then what takes a minute.

## The question

- 1 question that yes or no answers. Yes is what you advise, and the title is the question.
- `--yes` and `--no` say what happens then, in 1 line each. A yes covers only what `--yes` names, so name the act: "ph becomes public".
- Somebody who has read nothing else understands it. Explain names, and link each thing you mention with its whole path.
- Several things to approve: an `--ask "NAME. DETAILS"` for each, 2 to 6.
- Several options for 1 thing: a numbered list in the overview, and `--ways "1"` with the number of the one you advise. Refer to an option by its number.
- If a session needs the host user's word typed: `--enter PANE "TEXT OF A YES" "TEXT OF A NO"` in place of `--yes` and `--no`.

## The overview

- The host user can decide from it alone. At most 20 lines and 1,900 letters, with bullets and no table.
- No rows "Question", "Yes" or "No": the title, `--yes` and `--no` stand on the card already.
- Leave out a row that wouldn't change the answer. A short card has only the 3 lines on where it comes from.
- A bigger review links its documents below the overview. Something large gets a card of its own.

The templates below serve the content. Leave out or change what doesn't fit your card, and use bullets.

### Where it comes from

Every card begins with these 3 lines, before the template of its kind. The host user has many cards and may have forgotten this one.

- **You asked,** with the day and time: the host user's own words, cut to what matters. Copy them from the log, never from memory. If the card follows an earlier one, name that card and its answer. If the host user never asked, say who did and why.
- **What it's about:** 1 or 2 sentences for somebody who has forgotten everything, with every name explained.
- **What came out:** what has happened since. Leave it out if nothing has.

The rest of the overview doesn't repeat them.

```markdown
**You asked,** yesterday at 16:10: *"can people order a lantern without calling us?"*

**What it's about:** the shop takes orders only by telephone, and nobody answers it after 18:00.

**What came out:** we tried 2 order pages of other shops. Both lose an order when the internet breaks.
```

### Research

The card asks for a yes to research that is still to be done, so say what will be researched.

- Why, with what we know so far, in 1 or 2 sentences.
- What we'll research: the key areas and actions, with the projects of others that we'll look at, each with its link and what we look for there.
- The spikes, each with what it tells us. First try the projects of others themselves on our own case, side by side. Then our own open questions.

```markdown
Customers want to order from their phone. Our internet breaks about once a week, and we don't know yet how an order survives that.

**What we'll research:**

- How [Shop A](https://example.com/a) keeps an order on the phone and sends it later.
- Which fields an order needs. [Shop B](https://example.com/b) asks for only 4.
- How our till can take orders from outside.

**The spikes:**

- We order 20 lanterns in Shop A and in Shop B with the internet off, to see which orders survive.
- We break the line in the middle of an order, to see if it survives.
- We send 500 orders, to see if the list stays quick.
```

### ADRs

- What gets built.
- How many ADRs there are and how they're grouped, then our recommendation for each. Where it helps, add a brief "instead of XYZ". An obvious decision needs none. No row for trade-offs: they are in the ADRs.
- What a yes starts.

```markdown
**What gets built:** customers order a lantern by phone, and the order is in the till at once.

**3 ADRs: 1 on the page, 2 on the till.**

- Page: a plain web page with 4 fields, instead of an app.
- Till, arrival: each order is a file in a folder that the till reads already.
- Till, no internet: the phone keeps the order and sends it later, instead of showing an error.

**A yes starts:** the page with made-up orders, today.
```

### Decision

- What there is to decide.
- The options, as a numbered list.
- The recommendation and its reason.
- Advantages.
- Trade-offs.

```markdown
**To decide:** the shop has room for 1 more lantern.

1. The red one, 12 pieces are here today.
2. The green one, it comes in May.

**I recommend 1,** since we can sell it in December.

**Advantages:** the supplier takes back what we don't sell.

**Trade-offs:** it costs 4 euros more.
```

### Several things to approve

A bullet for each thing: what it is, what changes for the host user, and its catch if there is one. No options, recommendation, advantages or trade-offs over all of them. Each thing has its `--ask`.

```markdown
**3 small changes for the shop:**

- Opening hours on the web page: customers see at once if you're open.
- A bell at the door: you hear customers from the back room. It rings for the postman too.
- Receipts by email: you print less paper. The customer has to type an address.
```

### Action or permission

Why, then **Action:** with exactly what will be carried out, step by step. Add **Risk** only if there is a real one, with its mitigation in the same row if there is one. The command comes last.

```markdown
Nothing uses the folder with last year's pictures, and it has 21 GB.

**Action:** the session shop deletes the folder pictures-2025. The 40 pictures on the web page stay.

**Risk:** a picture that somebody still wants is gone for good. The session searches for links to the folder right before.

sh /whole/path/remove-pictures.sh
```

### New to try

A review with `--step Verification`, titled "New to try: WHAT". Yes means that all of it works.

```markdown
**Try first: C-a S.** Your plugins are on top of the settings, each with a button.

- Open the palette and press Escape: it closes at once.
```

- Bundle small features, the most useful first. Have a session that didn't build them try them before.
- A large feature gets a longer page behind the card.

## Commands

```sh
board add ID --place 3 --guess 30 --project NAME --kind decision --title "QUESTION?" --yes "WHAT THEN HAPPENS" --no "WHAT THEN HAPPENS" --summary "OVERVIEW" --file "Details=/WHOLE/PATH.md"
board top ID 3        # move it
board end ID "WHY"    # it is settled
board back ID         # bring it back after a comment
board ls
```

- Each `--file "NAME=/WHOLE/PATH.md"` adds a page with details. A text after `<` is optional: 1 sentence for what the title leaves out.
- `--kind` is `review` (with `--step Research`, `ADRs` or `Verification`), `decision` or `permission`. Publishing, deleting, money and settings are a `permission`.
- A new card says its place: `--place N`, `--before ID` or `--after ID`.
- `--guess MINUTES` on every card: the agent time after a yes. `--work ID` names the piece of work that the card is about, or 1 ID for each `--ask`, in their order. Once there's an order of all work, a card without it is refused, and the cards stand in the order of their pieces. With `--gives PANE --ends "WHERE IT ENDS"`, the yes becomes that session's piece of work.
- `--holds PANE` only if `ph ls` shows that session as blocked. Leave it out for a session that has finished.
- `board --help` has every option.

## Changes and answers

- The same command with the same ID changes a card. Change nothing while the host user has it open.
- After comments, bring it back with only what is new: `--new /WHOLE/PATH` in place of `--summary`, `--file` and the text.
- The answer comes as a message that begins with "On the Phactory Floor". Pass it on at once in the host user's words. If ph didn't see the host user type it, ask.
- A yes to some of several things counts for those alone. After a comment without a yes or no, answer on the card and bring it back.
- ph makes a card for each dialog, each `ph needs` and the 5 acts it holds. To explain one in plain words, write `asks/PANE.md` beside the cards.
- A merge, a push or another deletion needs a card from you, unless the mandate covers it.

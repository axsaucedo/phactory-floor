# Working in phactory-floor

The Phactory Floor: one place where a person reviews, answers and allows what their sessions bring them.

Read `adrs/README.md` first: it has the rules of the design, how the work goes and what is open. A change that alters a rule changes it there in the same commit.

- **Keep it simple.** The simplest thing that works. Fewer files and fewer lines win.
- **Nothing of a person's real cards, comments or words goes into a commit,** also not into its message, a test, a picture or a page. Checks and pictures use made-up work.
- **Never lose what somebody typed,** and never send what they did not send.
- **Never weaken, skip or delete a check to make it pass.** They are played against the real program with real keys, and never against the `ph` that is in use.
- **Commit eagerly, in small steps,** each with a body that says why and how it was checked.
- **Writing.** Short plain sentences, no em-dashes, straight quotes, no hard-wrapped Markdown.

Run everything through `make`: `setup` once, then `build`, `try`, `test`, `lint`, `speed`, `film`.

This is the one real file. `AGENTS.md` and `CLAUDE.md` are symlinks to it.

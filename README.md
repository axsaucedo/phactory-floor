# phantom-floor

One place in the terminal where you read, comment on, answer and allow what your coding agents bring you. It belongs to [phantom-factory](https://github.com/axsaucedo/phantom-factory) (the command `ph`), which runs many agent sessions in one terminal, and stands there as the Phantom Floor beside the phantom, the session that leads the others.

![Cards in a list. One opens with a summary and a picture, gets a comment and a yes, both are sent, and then the accepted work is shown](docs/film.webp)

```sh
git clone https://github.com/axsaucedo/phantom-floor && cd phantom-floor
make setup    # once: fetches our Markdown reader, its two engines and the crates
make try      # the floor with made-up cards. Nothing is sent anywhere
```

In `make try` no ph takes your answer: a card that you have answered says first that ph has not confirmed yet and after a while that the phantom is on it, though there is none. `w` stays empty. Your words lie in `tmp/try/board/sent-to-the-phantom.txt`.

You need [Rust](https://rustup.rs), `git`, Python 3 and a Mac with [Ghostty](https://ghostty.org), because all text is drawn as pictures. `make try` says so and ends in a terminal without them, tmux too. Another terminal that shows pictures may work, and nobody has tried one. Linux does not work, since the text is drawn with the fonts of macOS.

## What it does

- **A card is a question with a yes and a no,** and both say what happens then. First comes a summary that is enough to decide, then the pages behind it: Markdown, pictures, tables and diagrams.
- **You comment on any line,** as in a review, and send it all at once.
- **A permission that a coding agent asks for is a card too.** It says in words what the command does, and your key on the card answers it. Only that key does.
- **The accepted work is one key away.** `w` shows what waits for you, for a merge or for its end, what stands still, what is at work and what comes next. Nobody types that: it is looked up from the cards, the sessions and git.

| Key | What it does |
|---|---|
| `j` `k`, Enter, Backspace | up and down, open, one step back |
| Tab | on a card from Yes and No to the parts of the page, one after the other. In the list it opens and closes a section that has more than five |
| `C-a` | on an open card: the buttons Send, Yes and No show their keys, Enter, `y` and `n`, and glow, for the next key. Press it as often as the screen says: ph may need it twice |
| `C-a` and then `y` or `n` | send yes or no, with all comments. On one of several questions they mark it |
| Enter on a line, `C` | a comment on that line, or on the whole card |
| `C-a` and then Enter | send the comments and what is marked, without a yes or no |
| `f` `w` `m` `s` | the row at the foot, on every screen but an open card, where the letters are the reader's and Backspace leads back: the Floor, the accepted work, a map of the sessions, if a plugin of ph brings one, and how fast they are now, if [phantom-metrics](https://github.com/axsaucedo/phantom-metrics) is there: after its `make install`, or in a folder beside this one. The floor works without both |
| `?` | all keys of the screen that is open |
| `v` | lines in place of cards |
| `q` | close the floor. In ph it goes back to the phantom |

## With ph

ph brings a floor along, and it stands beside the phantom from the start. You need no clone for that. To have the one of this folder there, which may be newer, commit what you changed here and type this in the folder of ph's repository:

```sh
F=/path/to/phantom-floor
make upgrade FLOOR_FROM=$F FLOOR_AT=$(git -C $F rev-parse HEAD)    # ph with this floor, and ph starts anew
make -C $F plugin    # the command ph work, for the accepted work: a copy, so again after each change
```

`C-l` or a click goes over to the floor, and `q` goes back to the phantom. For a first card, tell the phantom: "Put up a card when something needs me." It does so with `bin/board add`, as [docs/cards.md](docs/cards.md) says. The cards are files in `~/.ph/phantom/floor`, and the accepted work is a page for each piece in `~/.ph/phantom/work`, with the order of all in its `priority.md`, if there is one.

The settings of ph, `C-a S`, put the page of the phantom's tasks back in place of the floor (`panel`), and `rm -r ~/.ph/plugins/work` takes the command `ph work` away. The cards stay.

## What is missing

- `ph plugins add` cannot fetch it. It comes with ph, or from a clone as above.
- Questions of Codex and Copilot do not reach the floor as cards yet, those of Claude Code do.
- A program that runs as you can change the cards. A yes that is only in a file is therefore not sent: it wants your key again.

## How it is checked

`make quick` plays the board without a terminal, in under 5 seconds once it is built, and is for after each change. It finds about half of all faults, so the whole run decides a merge. `make test` plays the floor with real keys in terminals of its own, and in a `ph` of its own, so `ph` has to be installed. It never reaches the one that you use. `make test-all` plays that, the shader of a checkout of ph beside this project (or `PH_SOURCE=FOLDER`), and says how many passed. The fast checks go first, and the others do not begin where those are red. `make lint` is clippy, ruff and shellcheck without a warning, and `make speed` measures the time from a key to the finished picture. Why it is as it is: [adrs](adrs/README.md).

Apache-2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE).

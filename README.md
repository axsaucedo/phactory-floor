# phactory-floor

One place in the terminal where you read, comment on, answer and allow what your coding agents bring you. It stands beside the phantom in [phactory](https://github.com/axsaucedo/phactory) (the command `ph`), and is called the Phactory Floor there.

![Cards in a list. One opens with a summary and a picture, gets a comment and a yes, both are sent, and then the accepted work is shown](docs/film.webp)

```sh
git clone https://github.com/axsaucedo/phactory-floor && cd phactory-floor
make setup    # once: fetches our Markdown reader, its two engines and the crates
make try      # the floor with made-up cards. Nothing is sent anywhere
```

You need [Rust](https://rustup.rs), `git`, Python 3 and a Mac with [Ghostty](https://ghostty.org), because all text is drawn as pictures. Another terminal that shows pictures may work, and nobody has tried one. Linux does not work, since the text is drawn with the fonts of macOS.

## What it does

- **A card is a question with a yes and a no,** and both say what happens then. First comes a summary that is enough to decide, then the pages behind it: Markdown, pictures, tables and diagrams.
- **You comment on any line,** as in a review, and send it all at once.
- **A permission that a coding agent asks for is a card too.** It says in words what the command does, and your key on the card answers it. Only that key does.
- **The accepted work is one key away.** `w` shows what waits for you, what stands still, what is at work and what comes next.

| Key | What it does |
|---|---|
| `j` `k`, Enter, Backspace | up and down, open, one step back |
| Tab | the next thing on the card or the next part of the page. In the list it opens and closes a section |
| `y` `n` | pick the yes or the no |
| Enter on a line, `C` | a comment on that line, or on the whole card |
| `o` `O` | send and go back to the list, or send and open the next card |
| `f` `w` `m` `s` | the row at the foot, on every screen: the Floor, the accepted work, a map of the sessions, and how fast they are now, if [phactory-metrics](https://github.com/axsaucedo/phactory-metrics) is in a folder beside this one. The map and the metrics show the row with a [phantom-engine](https://github.com/axsaucedo/phantom-engine) of 28 December 2026 or later |
| `?` | all keys of the screen that is open |
| `v` | lines in place of cards |

## With ph

```sh
make build
ph phantom panel=$PWD/bin/board    # the floor stands beside the phantom
make plugin                        # the command ph work
```

The phantom, or a session that it names, puts up the cards with `bin/board add`. [How to write one](docs/for-the-phantom.md). The cards are files in `~/.ph/phantom/board`, and the accepted work is a page for each piece in `~/.ph/phantom/work`.

## What is missing

- It is not a plugin that ph can add by itself yet.
- Questions of Codex and Copilot do not reach the floor as cards yet, those of Claude Code do.
- A program that runs as you can change the cards. A yes that is only in a file is therefore not sent: it wants your key again.

## How it is checked

`make test` plays the floor with real keys in terminals of its own, and in a `ph` of its own, so `ph` has to be installed. It never reaches the one that you use. `make lint` is clippy without a warning, and `make speed` measures the time from a key to the finished picture. Why it is as it is: [adrs](adrs/README.md).

Apache-2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE).

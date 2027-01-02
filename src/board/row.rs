//! The row of keys at the foot. It is the same on every screen of the Floor but an open card, in the same place and order, and each key
//! leads to its screen from every other one. A program that has our pane for a while gets the row ready made, shows it as it is in its last row,
//! and ends with 10 and the place of the key that was pressed: the 2D engine does that for all that run in it.
use super::*;

/// All there can be, in their order. A new screen is one line here and one in `go_to`.
const SCREENS: [(&str, &str); 5] = [("f", "Floor"), ("w", "Work"), ("m", "Map"), ("s", "Metrics"), ("?", "Keys")];
/// An exit code from here on is a key of the row.
const PRESSED: i32 = 10;

/// What the row says, and of each key the columns it stands in, from and up to.
pub(super) struct Row {
    pub text: String,
    pub keys: Vec<(&'static str, usize, usize)>,
}

impl App {
    /// The screen that is open. A card belongs to the list that it is in.
    pub(super) fn here(&self) -> &'static str {
        if self.helping { "?" } else if self.at_work { "w" } else { "f" }
    }

    pub(super) fn row(&self, here: &str) -> Row {
        let there = |k: &str| match k {
            // On a card the letters are the reader's: w goes to the next word. Backspace leads to the list, which has them all.
            "f" | "w" | "m" | "s" if self.entry && !self.helping => false,
            "m" => self.graph.is_some(),
            "s" => self.metrics.is_some(),
            _ => true,
        };
        let all: Vec<_> = SCREENS.into_iter().filter(|s| there(s.0)).collect();
        // In a narrow pane the space between them goes first, and then the words of those that are not open.
        let wide = |gap: usize| all.iter().map(|s| s.0.len() + s.1.len() + 3 + gap).sum::<usize>() + "\u{232b} back".chars().count();
        let gap = (0..=2).rev().find(|g| wide(*g) + 4 <= self.size.cols);
        let ink = |c: Rgb| format!("\x1b[38;2;{};{};{}m", c.0, c.1, c.2);
        let (lit, key, word) = (ink((20, 14, 36)), ink(self.theme.lead[1]), ink(SOFT));
        let ground = format!("\x1b[48;2;{};{};{}m", self.theme.lead[0].0, self.theme.lead[0].1, self.theme.lead[0].2);
        let mut at = self.left + 1;
        let mut row = Row { text: format!("\x1b[0m{}", " ".repeat(at)), keys: Vec::new() };
        for (k, name) in all {
            let from = at;
            let words = if gap.is_some() || k == here { format!(" {name}") } else { String::new() };
            row.text += &if k == here { format!("{ground}{lit} {k}{words} \x1b[0m") } else { format!(" {key}{k}{word}{words} \x1b[0m") };
            at += 2 + k.len() + words.len();
            row.keys.push((k, from, at));
            row.text += &" ".repeat(gap.unwrap_or(0));
            at += gap.unwrap_or(0);
        }
        if gap.is_some() {
            row.keys.push(("\x7f", at, at + 7));
            row.text += &format!(" {key}\u{232b}{word} back\x1b[0m");
        }
        row
    }

    /// A key of the row, when no word is being typed and nothing half done waits for a letter. True if it was one.
    pub(super) fn row_key(&mut self, k: &str) -> bool {
        if !self.row(self.here()).keys.iter().any(|r| r.0 == k) || k == "\x7f" {
            return false;
        }
        if self.entry && self.open.as_ref().is_some_and(|o| o.leads().is_some() || o.foot().contains(" NORMAL")) {
            return false;
        }
        self.go_to(k.to_string());
        true
    }

    /// To that screen, whatever is open now.
    pub(super) fn go_to(&mut self, mut k: String) {
        loop {
            self.says.clear();
            // The page of keys leads back to where it was asked for.
            let from = std::mem::take(&mut self.asked_from);
            let (command, failed) = match k.as_str() {
                "m" => (self.graph.clone(), "the graph did not start"),
                "s" => (self.metrics.clone(), "the metrics did not start"),
                "?" => {
                    self.asked_from = from;
                    return self.help(true);
                }
                "w" | "f" => {
                    self.help(false);
                    if self.entry {
                        self.back();
                        self.trans = None;
                    }
                    if self.at_work != (k == "w") {
                        self.show_work(k == "w");
                    }
                    return;
                }
                _ => return,
            };
            self.help(false);
            match self.lend(command, &k, failed) {
                Some(next) if next != k => {
                    self.asked_from = k;
                    k = next;
                }
                _ => return,
            }
        }
    }

    /// Another program in our place, until it ends. It gets the row, and what it gives back is the key that was pressed there.
    fn lend(&mut self, command: Option<String>, here: &str, failed: &str) -> Option<String> {
        let row = self.row(here);
        let quote = |s: &str| format!("'{}'", s.replace('\'', "'\\''"));
        let keys: Vec<_> = row.keys.iter().filter(|k| k.0 != "\x7f").collect();
        let list = keys.iter().map(|k| format!("[{},{},{},{}]", json::quote(k.0), k.1, k.2 - 1, k.0 == here)).collect::<Vec<_>>().join(",");
        // Nothing of ours is drawn until it ends, and then the board's own words come back with its screen.
        self.tell(format!("{}{} in place of the screen, and backspace leads back\n", self.program(), if here == "m" { "the map is shown," } else { "the metrics are shown," }));
        self.tty.write(END);
        let done = self.tty.lend(&format!("export FLOOR_ROW={} FLOOR_KEYS={}; {}", quote(&row.text), quote(&format!("[{list}]")), command.unwrap_or_default()));
        self.tty.write(BEGIN);
        // The window may have another size by now, and nothing of ours is on it.
        RESIZED.store(true, Relaxed);
        let code = done.ok().and_then(|d| d.code()).unwrap_or(1);
        if code != 0 && code < PRESSED {
            self.says = failed.into();
        }
        usize::try_from(code - PRESSED).ok().and_then(|i| keys.get(i)).map(|k| k.0.to_string())
    }

    /// All keys of the screen that is open, in place of it. Any key leads back.
    pub(super) fn help(&mut self, on: bool) {
        if self.helping != on {
            self.helping = on;
            RESIZED.store(true, Relaxed);
        }
    }

    pub(super) fn help_page(&self) -> String {
        let here = match self.asked_from.as_str() {
            "m" => "On the map",
            "s" => "In the metrics",
            _ if self.entry => "On a card",
            _ if self.at_work => "In the Work",
            _ => "On the Floor",
        };
        let all: &[(&str, &str)] = if self.asked_from == "m" {
            &[("arrows", "from session to session"), ("enter", "open, and to its tab"), ("n  N", "the next that waits, and the one before"), ("backspace", "one step back")]
        } else if self.asked_from == "s" {
            &[("1 2 3 4", "now, day, week, month"), ("t", "the target"), ("left right", "earlier, later"), ("enter", "who waits for you, and there"), ("backspace", "one step back")]
        } else if self.entry {
            &[("C-a C-a", "the buttons show their keys, and the next key answers:"), ("  y  n", "send yes, send no, with your comments"), ("  enter", "send the comments, and what is marked"), ("enter", "write a comment here"), ("C", "a comment on the whole card"), ("l  e", "the cursor, to go over words"), ("v", "mark words with the keys"), ("/", "search"), ("arrows", "each of several questions, C-a C-a y and n mark it"), ("tab", "yes and no, and the parts"), ("up  down", "the links"), ("a", "all of a long command, or in short"), ("t", "to the tab of its session")]
        } else if self.at_work {
            &[("j  k", "down, up"), ("enter", "open: its words, cards and checks"), ("tab", "the next workstream, and all"), ("q", "back to the Floor")]
        } else {
            &[("j  k", "down, up"), ("enter", "open, and there answer it"), ("tab", "all that is in progress, or five"), ("v", "cards or lines"), ("p", "the chart at the top, large or small"), ("t", "to the tab of its session"), ("q", if self.beside { "to the phantom" } else { "close" })]
        };
        let (lead, soft) = (self.theme.lead[1], SOFT);
        let c_a = super::asks::keys;
        let line = |y: usize, k: &str, what: &str| { let (k, what): (String, String) = (c_a(k), c_a(what)); format!("\x1b[{};{}H\x1b[38;2;{};{};{}m{k:<11}\x1b[38;2;{};{};{}m{what}\x1b[0m", self.pace.rows + y, self.left + 4, lead.0, lead.1, lead.2, soft.0, soft.1, soft.2) };
        let mut out = format!("\x1b[{};{}H\x1b[38;2;255;255;255m{here}\x1b[0m", self.pace.rows + 2, self.left + 4);
        for (i, (k, what)) in all.iter().enumerate().take(self.size.rows.saturating_sub(5)) {
            out += &line(4 + i, k, what);
        }
        out + &line(self.size.rows, "any key", "leads back")
    }
}

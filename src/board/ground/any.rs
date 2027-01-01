//! Way A: made-up sequences of what a person and the sessions do, and after each step what must hold whatever was done. A sequence comes from a seed
//! that is printed. A red one is cut down to the shortest that is still red by the same rule, and printed as what was done.
//!
//! `cargo test ground::any`. ANY_SEED=7 plays one of them, ANY_FROM and ANY_RUNS others than the first 40, ANY_STEPS longer ones.
//!
//! The rules, each from what somebody would lose or be told wrongly:
//! - words: what was typed is on its card, once, and in its file, until it is sent or taken back with two Escapes. Also after a new start.
//!   Not here: that words on the question of a session are in a file, and that they went out only once.
//! - place: a comment stands on the words where it was made, and stays there. When its card changes it gets the line where they stand now, and if they
//!   are gone the one it had, at most the last of its part. Where it was made is what the board says at the first look.
//! - unasked: nothing goes out without C-a and a letter, or Enter or a click on a button.
//! - answer: what was pressed goes out, once, for the card that is open, with its own yes or no, with all of its comments and with nobody else's.
//! - doubt: what ph loses, delays or doubts arrives once in the end, and until then its card says so. Not here: the question of a session.
//! - kept: what is marked stays marked, and what ph refuses waits again with its words.
//! - order: what waits stands in the order that the phantom gave.
//! - calm: what the sessions do, and another size, takes nobody from their card or their half written comment, and moves no mark.
//! - falls: nothing falls over.
use super::*;
use std::panic::{AssertUnwindSafe, catch_unwind};

/// What can be done. A word is a number, so that it stays the same while a sequence is cut down.
#[derive(Clone, Debug)]
enum Do {
    Key(&'static str),
    Enter,
    /// One Escape, for whoever types.
    Escape,
    /// A comment, on all of the card or where one is, and whether Enter ends it.
    Comment { whole: bool, word: usize, ends: bool },
    /// Letters right behind each other, wherever they go.
    Types(usize),
    /// C-a and this key.
    Answer(&'static str),
    /// The same, while ph is silent (0), loses it (1), has it late (2, and 3 where nobody presses once more) or has seen no key (4). From 5 on it is lost,
    /// and before the next try comes a comment (5), a change of the card (6), a new start (7) or the other answer (8).
    Falters(usize, &'static str),
    /// In hundredths of the window.
    Click(usize, usize),
    Wheel(u32),
    Size(usize, usize),
    /// A card comes: of which kind, and whether it goes to the first place.
    Comes(usize, bool),
    /// The one of that number is asked anew, is over, or goes to the first or the last place.
    Changes(usize),
    Ends(usize),
    Moves(usize, bool),
    /// A session asks something, or goes on without an answer.
    Asks,
    GoesOn,
    /// Whether ph takes answers from here on.
    Takes(bool),
    NewStart,
}

/// All keys that are pressed one by one. The reader's r runs a block of the page and Vim's ! a command, so neither is here, nor : with its commands.
const KEYS: [&str; 34] = [
    "j", "k", "\x1b[A", "\x1b[B", "\x1b[C", "\x1b[D", "\t", "\t", "\x1b[Z", "g", "G", "\x04", "\x15", "\x1b[6~", "\x1b[5~", "\x7f", "\x7f", "\x7f", "v", "p", "w", "f", "y", "n", "o", "O", "?", "q", "h", "l", "t", "a", "\x1b", "e",
];
const NAMES: [&str; 14] = ["amber", "birch", "cedar", "dune", "ember", "fern", "grove", "heath", "iris", "jade", "kelp", "lotus", "moss", "nettle"];
const TAKEN: &str = "{\"ok\":true,\"text\":\"\"}";
const REFUSED: &str = "{\"ok\":false,\"err\":\"a half written line is in that tab\"}";

struct Dice(u64);
impl Dice {
    fn of(&mut self, n: usize) -> usize {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        (self.0.wrapping_mul(0x2545_f491_4f6c_dd1d) >> 33) as usize % n
    }
}

/// Six letters that are no word of a card. Some of them are keys of the board: f, w, t, n and o.
fn word(n: usize) -> String {
    let two = |i: usize| format!("{}{}", &"bdfmnstw"[i / 5 % 8..][..1], &"aeiou"[i % 5..][..1]);
    two(n) + &two(n / 40 * 7 + 3) + &two(n * 13 + 5)
}

fn made_up(seed: u64, steps: usize) -> Vec<Do> {
    let mut d = Dice(seed.wrapping_mul(0x9e37_79b9_7f4a_7c15) | 1);
    let sizes = [(100, 55), (60, 30), (44, 20), (140, 40), (80, 14)];
    let mut all: Vec<Do> = (0..steps)
        .map(|word| match d.of(100) {
            0..30 => Do::Key(KEYS[d.of(KEYS.len())]),
            30..42 => Do::Enter,
            42..45 => Do::Escape,
            45..59 => Do::Comment { whole: d.of(3) == 0, word, ends: d.of(4) > 0 },
            59..64 => Do::Types(word),
            64..76 => Do::Answer(["y", "n", "\r"][d.of(3)]),
            76..79 => Do::Click(d.of(100), d.of(100)),
            79..81 => Do::Wheel(64 + d.of(2) as u32),
            81..83 => {
                let s = sizes[d.of(sizes.len())];
                Do::Size(s.0, s.1)
            }
            83..87 => Do::Comes(d.of(4), d.of(2) == 0),
            87..89 => Do::Changes(d.of(9)),
            89..91 => Do::Ends(d.of(9)),
            91..93 => Do::Moves(d.of(9), d.of(2) == 0),
            93..95 => Do::Asks,
            95 => Do::GoesOn,
            96..98 => Do::Takes(d.of(2) == 0),
            _ => Do::NewStart,
        })
        .collect();
    // By dice of its own, so that all else in a sequence is as it was without this.
    let mut ph = Dice(seed.wrapping_mul(0x2545_f491_4f6c_dd1d) | 1);
    for a in &mut all {
        if let Do::Answer(k) = *a
            && ph.of(3) == 0
        {
            *a = Do::Falters(ph.of(9), k);
        }
    }
    all
}

#[derive(Default, Clone)]
struct Card {
    id: String,
    title: String,
    yes: String,
    no: String,
    /// The things that it asks for, what is marked, and whether that has gone out.
    each: Vec<(String, Option<bool>, bool)>,
    /// Its answer is entered in a session.
    enters: bool,
    /// It is the question of a session, and this is the text that ph gave.
    asks: Option<String>,
    /// It has not had its yes or no. And it stands among what waits, which a comment alone ends too.
    open: bool,
    waits: bool,
    /// A yes or no that ph did not take.
    kept: Option<bool>,
    over: bool,
}

#[derive(PartialEq, Clone, Copy)]
enum Is {
    Here,
    Sent,
    Gone,
}

struct Word {
    word: String,
    card: String,
    is: Is,
    /// The part of the card and the words of it that it stands on. Both are empty for all of the card.
    place: Option<(String, String)>,
    /// The line that it was on last, or 0 before it was seen on one.
    line: usize,
    /// So often the phantom has it as words that may be anybody's.
    unproved: usize,
}

/// The line of a comment whose words are gone from the page: the one it had, and at most the last of its part.
fn line_without_words(old: usize, page: &str) -> usize {
    old.min(page.lines().count())
}

/// What somebody wants with an Enter or an answer.
#[derive(Clone, Copy)]
enum Want {
    Nothing,
    All(bool),
    One(usize, bool),
    Send,
}

/// Where somebody is, by what they see.
#[derive(Clone, Debug)]
struct Where {
    screen: &'static str,
    id: String,
    typing: bool,
}

struct World {
    g: Ground,
    cards: Vec<Card>,
    /// The order of the phantom, without the questions of sessions.
    order: Vec<String>,
    words: Vec<Word>,
    /// The words of the comment that is open now, and that the last thing was an Escape in it.
    typed: Vec<usize>,
    escaped: bool,
    /// The last key may have begun a command of the reader, as f does, which wants one more.
    half: bool,
    /// Whether the last click was on a button that answers.
    button: bool,
    takes: bool,
    asked: usize,
    /// How much has gone out so far.
    out: (usize, usize),
    /// How many of each kind there were, so that nobody takes a run in which nothing happened for a good one.
    did: HashMap<&'static str, usize>,
}

type Red = Result<(), String>;

fn unb64(s: &str) -> String {
    let v: Vec<u32> = s.bytes().filter_map(|c| b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/".iter().position(|b| *b == c)).map(|i| i as u32).collect();
    let three = |c: &[u32]| (0..4).fold(0u32, |n, i| (n << 6) | c.get(i).copied().unwrap_or(0)).to_be_bytes()[1..c.len()].to_vec();
    String::from_utf8_lossy(&v.chunks(4).flat_map(three).collect::<Vec<u8>>()).into_owned()
}

fn cards_dir() -> PathBuf {
    place_of_ours().at.join("p/board")
}

fn store(args: &[&str], text: &str) {
    store_run(&store_py(), &cards_dir(), args, text).unwrap_or_else(|e| panic!("the check itself: {args:?}: {e}"));
}

fn asks_file(text: &str) {
    std::fs::write(place_of_ours().at.join("asks.json"), text).unwrap();
    place_of_ours().ph.lock().unwrap().looks();
}

impl Card {
    /// A card as the phantom puts it up: 0 a decision, 1 a permission, 2 one that is entered in a session, 3 one for several things. N is how often it
    /// has been asked before, and each time one more line stands above the others.
    fn put(name: &str, kind: usize, n: usize, place: &[&str]) -> Card {
        let time = if n > 0 { format!(" at try {n}") } else { String::new() };
        let each = if kind == 3 { ["hook", "wire", "bulb"].iter().map(|w| (format!("The {w} of {name}. It is new."), None, false)).collect() } else { Vec::new() };
        let c = Card { id: name.into(), title: format!("May the {name} lamp move?"), yes: format!("the {name} lamp moves{time}"), no: format!("the {name} lamp stays{time}"), each, open: true, waits: true, enters: kind == 2, ..Card::default() };
        let rows = |what: &str, n: usize| (1..=n).map(|i| format!("Row {i} of the {name} {what} is about jar {i} on its shelf.")).collect::<Vec<_>>().join("\n\n");
        let summary = (1..=n).rev().map(|i| format!("Try {i} of the {name} lamp has one more reason.\n\n")).collect::<String>() + &rows("lamp", 4 + kind * 2);
        let mut args = vec!["add", name, "--project", "shop", "--title", &c.title, "--summary", &summary, "--guess", "60", "--kind"];
        if kind == 1 || kind == 2 { args.extend(["permission", "--blocks"]) } else { args.push("decision") }
        if c.enters { args.extend(["--enter", "shop", &c.yes, &c.no]) } else { args.extend(["--yes", &c.yes, "--no", &c.no]) }
        c.each.iter().for_each(|e| args.extend(["--ask", e.0.as_str()]));
        args.extend(place);
        store(&args, &if kind % 2 == 0 { rows("note", 3) } else { String::new() });
        c
    }
    fn marks(&self) -> bool {
        self.kept.is_some() || self.each.iter().any(|e| e.1.is_some() && !e.2)
    }
}

impl World {
    fn new() -> World {
        let mut cards = Vec::<Card>::new();
        let g = Ground::new(100, 55, || cards = [0, 3, 1].into_iter().zip(NAMES).map(|(kind, name)| Card::put(name, kind, 0, &["--place", "99"])).collect());
        let order = cards.iter().map(|c| c.id.clone()).collect();
        World { g, cards, order, words: Vec::new(), typed: Vec::new(), escaped: false, half: false, button: false, takes: true, asked: 0, out: (0, 0), did: HashMap::new() }
    }

    fn at(&self) -> Where {
        let a = &self.g.a;
        let screen = if a.helping { "keys" } else if a.entry { "card" } else if a.at_work { "work" } else { "list" };
        let open = a.open.as_ref().filter(|_| a.entry);
        let id = open.map_or_else(|| a.entries.get(a.sel).map_or(String::new(), |e| e.id.clone()), |o| o.id.clone());
        Where { screen, id, typing: open.is_some_and(|o| o.foot().contains(" COMMENT")) }
    }
    /// Letters are the reader's or half a command: with something marked, or in the middle of a search.
    fn busy(&self) -> bool {
        self.g.a.open.as_ref().is_some_and(|o| o.leads().is_some())
    }
    fn card(&self, id: &str) -> Option<usize> {
        self.cards.iter().position(|c| c.id == id)
    }
    /// The words on a card that are not sent.
    fn unsent(&self, id: &str) -> Vec<usize> {
        (0..self.words.len()).filter(|i| self.words[*i].card == id && self.words[*i].is == Is::Here).collect()
    }

    fn step(&mut self, d: &Do) -> Red {
        let was = self.at();
        let escaped = std::mem::take(&mut self.escaped);
        let mut want = Want::Nothing;
        // What the sessions do, or the window: nobody pressed a key.
        let mut from_outside = false;
        match d {
            Do::Key(k) if !was.typing => self.half = matches!(*k, "f" | "g" | "t" | "y"),
            Do::Types(_) => self.half = !was.typing,
            Do::Enter | Do::Escape | Do::Comment { .. } => self.half = false,
            _ => {}
        }
        match d {
            Do::Key(_) if was.typing => return Ok(()),
            Do::Key(k) => self.g.key(k),
            Do::Enter => want = self.enter(),
            Do::Escape if !was.typing => return Ok(()),
            Do::Escape => {
                self.g.key("\x1b");
                if self.at().typing {
                    self.escaped = true;
                } else if escaped || self.typed.is_empty() {
                    std::mem::take(&mut self.typed).into_iter().for_each(|w| self.words[w].is = Is::Gone);
                } else {
                    return Err("words: one Escape alone threw away what was typed".into());
                }
            }
            Do::Comment { .. } if was.screen != "card" => return Ok(()),
            Do::Comment { whole, word, ends } => {
                if !was.typing && *whole {
                    let busy = self.busy();
                    self.g.key("C");
                    if !self.at().typing && !busy {
                        return Err("words: C opens no comment on an open card".into());
                    }
                } else if !was.typing {
                    want = self.enter();
                }
                if self.at().typing {
                    self.types(*word);
                    if *ends {
                        self.g.key("\r");
                    }
                }
            }
            Do::Types(w) => self.types(*w),
            Do::Answer(k) => want = self.answer(&was, k)?,
            Do::Falters(how, k) => want = self.falters(d, &was, *how, k)?,
            Do::Click(x, y) => {
                let s = self.g.a.tty.size;
                // Into a comment that is typed it would put the next words between the letters of others. There it goes to the way back.
                let (x, y) = if was.typing { (1, 0) } else { (x * s.cols / 100, y * s.rows / 100) };
                let (x, y) = ((x * s.cell.0 + 4) as f64, (y * s.cell.1 + 9) as f64);
                self.button = self.button(x, y);
                self.g.comes(In::Mouse(0, x, y, true));
                self.g.comes(In::Mouse(0, x, y, false));
            }
            Do::Wheel(b) => self.g.comes(In::Mouse(*b, 300.0, 400.0, true)),
            _ => from_outside = self.outside(d),
        }
        // The board looks once a second, and what goes out needs a moment.
        self.g.rest(1500);
        self.went_out(d, &was, want)?;
        let now = self.at();
        if !now.typing {
            self.typed.clear();
        }
        // A row that stands behind "and 3 more" now cannot keep the mark.
        let shown = was.screen == "card" || was.screen == "list" && self.g.a.entries.iter().position(|e| e.id == was.id).is_some_and(|i| !self.g.a.hidden(i));
        if from_outside && (was.screen != now.screen || shown && (&was.id, was.typing) != (&now.id, now.typing)) {
            return Err(format!("calm: from {was:?} to {now:?} without a key, by {d:?}"));
        }
        self.holds()
    }

    /// Whether a button that answers is drawn here: Yes, No and Send in the head, Yes and No on each card of the list, a yes and a no for each of several things, and the keys at the foot.
    fn button(&self, x: f64, y: f64) -> bool {
        let (a, high) = (&self.g.a, self.g.a.size.cell.1 as f64);
        let at = |id: &u32, row: usize| a.seen.get(id).into_iter().flat_map(|s| &s.0).any(|(top, left, what)| {
            let head = (!a.entry || row < HEAD as usize) && ["\"Yes\"", "\"No\"", "\"Send\""].iter().any(|w| what.ends_with(w));
            let one = ["\"yes\"", "\"no\""].iter().any(|w| what.ends_with(w));
            (head || one) && (y - row as f64 * high - top - 12.0).abs() < if a.entry { 40.0 } else { 70.0 } && (left - 50.0..left + 100.0).contains(&x)
        });
        y >= (a.size.rows - 1) as f64 * high || a.last.iter().enumerate().any(|(row, r)| at(&r.0, row))
    }

    fn types(&mut self, n: usize) {
        let (at, word) = (self.at(), word(n));
        self.g.types(&format!(" {word} "));
        if at.typing {
            *self.did.entry("words").or_default() += 1;
            self.typed.push(self.words.len());
            self.words.push(Word { word, card: at.id, is: Is::Here, place: None, line: 0, unproved: 0 });
        }
    }

    /// Enter: on a button that Tab or an arrow has chosen it is an answer.
    fn enter(&mut self) -> Want {
        let (was, at) = (self.at(), self.g.a.at);
        let on = was.screen == "card" && !was.typing && !self.busy();
        self.g.key("\r");
        match at {
            At::Yes | At::No if on => Want::All(at == At::Yes),
            At::Each(i, yes) if on => Want::One(i, yes),
            At::Send if on => Want::Send,
            _ => Want::Nothing,
        }
    }

    fn answer(&mut self, was: &Where, k: &str) -> Result<Want, String> {
        let (at, busy) = (self.g.a.at, self.busy());
        self.g.key("\x01");
        let lit = self.g.a.lit.is_some();
        let can = self.card(&was.id).is_some_and(|i| self.cards[i].open || self.cards[i].marks()) || !self.unsent(&was.id).is_empty();
        if was.screen == "card" && !was.typing && !busy && can && !lit {
            return Err(format!("answer: C-a does nothing on {}, which can be answered", was.id));
        }
        // An older ph hands over the key behind a C-a that does nothing. This one keeps both, and it does so from the first card on.
        if !lit && k == "\r" && !asks::one() {
            return Ok(self.enter());
        }
        self.g.key(k);
        Ok(match (lit, k, at) {
            (false, ..) => Want::Nothing,
            (_, "\r", _) => Want::Send,
            (_, _, At::Each(i, _)) => Want::One(i, k == "y"),
            _ => Want::All(k == "y"),
        })
    }

    /// One of the cards of the phantom that are not over.
    fn one_of(&self, n: usize) -> Option<usize> {
        let all: Vec<usize> = (0..self.cards.len()).filter(|i| self.cards[*i].asks.is_none() && !self.cards[*i].over).collect();
        (!all.is_empty()).then(|| all[n % all.len()])
    }

    /// What comes from others. False if nothing came, or if it takes somebody away with good reason.
    fn outside(&mut self, d: &Do) -> bool {
        match d {
            Do::Size(c, r) => self.g.resize(*c, *r),
            Do::Comes(kind, first) => {
                let Some(name) = NAMES.iter().find(|n| self.card(n).is_none()) else { return false };
                let c = Card::put(name, *kind, 0, &["--place", if *first { "1" } else { "99" }]);
                self.order.insert(if *first { 0 } else { self.order.len() }, c.id.clone());
                self.cards.push(c);
            }
            Do::Changes(n) => {
                let Some(i) = self.one_of(*n) else { return false };
                let old = self.cards[i].clone();
                let n = old.yes.rsplit_once(" at try ").and_then(|n| n.1.parse().ok()).unwrap_or(0) + 1;
                let kind = if old.enters { 2 } else if old.each.is_empty() { 0 } else { 3 };
                self.cards[i] = Card::put(&old.id, kind, n, if old.waits { &[] } else { &["--place", "99"] });
                if !old.waits {
                    self.order.push(old.id);
                }
            }
            Do::Ends(n) => {
                let Some(i) = self.one_of(*n) else { return false };
                let id = self.cards[i].id.clone();
                // The phantom ends no card with something unsent on it: that is its rule, and store.py does not hold it.
                if self.cards[i].marks() || !self.unsent(&id).is_empty() {
                    return false;
                }
                store(&["end", &id, "it is settled"], "");
                let c = &mut self.cards[i];
                (c.over, c.open, c.waits) = (true, false, false);
                self.order.retain(|o| *o != id);
            }
            Do::Moves(..) if self.order.is_empty() => return false,
            Do::Moves(n, first) => {
                let id = self.order.remove(n % self.order.len());
                store(&["top", &id, if *first { "1" } else { "99" }], "");
                self.order.insert(if *first { 0 } else { self.order.len() }, id);
            }
            Do::Asks => {
                if self.cards.iter().any(|c| c.asks.is_some() && !c.over) {
                    return false;
                }
                self.asked += 1;
                let (n, pane) = (self.asked, format!("s{}", self.asked));
                let text = format!("Bash\nfolder: /shop\n\ttouch jar{n}");
                asks_file(&format!("[{{\"code\":\"k{n}\",\"pane\":\"{pane}\",\"name\":\"the shop\",\"about\":\"A jar\",\"folder\":\"/shop\",\"asks\":\"touch jar{n}\",\"text\":{},\"since\":{}}}]", json::quote(&text), 1000 + n));
                self.g.rest(1500);
                // Its ID is the board's own. While somebody types it is not there yet, so then nobody knows it here.
                match self.g.a.entries.iter().find(|e| e.ask && e.go == pane) {
                    Some(e) => self.cards.push(Card { id: e.id.clone(), title: e.title.clone(), asks: Some(text), open: true, ..Card::default() }),
                    None => asks_file("[]"),
                }
            }
            Do::GoesOn => {
                asks_file("[]");
                self.cards.iter_mut().filter(|c| c.asks.is_some()).for_each(|c| (c.over, c.open, c.kept) = (true, false, None));
            }
            Do::Takes(yes) => {
                self.takes = *yes;
                self.g.ph_says(if *yes { TAKEN } else { REFUSED });
            }
            // What was written on the question of a session is on it again after a start. One that is over has no row then until it is asked again.
            Do::NewStart if self.cards.iter().any(|c| c.asks.is_some() && c.over && !self.unsent(&c.id).is_empty()) => return false,
            Do::NewStart => {
                self.g.ph_says(TAKEN);
                self.g.starts_anew();
                self.g.ph_says(if self.takes { TAKEN } else { REFUSED });
                *self.did.entry("new starts").or_default() += 1;
                // What was only marked is shown, and wants the key again.
                for c in &mut self.cards {
                    c.kept = None;
                    c.each.iter_mut().filter(|e| !e.2).for_each(|e| e.1 = None);
                }
                return false;
            }
            _ => return false,
        }
        true
    }

    /// An answer or words that ph loses, delays or doubts, and what somebody does then. What it gives back is still to be looked at.
    fn falters(&mut self, d: &Do, was: &Where, n: usize, k: &str) -> Result<Want, String> {
        let here = self.takes && was.screen == "card" && !was.typing && !self.busy();
        let Some(i) = self.card(&was.id).filter(|i| here && self.cards[*i].asks.is_none()) else { return self.answer(was, k) };
        let how = match n {
            0 => How::Silent,
            2 | 3 => How::Late,
            4 => How::NoProof,
            _ => How::Lost,
        };
        self.g.ph(how.clone(), usize::MAX);
        let want = self.answer(was, k);
        // The board asks 3 times, and what is entered in a session goes to the phantom after that.
        self.g.rest(9000);
        self.g.ph(How::Takes, usize::MAX);
        let went = |op: &str| self.g.told()[self.out.1..].iter().filter_map(|t| json::parse(t)).any(|j| j.get("op").str() == op && j.get("text").str() != "ready");
        let entered = went("enter");
        if want.is_err() || !entered && !went("floor") {
            return want;
        }
        let want = want?;
        *self.did.entry("ph falters").or_default() += 1;
        let says = |w: &World| w.g.a.entries.iter().find(|e| e.id == was.id).and_then(|e| e.mine()).unwrap_or_default();
        match how {
            How::Lost | How::Late => {
                if self.g.sent().len() != self.out.0 {
                    return Err("the check itself: ph has what it lost".into());
                }
                if !says(self).contains("may have gone out already") {
                    return Err(format!("doubt: {how:?}, and {} says {:?}. {d:?} at {was:?}", was.id, says(self)));
                }
                // An answer from before a start wants its own key now, and then it is another message. The late one would come beside it.
                if n == 3 || how == How::Late && self.early(&was.id) {
                    self.g.ph_goes_on();
                    self.g.rest(3000);
                    self.went_out(d, was, want)?;
                    return Ok(Want::Nothing);
                }
                // Until it goes out again all is as if ph had refused it.
                self.takes = false;
                let red = self.went_out(d, was, want);
                self.takes = true;
                red?;
                self.meanwhile(i, n)?;
                let left = self.cards[i].marks() || !self.unsent(&was.id).is_empty() || self.early(&was.id);
                if left && !says(self).contains("may have gone out already") {
                    return Err(format!("doubt: after {d:?} {} says {:?}", was.id, says(self)));
                }
                if left {
                    self.reopens(&was.id)?;
                    let k = if self.early(&was.id) { "y" } else { "\r" };
                    self.step(&Do::Answer(k))?;
                }
                if how == How::Late {
                    self.g.ph_goes_on();
                    if self.g.sent().len() != self.out.0 {
                        return Err(format!("doubt: the late one came beside the one that was sent again. {d:?} at {was:?}"));
                    }
                }
            }
            // Without a key nothing goes into a session, and what is picked stays.
            How::NoProof if entered => {
                self.takes = false;
                let red = self.went_out(d, was, want);
                self.takes = true;
                red?;
            }
            How::NoProof => {
                let (card, words) = (self.cards[i].clone(), self.unsent(&was.id));
                self.went_out(d, was, want)?;
                self.g.becomes("read", ph::NO_PROOF);
                self.g.rest(3000);
                // The phantom has the words, and as nobody's. The card waits again with them, and what was picked wants its key.
                for w in words {
                    self.words[w].is = Is::Here;
                    self.words[w].unproved += 1;
                }
                let mut top: Vec<&Entry> = self.g.a.entries.iter().filter(|e| e.top > 0 && !e.ask && !e.over).collect();
                top.sort_by_key(|e| e.top);
                // It has left the order of the phantom meanwhile, so where it comes back is the board's to say.
                let place = top.iter().position(|e| e.id == was.id);
                if card.waits && place.is_none() {
                    return Err(format!("order: ph has seen no key for the answer on {}, and it does not wait again", was.id));
                }
                self.order.retain(|o| *o != was.id);
                if let Some(p) = place {
                    self.order.insert(p.min(self.order.len()), was.id.clone());
                }
                self.cards[i] = Card { kept: None, waits: place.is_some(), ..card };
                self.cards[i].each.iter_mut().filter(|e| !e.2).for_each(|e| e.1 = None);
            }
            _ => self.went_out(d, was, want)?,
        }
        if how == How::NoProof && !says(self).contains("didn't arrive as yours") {
            return Err(format!("doubt: ph has seen no key, and {} says {:?}. {d:?} at {was:?}", was.id, says(self)));
        }
        Ok(Want::Nothing)
    }

    /// What comes between a lost answer on this card and the next try.
    fn meanwhile(&mut self, i: usize, n: usize) -> Red {
        let id = self.cards[i].id.clone();
        match n {
            5 => {
                self.reopens(&id)?;
                // Far from the numbers of the steps, so that no word is there twice.
                let word = 100 + self.words.len();
                self.step(&Do::Comment { whole: true, word, ends: true })
            }
            6 => {
                let all = (0..self.cards.len()).filter(|j| self.cards[*j].asks.is_none() && !self.cards[*j].over);
                let n = all.take_while(|j| *j != i).count();
                self.step(&Do::Changes(n))
            }
            7 => self.step(&Do::NewStart),
            8 => {
                self.reopens(&id)?;
                let k = if self.cards[i].kept == Some(true) { "n" } else { "y" };
                self.step(&Do::Answer(k))
            }
            _ => Ok(()),
        }
    }
    /// Whether an answer from before still wants its key. Only which key comes next goes by this.
    fn early(&self, id: &str) -> bool {
        self.g.a.entries.iter().any(|e| e.id == id && e.early().is_some())
    }

    /// Back to a card, as by a click on its ID in ph.
    fn reopens(&mut self, id: &str) -> Red {
        let short = self.g.a.entries.iter().find(|e| e.id == id).map(|e| e.short.clone()).unwrap_or_default();
        std::fs::write(cards_dir().join(".open"), short).unwrap();
        self.g.rest(1500);
        let now = self.at();
        if (now.screen, now.id.as_str()) == ("card", id) { Ok(()) } else { Err(format!("the check itself: {id} does not open again, it is {now:?}")) }
    }

    /// What has gone out by the last step, against what was wanted.
    fn went_out(&mut self, d: &Do, was: &Where, mut want: Want) -> Red {
        let (sent, told) = (self.g.sent(), self.g.told());
        let messages = |t: &str| t.split("On the Phactory Floor, ").skip(1).map(|b| b.lines().map(str::trim).collect::<Vec<_>>().join("\n")).collect::<Vec<String>>();
        // The board asks again where ph is silent, and by its ID that is the same answer.
        let mut ids = std::collections::HashSet::new();
        let first = |j: &J| j.get("id").str().is_empty() || ids.insert(format!("{} {}", j.get("op").str(), j.get("id").str()));
        let requests: Vec<J> = told[self.out.1..].iter().filter_map(|t| json::parse(t)).filter(first).collect();
        // What the phantom has now, and what the board gave to ph for it. ph can refuse that.
        let came = messages(&sent[self.out.0..]);
        let new: Vec<String> = requests.iter().filter(|j| j.get("op").str() == "floor").flat_map(|j| messages(j.get("text").str().trim_end())).collect();
        let should: &[String] = if self.takes { &new } else { &[] };
        if came != should {
            return Err(format!("answer: ph was given {new:?} for the phantom, and it has {came:?}"));
        }
        // Of what ph was told: answer or enter, yes or no, the words beside it, and the text.
        let ops: Vec<[String; 4]> = requests.iter().filter(|j| matches!(j.get("op").str(), "answer" | "enter") && j.get("text").str() != "ready").map(|j| [j.get("op").str().into(), j.get("text").str().into(), j.get("title").str().into(), unb64(j.get("data").str())]).collect();
        self.out = (sent.len(), told.len());
        let nothing = new.is_empty() && ops.is_empty();
        let said = format!("{new:?} {ops:?}");
        let mut id = was.id.clone();
        // A click beside the buttons answers and marks nothing.
        if matches!(d, Do::Click(..)) && self.button {
            // Which button was under it is the board's to say. What goes out has to be whole all the same.
            let yes = |s: &str| new.iter().any(|b| b.lines().skip(1).any(|l| l.starts_with(s))) || ops.iter().any(|o| o[1] == s.to_lowercase());
            if let Some(c) = self.cards.iter().find(|c| said.contains(&c.title)) {
                id = c.id.clone();
                want = if !c.each.is_empty() || !yes("Yes") && !yes("No") { Want::Send } else { Want::All(yes("Yes")) };
            } else if !ops.is_empty() {
                want = Want::All(yes("Yes"));
            }
            // It may have marked one of several things.
            if let (Some(i), Some(e)) = (self.card(&id), self.g.a.entries.iter().find(|e| e.id == id)) {
                self.cards[i].each.iter_mut().zip(&e.each).filter(|(e, _)| !e.2).for_each(|(e, a)| e.1 = a.said.map(|s| s.0));
            }
        }
        let Some(i) = self.card(&id) else { return if nothing { Ok(()) } else { Err(format!("unasked: {said}")) } };
        let words = self.unsent(&id);
        let c = &mut self.cards[i];
        let goes = match want {
            Want::One(n, yes) if c.open && n < c.each.len() && !c.each[n].2 => {
                c.each[n].1 = (c.each[n].1 != Some(yes)).then_some(yes);
                false
            }
            // An answer to all goes over none that was given to one thing by itself.
            Want::All(yes) if c.open && (c.each.is_empty() || c.each.iter().any(|e| e.1.is_none()) || c.each.iter().all(|e| e.1 == Some(yes))) => {
                c.each.iter_mut().filter(|e| e.1.is_none()).for_each(|e| e.1 = Some(yes));
                c.kept = c.each.is_empty().then_some(yes);
                true
            }
            Want::Send => c.marks() || !words.is_empty(),
            _ => false,
        };
        if !goes {
            return if nothing { Ok(()) } else { Err(format!("unasked: {d:?} at {was:?} sent {said}")) };
        }
        let say = c.kept;
        let marks: Vec<(String, bool)> = c.each.iter().filter(|e| !e.2).filter_map(|e| Some((e.0.clone(), e.1?))).collect();
        let wrong = |why: &str| Err(format!("answer: {why}. {d:?} on {id} at {was:?} sent {said}"));
        // An answer to a session goes to ph, and the phantom hears of it only once it is in.
        let to_ph = say.is_some() && (c.enters || c.asks.is_some());
        if to_ph {
            let yes = say == Some(true);
            let (op, text) = c.asks.as_ref().map_or(("enter", if yes { &c.yes } else { &c.no }), |t| ("answer", t));
            let its: Vec<&[String; 4]> = ops.iter().filter(|o| o[0] == op).collect();
            let [o] = its[..] else { return wrong("it did not go to ph once") };
            if o[1] != if yes { "yes" } else { "no" } {
                return wrong("a yes for a no");
            }
            if !o[3].starts_with(text.as_str()) {
                return wrong("ph got another text than the card has");
            }
            // Beside a yes to a question the words follow once it is in.
            let along = self.takes || c.enters || !yes;
            if along && words.iter().any(|w| ops.iter().map(|o| o[2].matches(&self.words[*w].word).count() + o[3].matches(&self.words[*w].word).count()).sum::<usize>() != 1) {
                return wrong("the comments did not go along with it, once");
            }
            if !self.takes {
                return if new.is_empty() { Ok(()) } else { wrong("the phantom hears of an answer that ph did not take") };
            }
        } else if !ops.is_empty() {
            return wrong("it went into a session");
        }
        *self.did.entry(if say.is_some() || !marks.is_empty() { "answers" } else { "comments sent" }).or_default() += 1;
        let asks = c.asks.is_some();
        if asks && to_ph {
            if !new.is_empty() {
                return wrong("the phantom hears of it too");
            }
        } else {
            let [b] = &new[..] else { return wrong("it did not go out once") };
            if !b.lines().next().is_some_and(|l| l.contains(&format!("\"{}\"", c.title))) {
                return wrong("it went out for another card");
            }
            let has = |s: &str| b.lines().any(|l| l.starts_with(s));
            let word = |yes: bool| if yes { "Yes" } else { "No" };
            let text = |yes: bool| if yes { &c.yes } else { &c.no };
            if let Some(yes) = say && (!has(word(yes)) || has(word(!yes)) || !b.contains(text(yes)) || b.contains(text(!yes))) {
                return wrong("another yes or no than was pressed");
            }
            if say.is_none() && marks.is_empty() && (has("Yes") || has("No")) {
                return wrong("a yes or no that nobody pressed");
            }
            // One line for all where all have the same answer, and else one for each.
            let same = marks.first().map(|m| m.1).filter(|yes| marks.len() == c.each.len() && marks.iter().all(|m| m.1 == *yes));
            let lines: Vec<String> = match same {
                Some(yes) => vec![format!("{} to all: {}", word(yes), text(yes))],
                None => marks.iter().map(|(name, yes)| format!("{}, {name}", word(*yes))).collect(),
            };
            let answers = b.lines().filter(|l| ["Yes, ", "No, ", "Yes to all", "No to all"].iter().any(|s| l.starts_with(s))).count();
            // One in place of a lost answer names that for each thing too.
            let more = if same.is_some() && b.contains(", if that one came") { marks.len() } else { 0 };
            if !c.each.is_empty() && (lines.iter().any(|l| !has(l)) || !(lines.len()..=lines.len() + more).contains(&answers)) {
                return wrong("other answers to several things than were marked");
            }
            for w in words.iter().map(|w| &self.words[*w]) {
                if b.matches(&w.word).count() != 1 {
                    return wrong("a comment did not go along, once");
                }
                if let Some((_, on)) = w.place.as_ref().filter(|p| !p.1.is_empty() && !asks) && !b.contains(&format!("on \"{on}\": ")) {
                    return wrong("a comment went out without the words that it is on");
                }
            }
        }
        if let Some(w) = self.words.iter().find(|w| (w.card != id || w.is != Is::Here) && said.contains(&w.word)) {
            return wrong(&format!("{} is of another card, or was sent or taken back before", w.word));
        }
        // What ph refused waits again, with its words and its answer.
        if !self.takes {
            *self.did.entry("refused").or_default() += 1;
            return Ok(());
        }
        words.iter().for_each(|w| self.words[*w].is = Is::Sent);
        c.each.iter_mut().filter(|e| e.1.is_some()).for_each(|e| e.2 = true);
        c.kept = None;
        c.open &= if c.each.is_empty() { say.is_none() } else { c.each.iter().any(|e| !e.2) };
        // What asks for several things waits until each has its answer.
        if c.each.iter().all(|e| e.2) || c.each.iter().all(|e| !e.2) {
            c.waits = false;
            self.order.retain(|o| *o != id);
        }
        if asks && say.is_some() {
            // ph lets go of a question that has its answer.
            c.over = true;
            asks_file("[]");
            self.g.rest(1500);
        }
        Ok(())
    }

    /// What holds after every step.
    fn holds(&mut self) -> Red {
        let (a, dir, sent, typing) = (&self.g.a, cards_dir(), self.g.sent(), self.at().typing);
        // The board takes in no list while something is selected or searched for, or in the middle of a command. That is said here by the keys, and
        // not by what the board thinks of it.
        let half = a.entry && (self.half || a.open.as_ref().is_some_and(|o| o.leads().is_some()));
        for w in &mut self.words {
            let out = sent.matches(&w.word).count() - w.unproved;
            let asks = w.card.starts_with("ask");
            match w.is {
                Is::Gone if a.entries.iter().filter(|e| e.id == w.card).flat_map(|e| e.notes.iter().chain(&e.whole)).any(|n| n.text.contains(&w.word)) => return Err(format!("words: {} was taken back, and is on {}", w.word, w.card)),
                Is::Gone => continue,
                Is::Sent if out != 1 && !asks => return Err(format!("words: {} was sent, and went out {out} times", w.word)),
                Is::Sent => continue,
                Is::Here if out != 0 => return Err(format!("words: {} went out, and is here as not sent", w.word)),
                Is::Here => {}
            }
            let e = a.entries.iter().find(|e| e.id == w.card);
            let its: Vec<&Note> = e.into_iter().flat_map(|e| e.notes.iter().chain(&e.whole)).filter(|n| n.text.contains(&w.word)).collect();
            let [n] = its[..] else { return Err(format!("words: {} is {} times on {}", w.word, its.len(), w.card)) };
            if n.sent.is_some() {
                return Err(format!("words: {} on {} is shown as sent, and is not", w.word, w.card));
            }
            if !asks {
                let file = std::fs::read_to_string(dir.join(format!("{}.answer.json", w.card))).unwrap_or_default();
                let j = json::parse(&file).unwrap_or(J::Null);
                let its: Vec<&J> = j.get("comments").arr().iter().chain(j.get("whole").arr()).filter(|c| c.get("text").str().contains(&w.word)).collect();
                if its.len() != 1 || its[0].get("sent").num().is_some() {
                    return Err(format!("words: {} on {} is not in its file once, as not sent: {file}", w.word, w.card));
                }
            }
            let place = (n.part.clone(), n.quote.clone());
            if let Some(p) = w.place.as_ref().filter(|p| **p != place) {
                return Err(format!("place: {} on {} was on {p:?} and is on {place:?}", w.word, w.card));
            }
            // The page that is open can be older than its files, while somebody types.
            let old = a.open.as_ref().is_some_and(|o| o.id == w.card && e.is_some_and(|e| o.stale(e, &a.dir)));
            if !n.part.is_empty() && !asks && !old && !typing && !half {
                let text = std::fs::read_to_string(dir.join(&n.part)).unwrap_or_default();
                let row = text.lines().nth(n.line.saturating_sub(1)).unwrap_or("");
                // The board writes the name of a part above it. A comment on that heading is on no line of the file, and has to name this part.
                let heading = e.is_some_and(|e| e.parts.iter().any(|p| p.1 == n.part && p.0 == n.quote)) && (1..=text.lines().count()).contains(&n.line);
                let q = n.quote.lines().next().unwrap_or("");
                let changed = self.cards.iter().any(|c| c.id == w.card && c.yes.contains(" at try "));
                let old = if w.line > 0 { w.line } else { n.line };
                let gone = changed && n.line == line_without_words(old, &text) && !text.lines().any(|l| l.contains(q));
                if !heading && !gone && (q.is_empty() || !row.contains(q)) {
                    return Err(format!("place: {} is on line {} of {}, {row:?}, and says that it is on {:?}", w.word, n.line, n.part, n.quote));
                }
            }
            (w.place, w.line) = (Some(place), n.line);
        }
        // While somebody types, the list waits.
        if typing {
            return Ok(());
        }
        if half {
            *self.did.entry("steps in half a command").or_default() += 1;
            return Ok(());
        }
        let mut here: Vec<&Entry> = a.entries.iter().filter(|e| e.top > 0 && !e.ask && !e.over).collect();
        here.sort_by_key(|e| e.top);
        let here: Vec<&String> = here.iter().map(|e| &e.id).collect();
        if here != self.order.iter().collect::<Vec<_>>() {
            return Err(format!("order: {here:?} waits here, and by the phantom {:?}", self.order));
        }
        for c in self.cards.iter().filter(|c| !c.over && c.asks.is_none()) {
            let Some(e) = a.entries.iter().find(|e| e.id == c.id) else { return Err(format!("order: {} is not there any more", c.id)) };
            let (is, was): (Vec<Option<bool>>, Vec<Option<bool>>) = (e.each.iter().map(|q| q.said.map(|s| s.0)).collect(), c.each.iter().map(|e| e.1).collect());
            if is != was {
                return Err(format!("kept: of the things of {} {was:?} is marked, and it shows {is:?}", c.id));
            }
            let is = e.said.filter(|s| s.1.is_none()).map(|s| s.0);
            if c.each.is_empty() && is != c.kept {
                return Err(format!("kept: {} has {:?} that ph refused, and it shows {is:?}", c.id, c.kept));
            }
        }
        if !a.entries.is_empty() && !a.entry && !a.helping && !a.at_work {
            let marks = self.g.words().lines().filter(|l| l.starts_with('>')).count();
            if marks != 1 {
                return Err(format!("calm: {marks} rows of the list have the mark"));
            }
        }
        Ok(())
    }
}

/// Plays them. What is red has the rule first, and how many steps there were until then.
fn play(all: &[Do]) -> Result<HashMap<&'static str, usize>, (String, usize)> {
    let n = Cell::new(0);
    let done = catch_unwind(AssertUnwindSafe(|| -> Result<_, String> {
        let mut w = World::new();
        for d in all {
            n.set(n.get() + 1);
            w.step(d)?;
        }
        Ok(std::mem::take(&mut w.did))
    }));
    match done {
        Ok(r) => r.map_err(|e| (e, n.get())),
        Err(p) => Err((format!("falls: {}", p.downcast_ref::<String>().cloned().or_else(|| p.downcast_ref::<&str>().map(|s| s.to_string())).unwrap_or_default()), n.get())),
    }
}

/// The rule that a red one broke.
fn rule(why: &str) -> String {
    why.split(':').next().unwrap_or("").into()
}

/// The shortest that is still red by the same rule: ever smaller pieces are left out, until the time is over. Then also whether that was enough.
fn shortest(mut all: Vec<Do>, why: &mut String, until: std::time::Instant) -> (Vec<Do>, bool) {
    // It can fall before its first step, and then nothing is left to cut.
    if all.is_empty() {
        return (all, true);
    }
    let was = rule(why);
    let mut piece = all.len().div_ceil(2);
    loop {
        let (mut from, mut less) = (0, false);
        while from < all.len() && all.len() > 1 {
            if std::time::Instant::now() >= until {
                return (all, false);
            }
            let to = (from + piece).min(all.len());
            let fewer = [&all[..from], &all[to..]].concat();
            match play(&fewer) {
                Err((e, n)) if rule(&e) == was => (all, *why, less) = (fewer[..n].to_vec(), e, true),
                _ => from = to,
            }
        }
        if piece == 1 && !less {
            return (all, true);
        }
        piece = piece.div_ceil(2);
    }
}

#[test]
fn whatever_is_done_nothing_is_lost_and_nothing_goes_out_unasked() {
    let n = |k: &str, or: u64| std::env::var(k).ok().and_then(|v| v.parse().ok()).unwrap_or(or);
    let one = n("ANY_SEED", 0);
    let (from, runs) = if one > 0 { (one, 1) } else { (n("ANY_FROM", 1), n("ANY_RUNS", 40)) };
    let mut did = HashMap::<&str, usize>::new();
    // Each rule that broke: the first sequence that broke it, and the seeds of all.
    let mut red = Vec::<(String, String, Vec<Do>, Vec<u64>)>::new();
    for seed in from..from + runs {
        let all = made_up(seed, n("ANY_STEPS", 40) as usize);
        let (began, played) = (std::time::Instant::now(), play(&all));
        // Straight to stderr, since cargo keeps what a green or an ended test prints.
        let _ = std::io::Write::write_fmt(&mut std::io::stderr(), format_args!("seed {seed}: {:.1} s, {}\n", began.elapsed().as_secs_f64(), if played.is_ok() { "green" } else { "red" }));
        match played {
            Ok(d) => d.into_iter().for_each(|(k, v)| *did.entry(k).or_default() += v),
            Err((why, at)) => match red.iter_mut().find(|r| r.0 == rule(&why)) {
                Some(r) => r.3.push(seed),
                None => red.push((rule(&why), why, all[..at].to_vec(), vec![seed])),
            },
        }
    }
    // Cutting down has half a minute in all (ANY_CUT), and each rule its share of what is left.
    let end = std::time::Instant::now() + Duration::from_secs(n("ANY_CUT", 30));
    let (mut said, many) = (String::new(), red.len());
    for (i, (name, mut why, all, seeds)) in red.into_iter().enumerate() {
        let now = std::time::Instant::now();
        let (few, done) = shortest(all, &mut why, now + end.saturating_duration_since(now) / (many - i) as u32);
        let cut = if done { "" } else { ", not cut down to the end" };
        said += &format!("\n{name}, by the seeds {seeds:?}{cut}\n{why}\n  {}\n", few.iter().map(|d| format!("{d:?}")).collect::<Vec<_>>().join("\n  "));
    }
    println!("{runs} sequences from seed {from}: {did:?}");
    assert!(said.is_empty(), "{many} rules broke{said}");
    // A run in which nobody wrote or answered shows nothing. The rarest are the comments sent alone: 20 sequences had 7, so 40 have about 14, and fewer
    // than 5 would come by chance once in some hundred runs.
    assert!(runs < 40 || ["words", "answers", "comments sent", "new starts", "ph falters"].iter().all(|k| did.get(k).is_some_and(|n| *n > 4)), "too little happened: {did:?}");
}

#[test]
fn a_comment_on_the_heading_of_the_second_part_is_on_that_part() {
    let mut w = World::new();
    w.step(&Do::Enter).unwrap();
    // The heading and an empty line stand above the first line of its part.
    let line = |w: &World| w.g.a.open.as_ref().map(|o| (o.r.line(), o.starts[1] - 2)).unwrap();
    for _ in 0..40 {
        let (at, heading) = line(&w);
        if at == heading {
            break;
        }
        w.step(&Do::Key("j")).unwrap();
    }
    let (at, heading) = line(&w);
    assert_eq!(at, heading, "the check itself: j does not come to the heading");
    let said = w.step(&Do::Comment { whole: false, word: 10, ends: true });
    assert!(w.words.len() == 1, "the check itself: no comment was opened");
    let e = w.g.a.entries.iter().find(|e| e.id == NAMES[0]).unwrap();
    let on: Vec<(&str, usize, &str)> = e.notes.iter().map(|n| (n.part.as_str(), n.line, n.quote.as_str())).collect();
    assert!(on.len() == 1 && on[0].0 == e.parts[1].1 && on[0].2 == e.parts[1].0, "on the heading of {:?}, and it is kept as {on:?}", e.parts[1]);
    said.unwrap();
}

#[test]
fn a_comment_goes_out_with_the_line_that_its_words_have_by_now() {
    let mut red = String::new();
    // The second row of amber stands 2 lines lower after the change. Cedar had 6 rows, and then it has 1 line above 4 of them, so its sixth is gone and
    // the page ends above the line where that was.
    for (card, row, moved) in [(0, 2, Some(5)), (2, 6, None)] {
        for ends in [true, false] {
            let mut w = World::new();
            for _ in 0..NAMES.len() {
                if w.at().id != NAMES[card] {
                    w.step(&Do::Key("j")).unwrap();
                }
            }
            w.step(&Do::Enter).unwrap();
            let now = |w: &World| w.g.a.open.as_ref().map(|o| (o.id.clone(), o.r.line())).unwrap();
            let to = (NAMES[card].to_string(), w.g.a.open.as_ref().unwrap().starts[0] + 2 * (row - 1));
            for _ in 0..40 {
                if now(&w) != to {
                    w.step(&Do::Key("j")).unwrap();
                }
            }
            assert_eq!(now(&w), to, "the check itself: j does not come to row {row}");
            w.step(&Do::Comment { whole: false, word: 10, ends }).unwrap();
            assert_eq!(w.at().typing, !ends, "the check itself: the comment is not as it should be");
            // From here on what the rules say is left out: this is about what the phantom is told.
            let _ = w.step(&Do::Changes(card));
            if !ends {
                let _ = w.step(&Do::Enter);
            }
            let _ = w.step(&Do::Answer("\r"));
            let page = std::fs::read_to_string(cards_dir().join(format!("{}.summary.md", NAMES[card]))).unwrap();
            let quote = format!("Row {row} of the {} lamp", NAMES[card]);
            assert_eq!(page.lines().position(|l| l.contains(&quote)).map(|i| i + 1), moved, "the check itself: the page is another one: {page}");
            let line = moved.unwrap_or_else(|| line_without_words(2 * row - 1, &page));
            assert_ne!(line, 2 * row - 1, "the check itself: the old line would do");
            let sent = w.g.sent();
            if !sent.contains(&format!("line {line}, on \"{quote}")) {
                red += &format!("\n{quote}, {}: it is line {line} by now, and the phantom is told: {sent}", if ends { "written before the change" } else { "half written at the change" });
            }
        }
    }
    assert!(red.is_empty(), "{red}");
}

#[test]
fn a_comment_gets_its_new_line_also_where_nobody_is_on_its_card() {
    let mut w = World::new();
    for _ in 0..NAMES.len() {
        if w.at().id != NAMES[2] {
            w.step(&Do::Key("j")).unwrap();
        }
    }
    w.step(&Do::Enter).unwrap();
    w.step(&Do::Comment { whole: false, word: 10, ends: true }).unwrap();
    let on = |w: &World| w.g.a.entries.iter().find(|e| e.id == NAMES[2]).unwrap().notes.iter().map(|n| (n.line, n.quote.clone())).collect::<Vec<_>>();
    let was = on(&w);
    assert!(was.len() == 1 && was[0].0 == 1 && was[0].1.starts_with("Row 1 "), "the check itself: the comment is on {was:?}");
    // Back to the list, and to the card above. The board gets the page of the card with the mark ready, and of no other.
    w.step(&Do::Key("\x7f")).unwrap();
    w.step(&Do::Key("k")).unwrap();
    let at = w.at();
    assert!(at.screen == "list" && at.id != NAMES[2], "the check itself: it is at {at:?}");
    let said = w.step(&Do::Changes(2));
    assert_eq!(on(&w), [(3, was[0].1.clone())], "one more reason stands above it, so its words are on line 3 by now");
    said.unwrap();
}

#[test]
fn a_new_card_is_there_whatever_key_was_pressed() {
    // Both open the first card. The e is the reader's, to the end of a word.
    for keys in [&["\x1b[C"][..], &["\x1b[C", "e"]] {
        let mut w = World::new();
        keys.iter().for_each(|k| w.step(&Do::Key(k)).unwrap());
        assert_eq!(w.at().screen, "card", "the check itself: no card is open");
        w.step(&Do::Comes(0, true)).unwrap();
        let there: Vec<&String> = w.g.a.entries.iter().map(|e| &e.id).collect();
        assert!(there.iter().any(|id| *id == NAMES[3]), "after {keys:?} the new card {} is not there: {there:?}", NAMES[3]);
    }
}

#[test]
fn no_key_and_no_page_of_these_runs_a_program() {
    let all: Vec<Do> = (1..200).flat_map(|s| made_up(s, 60)).collect();
    assert!(all.iter().all(|d| !matches!(d, Do::Key("!" | "r" | ":" | "@" | "\x03"))));
    let words: std::collections::HashSet<String> = (0..200).map(word).collect();
    assert!(words.len() == 200 && words.iter().all(|w| w.len() == 6 && w.chars().all(|c| c.is_ascii_lowercase() && c != 'r')));
    let _g = Ground::new(100, 55, || (0..4).for_each(|k| drop(Card::put(NAMES[k], k, 1, &["--place", "99"]))));
    let pages: Vec<PathBuf> = std::fs::read_dir(cards_dir()).unwrap().flatten().map(|f| f.path()).filter(|f| f.extension().is_some_and(|e| e == "md")).collect();
    assert!(pages.len() >= 4);
    for text in pages.iter().map(|f| std::fs::read_to_string(f).unwrap()) {
        assert!(!["```", "~~~", "]("].iter().any(|s| text.contains(s)) && !text.lines().any(|l| l.starts_with("    ") || l.starts_with('\t')), "{text}");
    }
}

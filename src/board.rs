// The board: the list of the entries, the head of an entry with its yes or no, sending, and the moves between them. The
// page of an entry is md-editor's reader (entry.rs). All of it is pictures, one for each row of the screen. A picture is
// made from what its row shows and kept under that, so a row that only moves is placed again and not drawn again.
mod acts;
mod asks;
mod bot;
#[cfg(test)]
mod decides;
#[cfg(test)]
mod ground;
mod menus;
mod pace;
#[cfg(test)]
mod played;
mod row;
#[cfg(test)]
mod screens;
mod work;
pub use asks::own_words;

use crate::clock::{self, Instant};
use crate::draw::*;
use crate::entry::Open;
use crate::json::{self, J};
use crate::place::place;
#[cfg(test)]
pub use ground::Tty;
#[cfg(not(test))]
pub use md_editor::term::Tty;
use md_editor::term::{self, In, b64};
use md_editor::{Size, page};
use std::cell::Cell;
use std::collections::{HashMap, VecDeque};
use std::hash::{Hash, Hasher};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::rc::Rc;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed};
use std::sync::{Arc, mpsc};
use std::time::Duration;

const WHITE: Rgb = (255, 255, 255);
const SOFT: Rgb = (236, 233, 246);
const ORANGE: Rgb = (255, 158, 66);
const GREEN: Rgb = (104, 222, 150);
/// Rows of the head of an entry.
const HEAD: i64 = 3;
/// Wider than this a line is hard to read: in a whole window the board stands in the middle.
const WIDEST: usize = 112;
/// How long an entry takes to open, and to make room for the next one, in ms.
const OPENS: f64 = 190.0;
const SWIPE: f64 = 240.0;
/// A row of the screen: a picture, or two while one pushes the other out to the left, and by how many columns.
type Row = (u32, u32, usize);

struct Canvas {
    uid: u64,
    md: Sheet,
}
type Hits = Vec<(Rect, &'static str)>;
/// The head of an entry: what it was made for, and where its sections and its yes and no can be clicked. Page is what is asked.
type Head = (String, Rc<Canvas>, Vec<(f64, f64, At)>);

#[derive(Clone)]
pub struct Note {
    /// The file of the part, or the whole path of a page that a link led to.
    pub part: String,
    pub line: usize,
    pub quote: String,
    pub text: String,
    pub at: f64,
    pub sent: Option<f64>,
}

impl Note {
    fn read(c: &J) -> Note {
        Note { part: c.get("part").str().into(), line: c.get("line").num().unwrap_or(0.0) as usize, quote: c.get("quote").str().into(), text: c.get("text").str().into(), at: c.get("at").num().unwrap_or(0.0), sent: c.get("sent").num() }
    }
    /// The same comment, also where its words stand on another line since.
    fn same(&self, n: &Note) -> bool {
        (&self.part, &self.quote, &self.text) == (&n.part, &n.quote, &n.text)
    }
    fn words(&self) -> String {
        format!("{} {} {} {}", self.part, self.line, self.quote, self.text)
    }
}

/// How many groups the list has: the Top 5, what is blocking, what is open and what is in progress.
const LIST: usize = 4;
/// The section of what has their answer, the last one of the list.
const PROGRESS: usize = 3;
/// A piece of the Phantom Work. It stands on the screen of its own.
const WORK: usize = LIST;
/// So many rows a section shows while it is closed.
const FEW: usize = 5;
const ORDER: &str = ".order";

/// What a click on the yes or the no of one of several things says. store.py takes six at most.
const EACH: [(&str, &str); 6] = [("y0", "n0"), ("y1", "n1"), ("y2", "n2"), ("y3", "n3"), ("y4", "n4"), ("y5", "n5")];

/// The way of a piece of research, as store.py knows it too.
const STEPS: [&str; 3] = ["Research", "ADRs", "Verification"];

/// One of several things that a card asks for.
#[derive(Clone)]
pub struct Ask {
    name: String,
    said: Option<(bool, Option<f64>)>,
    was: Option<bool>,
    /// The answer before this one, which it takes back: yes or no, when it went out, and whether it is sure that it came.
    instead: Option<(bool, f64, bool)>,
}

impl Ask {
    /// Its name, and what is said about it after the first sentence. It has a number of its own on the card.
    fn parts(&self) -> (&str, &str) {
        let name = self.name.trim();
        let name = name.trim_start_matches(|c: char| c.is_ascii_digit()).strip_prefix([':', '.', ')']).filter(|_| name.starts_with(|c: char| c.is_ascii_digit())).map_or(name, str::trim_start);
        name.split_once(". ").unwrap_or((name, ""))
    }
}

#[derive(Clone)]
pub struct Entry {
    pub id: String,
    /// Three signs to name it by.
    short: String,
    kind: String,
    /// Where its research stands: one of STEPS, or nothing.
    pub step: String,
    /// How much of a Verification is proven, as "2 of 4".
    pub checked: String,
    /// What its yes takes, on a card that offers other ways too.
    ways: String,
    project: String,
    pub title: String,
    /// It is no card but a session that waits in its tab, and this is its pane.
    go: String,
    /// It is no card of the phantom, but what Claude Code asks itself (asks.rs).
    ask: bool,
    /// What a yes and a no enter in that session, to the letter.
    enter: (String, String),
    /// Of a session that waits: what it works on, its question in full, and what it says that a yes and a no change.
    about: String,
    pub message: String,
    /// Whose words that is, if they are somebody's: phantom, or needs for the session itself. And since when its tab stands at a menu, or 0.
    by: String,
    pub menu_since: f64,
    /// What that menu asks, as it stands in the tab. It is shown, and goes nowhere else.
    there: String,
    does: (String, String),
    asked: f64,
    /// How much work a yes starts (bot.rs). An older card has none.
    score: Option<bot::Score>,
    holds: bool,
    /// Its place among all that waits for them now, from 1. It is counted anew at each change (sorted), and 0 is none.
    top: usize,
    state: String,
    /// Name and file.
    pub parts: Vec<(String, String)>,
    yes: String,
    no: String,
    pub each: Vec<Ask>,
    pub notes: Vec<Note>,
    pub whole: Vec<Note>,
    /// They said yes (or no), and when it was sent. Not sent, it is a key or a click in this program.
    said: Option<(bool, Option<f64>)>,
    /// One that is only in the file, where any program can write it: it is shown, and is none until the key comes again.
    was: Option<bool>,
    /// As in Ask.
    instead: Option<(bool, f64, bool)>,
    /// A message with what is on it may have gone out (Doubt).
    doubt: bool,
    /// What the card asks, as a number from store.py, and all of it as it was read (asked_of there).
    asked_as: String,
    /// That their answer was to another text than the card has now, in the words of store.py.
    older: String,
    asked_of: J,
    /// The page of one that is in no file: what Claude Code asks, or what a session waits for.
    pub text: String,
    /// The questions of ph that it is about.
    of: Vec<String>,
    /// The piece of work that it is, or the ID of the one that a card belongs to.
    work: Option<work::Work>,
    work_id: String,
    /// When they last sent something on it since it was asked, or 0. And whether that is still on its way.
    wrote: f64,
    /// How far that is, by what ph says.
    how: String,
    /// It is there and nothing comes of it, so it waits for them again.
    stuck: bool,
    away: bool,
    /// The disk has not taken what they wrote on it: a Floor that ends now loses it.
    unsaved: bool,
    /// It did not go out.
    failed: Option<&'static str>,
    /// What went out on it without proof of a key, as it stands in ID.unproved: yes, no, answers or words, and the question that it was for.
    unproved: String,
    /// Its question is over, and it is only here for the words on it, or for what became of the answer.
    over: bool,
    /// It was refused, and its session went on. And why their answer to it did not get in.
    past: bool,
    failed_as: String,
    /// Its answer is with ph, which looks whether it worked.
    given: bool,
    /// Its yes can only be given in its own tab, so Yes here opens that.
    in_tab: bool,
    /// Its no as well. No here presses nothing and moves the card down to Open.
    tab_only: bool,
    /// They have moved it down so.
    low: bool,
}

fn many(comments: usize) -> String {
    if comments == 1 { "1 comment".into() } else { format!("{comments} comments") }
}

impl Entry {
    fn read(j: &J) -> Entry {
        let s = |k: &str| j.get(k).str().to_string();
        let a = j.get("answer");
        let said = |x: &J| x.yes().then(|| (x.get("is").str() != "no", x.get("sent").num()));
        let sent = |s: Option<(bool, Option<f64>)>| s.filter(|s| s.1.is_some());
        let was = |s: Option<(bool, Option<f64>)>| s.filter(|s| s.1.is_none()).map(|s| s.0);
        let yes = said(a.get("yes"));
        // The card shows the words that are sent, and not what a file says about them.
        let enters = |k: &str| (!j.get("parts").arr().is_empty() && !s(k).is_empty()).then(|| format!("enters in {}: {}", s("go"), asks::plain(&s(k))));
        Entry {
            id: s("id"), short: s("short"), kind: s("kind"), step: s("step"), checked: s("checked"), ways: s("ways"), project: s("project"), title: s("title"), go: s("go"), ask: false, enter: (s("enter"), s("enter_no")), about: s("about"), message: s("message"), by: s("by"), menu_since: j.get("menu_since").num().unwrap_or(0.0), there: String::new(), does: (s("does"), s("does_no")), asked: j.get("asked").num().unwrap_or(0.0), score: match j.get("score").arr() { [now, later] => now.num().zip(later.num()), _ => None }, holds: j.get("holds").yes(), top: 0, state: s("state"), yes: enters("enter").unwrap_or(s("yes")), no: enters("enter_no").unwrap_or(s("no")),
            each: j.get("asks").arr().iter().enumerate().map(|(i, name)| { let s = a.get("each").arr().get(i).and_then(said); Ask { name: name.str().into(), said: sent(s), was: was(s), instead: None } }).collect(),
            parts: j.get("parts").arr().iter().map(|p| (p.get("name").str().into(), p.get("file").str().into())).collect(),
            notes: a.get("comments").arr().iter().map(Note::read).collect(),
            whole: a.get("whole").arr().iter().map(Note::read).collect(),
            said: sent(yes),
            was: was(yes),
            instead: None,
            doubt: false,
            asked_as: s("asked_as"),
            older: s("older"),
            asked_of: j.get("asked_of").clone(),
            text: String::new(),
            of: Vec::new(),
            work: (s("state") == "work").then(|| work::Work::read(j.get("work"))),
            work_id: s("work"),
            wrote: 0.0,
            how: String::new(),
            stuck: false,
            away: false,
            unsaved: false,
            failed: None,
            unproved: String::new(),
            over: j.get("over").yes(),
            past: false,
            in_tab: false,
            tab_only: false,
            low: false,
            failed_as: String::new(),
            given: false,
        }
        .heard()
    }
    /// What they sent since it was asked. An answer from before was to another question.
    fn heard(mut self) -> Entry {
        let said = self.each.iter().map(|q| q.said).chain([self.said]).filter_map(|s| s?.1);
        self.wrote = self.notes.iter().chain(&self.whole).filter_map(|n| n.sent).chain(said).filter(|t| *t >= self.asked).fold(0.0, f64::max);
        self
    }
    /// The title as it is shown: of the question of a session with whose it is.
    fn headline(&self) -> String {
        match self.id.starts_with("wait-") {
            false => self.title.clone(),
            true if self.there.is_empty() => format!("the session {}: {}", self.project, self.title),
            true => format!("the session {}: \"{}\"", self.project, self.there),
        }
    }
    /// The same for a file or a message: what a tab shows is in none.
    fn told(&self) -> String {
        if self.menu_since > 0.0 { format!("the session {} asks at a menu", self.project) } else { self.headline() }
    }
    /// It asks nothing any more and is only here for the words on it, so it stands behind all that waits.
    fn past_asking(&self) -> bool {
        self.over && self.failed_as.is_empty()
    }
    /// 0 holds up work, 1 open, 2 in progress, 4 on the screen of the work.
    pub fn group(&self) -> usize {
        match self.state.as_str() {
            "work" => WORK,
            _ if self.stuck => 2,
            "progress" => PROGRESS,
            _ if self.low => 2,
            _ if (1..=FEW).contains(&self.top) => 0,
            _ if self.holds => 1,
            _ => 2,
        }
    }
    /// What it wants of them.
    /// What has their answer says so, and when, and does not look as if it still waited for one.
    fn mine(&self) -> Option<String> {
        let on = if self.work_id.is_empty() { ", the phantom is on it" } else { "" };
        if self.doubt {
            return Some(DOUBT.into());
        }
        if let Some(says) = self.no_proof() {
            return Some(says);
        }
        if let Some(what) = self.failed {
            return Some(format!("not sent, {what}"));
        }
        if self.away {
            return Some(format!("{}, {}", if now() - self.wrote > 3.0 { "ph has not confirmed yet, it is tried again" } else { "sending" }, clock(self.wrote)));
        }
        (self.state == "progress" && self.wrote > 0.0).then(|| if self.given { format!("answered {}, {}", clock(self.wrote), self.how) } else if self.how.is_empty() { format!("you answered {}{on}", clock(self.wrote)) } else { format!("you answered {}, {}", clock(self.wrote), self.how) })
    }
    /// That it is back, for the line at the foot, which stands on every card and beside every row: with its title, and without the key, which would
    /// answer whatever is open there.
    fn came_back(&self) -> Option<String> {
        let says = self.mine()?;
        let key = |p: &&str| ["press ", "answer them", "send it again", "t looks"].iter().any(|k| p.starts_with(k));
        Some(format!("{}: {}", self.told(), says.split(", ").take_while(|p| !key(p)).collect::<Vec<_>>().join(", ")))
    }
    /// How what is not sent stands on its card.
    fn to_send(&self) -> &'static str {
        if self.unsaved { "only in memory" } else { "to send" }
    }
    /// ph had no proof that this was their key, and it still stands here to be sent. Its key, too.
    fn no_proof(&self) -> Option<String> {
        let (what, mark) = self.unproved.split_once(' ')?;
        let open = self.asks() && !self.away && mark == asks::mark(self);
        let pick = self.said.map(|s| s.0).or(self.was);
        let enter = if asks::one() { "press C-a Enter" } else { "press C-a C-a Enter" };
        let key = match what {
            // The pick on the question of a session is on no disk, so after a start only this says it.
            "yes" if open && pick.map_or(self.ask, |p| p) => "press y",
            "no" if open && pick.map_or(self.ask, |p| !p) => "press n",
            "answers" if open && self.picks() > 0 => enter,
            "answers" if open && self.early().is_some() => "answer them",
            "words" if self.unsent() > 0 => enter,
            _ => return None,
        };
        Some(format!("your {what} didn't arrive as yours, {key} once more"))
    }
    /// Whether this answer to one of several things is marked, so that the same key takes it away.
    fn marked(&self, i: usize, yes: bool) -> bool {
        self.each.get(i).is_some_and(|q| q.said == Some((yes, None)))
    }
    /// The answers that ph had no proof of and that are only in the file. The sentence above says what to do with them, and they are not sent.
    fn unproved_picks(&self) -> usize {
        let there = self.no_proof().is_some() && !self.unproved.starts_with("words");
        if there { self.was.iter().count() + self.each.iter().filter(|q| q.was.is_some()).count() } else { 0 }
    }
    /// The same for what has just come back to it, and what is to be kept of that.
    fn came_unproved(&mut self) {
        let what = match self.said {
            _ if self.picks() == 0 => "words",
            _ if !self.each.is_empty() => "answers",
            Some((true, _)) => "yes",
            _ => "no",
        };
        self.unproved = format!("{what} {}", asks::mark(self));
    }
    fn label(&self) -> String {
        match self.kind.as_str() {
            k if self.over && self.unsent() > 0 && !matches!(k, "waits" | "asks") => "It is settled, Send gives your words to the phantom".into(),
            "review" => format!("Review: {}", self.step),
            "decision" => "Decision".into(),
            "permission" => "Permission".into(),
            "waits" | "asks" if self.mine().is_some() => String::new(),
            "waits" | "asks" if self.over && asks::still(&self.failed_as) => "not sure your answer arrived: look in its tab".into(),
            "waits" | "asks" if !self.failed_as.is_empty() => asks::failed(&self.go, &self.failed_as),
            "waits" | "asks" if self.over => "Its question is over, Send gives your words to the phantom".into(),
            "asks" if self.past => format!("refused at {}, the session went on", clock(self.asked)),
            "waits" => "Waits for you".into(),
            "asks" => format!("{} asks", self.step),
            _ => String::new(),
        }
    }
    /// In the Top 5 it says from which section it is.
    fn tag(&self) -> &'static str {
        if self.holds { "Blocking" } else { "Open" }
    }
    /// The steps of a research, with whether one is the present one. Empty for all others.
    pub fn steps(&self) -> Vec<(&'static str, bool)> {
        if STEPS.contains(&self.step.as_str()) { STEPS.iter().map(|s| (*s, *s == self.step)).collect() } else { Vec::new() }
    }
    /// It can be said yes or no to, or has been.
    pub fn can_say(&self) -> bool {
        !self.yes.is_empty()
    }
    /// What is asked is a section of its own. Where it is one question, the summary belongs to it.
    pub fn apart(&self) -> bool {
        !self.each.is_empty() || self.parts.first().is_none_or(|p| p.0 != "Summary")
    }
    /// What a yes or a no here does, for the line of keys.
    fn does_what(&self, yes: bool) -> &'static str {
        match yes {
            true if self.in_tab => "open its tab",
            false if self.tab_only => "move it down",
            true => "send yes",
            false => "send no",
        }
    }
    /// It asks for a yes or no, and has not got it.
    pub fn asks(&self) -> bool {
        !self.over && !self.yes.is_empty() && if self.each.is_empty() { !matches!(self.said, Some((_, Some(_)))) } else { self.each.iter().any(|q| !matches!(q.said, Some((_, Some(_))))) }
    }
    /// With what is sent now it waits no more. What asks for several things stays until each has its answer. One that is answered in a session leaves the
    /// open ones too, and its yes counts there as before.
    fn leaves(&self) -> bool {
        self.each.iter().all(|q| q.said.is_none()) || !self.asks()
    }
    /// What is said on it once its question is over.
    fn says_over(&self) -> &'static str {
        if self.unsent() > 0 { OVER_WORDS } else { OVER }
    }
    /// What a yes does, and before it the number that it takes where a card offers several. The button says only Yes.
    fn yes_does(&self) -> String {
        if self.ways.is_empty() { self.yes.clone() } else { format!("{}: {}", self.ways, self.yes) }
    }
    /// What goes out now, for the line after sending.
    fn going(&self) -> String {
        let of = |yes| if yes { "yes" } else { "no" };
        let new: Vec<bool> = self.each.iter().filter_map(|q| q.said.filter(|s| s.1.is_none())).map(|s| s.0).collect();
        let said = match (self.said, new.first()) {
            (Some((yes, None)), _) => of(yes).into(),
            (_, Some(yes)) if new.len() == self.each.len() && new.iter().all(|n| n == yes) => format!("{} to all {}", of(*yes), new.len()),
            (_, Some(_)) => format!("{} of {} answers", new.len(), self.each.len()),
            _ => String::new(),
        };
        let words = match self.unsent() { 0 => String::new(), n => many(n) };
        [said, words].into_iter().filter(|s| !s.is_empty()).collect::<Vec<_>>().join(", with ")
    }
    fn drafts(&self) -> usize {
        self.notes.iter().chain(&self.whole).filter(|n| n.sent.is_none() && !n.text.trim().is_empty()).count() + self.picks()
    }
    /// All that is new is a dot or the like. That is no answer, and nobody should have to send one to be heard.
    fn only_dots(&self) -> bool {
        let mut new = self.notes.iter().chain(&self.whole).filter(|n| n.sent.is_none() && !n.text.trim().is_empty()).peekable();
        self.picks() == 0 && new.peek().is_some() && new.all(|n| n.text.chars().all(|c| c.is_whitespace() || ".,;:-_'".contains(c)))
    }
    /// The comments that are not sent.
    fn unsent(&self) -> usize {
        self.notes.iter().chain(&self.whole).filter(|n| n.sent.is_none() && !n.text.trim().is_empty()).count()
    }
    /// The answers that are picked and not sent.
    fn picks(&self) -> usize {
        matches!(self.said, Some((_, None))) as usize + self.each.iter().filter(|q| matches!(q.said, Some((_, None)))).count()
    }
    /// The answer to all of it: its own, or that of all the things it asks for when they have the same.
    fn all_said(&self) -> Option<(bool, Option<f64>)> {
        let Some(first) = self.each.first() else { return self.said };
        let same = self.each.iter().all(|q| q.said.map(|s| (s.0, s.1.is_some())) == first.said.map(|s| (s.0, s.1.is_some())));
        first.said.filter(|_| same)
    }
    /// What is picked, in words, and whether it still has to be sent.
    fn answered(&self) -> Option<(String, bool)> {
        let word = |yes| if yes { "Yes" } else { "No" };
        if !self.older.is_empty() && self.picks() == 0 {
            return Some((self.older.clone(), false));
        }
        if let Some((yes, sent)) = self.all_said() {
            return Some((sent.map_or(format!("{} is picked, not sent", word(yes)), |t| format!("{}, sent {}", word(yes), clock(t))), sent.is_none()));
        }
        let n = self.each.iter().filter(|q| q.said.is_some()).count();
        if n > 0 {
            return Some((format!("{n} of {} answered{}", self.each.len(), if self.picks() > 0 { ", not sent" } else { "" }), self.picks() > 0));
        }
        self.before().map(|says| (says, true))
    }
    /// What is said of an answer that is only in the file.
    fn before(&self) -> Option<String> {
        self.early().map(|yes| if self.doubt { format!("{}not confirmed", self.unsure()) } else { format!("{} from before: answer it again", if yes { "Yes" } else { "No" }) })
    }
    /// The answer that is in doubt, if it is one for all.
    fn unsure(&self) -> &str {
        self.was.map_or("", |yes| if yes { "Yes, " } else { "No, " })
    }
    /// An answer that is only in the file.
    fn early(&self) -> Option<bool> {
        self.was.or_else(|| self.each.iter().find_map(|q| q.was))
    }
    /// The same card as before keeps what was pressed here, if its file still says so and it asks the same.
    fn keep(&mut self, old: &Entry) {
        if self.over || self.asked_as != old.asked_as || self.each.len() != old.each.len() {
            return;
        }
        let of = old.each.iter().map(|q| q.said);
        for ((said, was), old) in std::iter::once((&mut self.said, &mut self.was)).chain(self.each.iter_mut().map(|q| (&mut q.said, &mut q.was))).zip(std::iter::once(old.said).chain(of)) {
            if let Some((yes, None)) = old && *was == Some(yes) {
                (*said, *was) = (old, None);
            }
        }
    }
    /// What would go out beside an answer, each with its place.
    fn unsent_words(&self) -> Vec<String> {
        self.notes.iter().chain(&self.whole).filter(|n| n.sent.is_none()).map(Note::words).collect()
    }
    /// Why nothing may go out from it: what was written on it before cannot be read, or is in a file of its own.
    fn not_sound(&self, dir: &Path, unsaved: bool) -> Option<String> {
        // The file itself too: while somebody types no new list is read, and it can break meanwhile.
        let broken = match std::fs::read_to_string(dir.join(format!("{}.answer.json", self.id))) {
            Ok(t) => json::parse(&t).is_none(),
            Err(e) => e.kind() != std::io::ErrorKind::NotFound,
        };
        if self.asked_as == "unread" || broken {
            return Some("what was written here before cannot be read now".into());
        }
        // It was put right a moment ago. Until the next saving has put the older words aside, the card shows only the new ones.
        if unsaved && dir.join(".unread").join(&self.id).exists() {
            return Some("older words on this card can be read again: look at them, and send it once more".into());
        }
        let start = format!("{}.answer.before-", self.id);
        let aside = std::fs::read_dir(dir).into_iter().flatten().flatten().find(|f| f.file_name().to_string_lossy().starts_with(&start))?;
        Some(format!("older words on this card were not sent, and are in {}: look there, and move it away", aside.path().display()))
    }
    /// Whether the card in its files is another one than they have read: then their key was for the one before. It is looked at in the moment of
    /// the key, value by value, so nothing goes out for a card that changed while the list was not read again.
    fn changed(&self, dir: &Path) -> bool {
        if self.asked_of == J::Null {
            return false;
        }
        let j = std::fs::read_to_string(dir.join(format!("{}.json", self.id))).ok().and_then(|t| json::parse(&t)).unwrap_or(J::Null);
        // As words_of there reads a page: a byte that is no letter as its number.
        let text = |file: &str| {
            let all = std::fs::read(dir.join(file)).unwrap_or_default();
            let words: String = all.utf8_chunks().map(|c| c.valid().to_string() + &c.invalid().iter().map(|b| format!("\\x{b:02x}")).collect::<String>()).collect();
            J::Str(words.replace("\r\n", "\n").replace('\r', "\n"))
        };
        let mut texts = vec![text(&format!("{}.md", self.id)), text(&format!("{}.summary.md", self.id))];
        texts.extend(j.get("parts").arr().first().map(|p| text(p.get("file").str())));
        let now = ["title", "yes", "no", "asks", "go", "enter", "enter_no", "ways", "gives", "ends", "guess", "work", "step", "project", "parts", "kind"].iter().map(|k| j.get(k)).chain(&texts);
        !now.eq(self.asked_of.arr())
    }
    /// All that is new on it as the message for the phantom, to the letter of store.py send. The first line is not set in and the others are: so ph
    /// tells one from the next.
    fn message(&self) -> String {
        self.message_with(true)
    }
    /// VERSION: with the line that names the text of the card. The messages of the Floor before that had none.
    fn message_with(&self, version: bool) -> String {
        let of = |i: usize| self.asked_of.arr().get(i).map_or("", J::str);
        let or = |a: &str, b: &str| if a.is_empty() { b.to_string() } else { a.to_string() };
        let (yes, no, new) = (of(1), of(2), |n: &&Note| n.sent.is_none() && !n.text.trim().is_empty());
        let mut out = Vec::new();
        let back = |old: Option<(bool, f64, bool)>| old.map_or(String::new(), |(yes, t, came)| { let t = clock(t); format!(", in place of the {} of {}{}", if yes { "yes" } else { "no" }, &t[t.len() - 5..], if came { "" } else { ", if that one came" }) });
        let beside = if !self.ways.is_empty() && self.unsent() > 0 { " (the comment beside it counts where it says something else)" } else { "" };
        match self.said {
            Some((true, None)) => out.push(format!("Yes{}{}: {}{beside}", if self.ways.is_empty() { String::new() } else { format!(", {}", self.ways) }, back(self.instead), or(yes, &self.enter.0))),
            Some((false, None)) => out.push(format!("No{}: {}", back(self.instead), or(&or(no, &self.enter.1), &format!("not this, {yes}")))),
            _ => {}
        }
        let all = self.all_said().filter(|s| s.1.is_none() && !self.each.is_empty()).map(|s| s.0);
        out.extend(all.map(|y| if y { format!("Yes to all: {yes}") } else { format!("No to all: {no}") }));
        // Each by its name only where that says more than the line for all.
        let says_all = all.is_some_and(|y| !(if y { yes } else { no }).is_empty());
        out.extend(self.each.iter().filter(|q| !says_all || q.instead.is_some()).filter_map(|q| q.said.filter(|s| s.1.is_none()).map(|s| format!("{}, {}{}", if s.0 { "Yes" } else { "No" }, q.name, back(q.instead)))));
        // Only their own words have lines of their own.
        let one = |s: &str| s.replace(ENDS, " ");
        out.iter_mut().for_each(|o| *o = one(o));
        // Which text of the card the answer is to, as store.py writes it down with it. The question of a session is its whole text and has none.
        let version = (version && !out.is_empty() && !self.ask && self.asked_as.len() == 16).then(|| format!("To version {} of the card, asked {} UTC", &self.asked_as[..4], utc(self.asked)[..16].replace('T', " ")));
        out.extend(self.notes.iter().filter(new).map(|n| format!("{}, line {}, on \"{}\": {}", one(self.parts.iter().rfind(|p| p.1 == n.part).map_or(&n.part, |p| &p.0)), n.line, one(&n.quote), n.text)));
        out.extend(self.whole.iter().filter(new).map(|n| format!("On the whole: {}", n.text)));
        out.extend(version);
        let short = if self.short.is_empty() { String::new() } else { format!("{} ", one(&self.short)) };
        let mut text = format!("On the Phantom Floor, {short}\"{}\" ({}, entry {}), the owner says:", one(&self.title), one(&self.project), self.id);
        for o in out {
            let o = o.replace("\r\n", "\n");
            let mut lines: Vec<&str> = o.split(ENDS).collect();
            lines.pop_if(|l| l.is_empty());
            lines.iter().for_each(|l| text += &format!("\n    {l}"));
        }
        text.trim_end().into()
    }
    /// What the new answers in the message are, and to which card as it stands here: the fingerprint of all that it asks and begins, when it was asked, and
    /// y or n for each thing it asks. work.py compares it with the card before any work begins. Nothing for a message with no new answer, or for a session's question.
    fn allows(&self) -> String {
        let sign = |s: Option<(bool, Option<f64>)>| match s { Some((true, None)) => 'y', Some((false, None)) => 'n', _ => '-' };
        let all: String = if self.each.is_empty() { sign(self.said).into() } else { self.each.iter().map(|q| sign(q.said)).collect() };
        if !self.ask && self.asked_as.len() == 16 && all.contains(['y', 'n']) { format!(".{}.{}.{all}", self.asked_as, (self.asked * 1000.0) as i64) } else { String::new() }
    }
    /// The message and all that is in it, as it is on the disk before it goes out: store.py send writes just this down. ID is what its session knows it
    /// by and TELL the phantom, and OLD is the record before it. If that one CAME, TEXT leaves out its words, and else it names it.
    #[allow(clippy::too_many_arguments)]
    fn record(&self, id: &str, tell: &str, mark: &str, text: &str, at: f64, old: &str, came: bool) -> String {
        format!("{{{},\"id\":{},\"tell\":{},\"mark\":{},\"text\":{},\"old\":{},\"came\":{came},\"asked\":{},\"sent\":{at},{}", self.new_words(None), json::quote(id), json::quote(tell), json::quote(mark), json::quote(text), json::quote(old), self.asked, &self.keys()[1..])
    }
    /// What is in this record too counts as sent, at T. Of the answers only where the card asks the same and was not asked again since, and another one
    /// than there takes it back.
    fn leave_out(&mut self, record: &J, t: f64) {
        for (k, list) in [("comments", &mut self.notes), ("whole", &mut self.whole)] {
            for c in record.get(k).arr().iter().map(Note::read) {
                // Of 2 that say the same on the same words it is the one on this line, or the nearest.
                if let Some(n) = list.iter_mut().filter(|n| n.sent.is_none() && n.same(&c)).min_by_key(|n| n.line.abs_diff(c.line)) {
                    n.sent = Some(t);
                }
            }
        }
        if record.get("asked_as").str() != self.asked_as || record.get("sent").num().unwrap_or(0.0) < self.asked {
            return;
        }
        let each = self.each.iter_mut().zip(record.get("each").arr()).map(|(q, k)| (&mut q.said, &mut q.instead, k));
        for (said, instead, k) in each.chain([(&mut self.said, &mut self.instead, record.get("yes"))]) {
            if let (Some((yes, sent @ None)), Some(old)) = (said, picked(k)) {
                if *yes == old { *sent = Some(t) } else { *instead = record.get("sent").num().map(|t| (old, t, true)) }
            }
        }
    }
    /// The answers in this record that are something else on the card by now, each with its name: another one, or None where they took it away. That is
    /// what they want, whatever ph has, so nothing is booked over it. A question that is over, or that was asked again, takes no answer any more.
    fn unlike(&self, record: &J) -> Vec<(&str, Option<bool>)> {
        if self.over || record.get("asked_as").str() != self.asked_as || record.get("sent").num().unwrap_or(0.0) < self.asked {
            return Vec::new();
        }
        let each = self.each.iter().zip(record.get("each").arr()).map(|(q, k)| (q.name.as_str(), q.said, q.was, k));
        let all = each.chain([("", self.said, self.was, record.get("yes"))]).map(|(name, said, was, k)| (name, said.map(|s| s.0).or(was), picked(k)));
        all.filter(|(_, now, old)| old.is_some() && now != old).map(|(name, now, _)| (name, now)).collect()
    }
    /// The card as it goes out where ph has RECORD. With a new yes or no all words go along, also those that ph may have: they can narrow it, and any
    /// program can write that ph has them.
    fn without(&self, record: &J) -> Entry {
        let mut e = self.clone();
        e.leave_out(record, 0.0);
        if e.picks() > 0 {
            (e.notes, e.whole) = (self.notes.clone(), self.whole.clone());
        }
        e
    }
    /// The card as it goes out where nobody knows whether RECORD came: whole, and each answer names the one before, since ph may take that one later.
    fn beside(&self, record: &J) -> Entry {
        let mut e = self.clone();
        let named = |said: Option<(bool, Option<f64>)>, k: &J| said.filter(|s| s.1.is_none()).and(picked(k)).map(|old| (old, record.get("sent").num().unwrap_or(0.0), false));
        e.instead = named(e.said, record.get("yes"));
        if record.get("asked_as").str() == self.asked_as {
            e.each.iter_mut().zip(record.get("each").arr()).for_each(|(q, k)| q.instead = named(q.said, k));
        }
        e
    }
    /// Whether the text in this record is the message that its words and answers make on this card. Any program can write such a file.
    fn made(&self, j: &J) -> bool {
        let notes = |k: &str| j.get(k).arr().iter().map(Note::read).collect();
        let mut e = self.clone();
        e.asked_as = j.get("asked_as").str().into();
        e.asked = j.get("asked").num().unwrap_or(self.asked);
        (e.notes, e.whole) = (notes("comments"), notes("whole"));
        e.said = picked(j.get("yes")).map(|yes| (yes, None));
        for (i, q) in e.each.iter_mut().enumerate() {
            q.said = j.get("each").arr().get(i).and_then(picked).map(|yes| (yes, None));
        }
        if let Some(old) = json::parse(j.get("old").str()) {
            e = if j.get("came").yes() { e.without(&old) } else { e.beside(&old) };
        }
        // The end of its name counts at ph and in work.py, so it has to be that of this very card, asked now or before.
        let (all, name) = (e.allows(), j.get("tell").str().split('.').collect::<Vec<_>>());
        let ends = match (&all.split('.').collect::<Vec<_>>()[..], &name[..]) {
            ([_, card, _, signs], [_, of, asked, said]) => (card, signs) == (of, said) && asked.parse::<i64>().is_ok(),
            (_, name) => all.is_empty() && name.len() == 1,
        };
        ends && e.message_with(j.get("asked").num().is_some()) == j.get("text").str()
    }
    /// What goes out behind a message in doubt, by its name (KEY) in what ph has.
    fn behind(&self, record: &str, key: &str, all: &asks::Answers) -> Behind {
        let Some(j) = json::parse(record) else { return Behind { e: self.clone(), record: String::new(), came: false, again: false } };
        let (id, old, made) = (j.get(key).str(), j.get("old").str(), self.made(&j));
        if made && all.has(id) {
            let e = self.without(&j);
            return Behind { again: e.drafts() == 0, e, record: record.into(), came: true };
        }
        if all.wrong(id).is_some() {
            return self.behind(old, key, all);
        }
        // Nothing has changed, so it is no new message: the same words under the same name, which ph takes only once.
        let mut rest = self.clone();
        rest.leave_out(&j, 0.0);
        let words = j.get("comments").arr().len() + j.get("whole").arr().len();
        let picks = j.get("each").arr().iter().chain([j.get("yes")]).filter(|k| picked(k).is_some()).count();
        if made && rest.drafts() == 0 && (words, picks) == (self.unsent(), self.picks()) {
            let e = json::parse(old).map_or_else(|| self.clone(), |old| if j.get("came").yes() { self.without(&old) } else { self.beside(&old) });
            return Behind { e, record: record.into(), came: false, again: true };
        }
        // ph has the same answer from the one before it, so only the words are new.
        let first = self.behind(old, key, all);
        if first.came && first.e.picks() == 0 && rest.picks() == 0 {
            return first;
        }
        Behind { e: self.beside(&j), record: record.into(), came: false, again: false }
    }
    /// What was pressed for this card, as store.py send takes it.
    fn keys(&self) -> String {
        let word = |s: Option<(bool, Option<f64>)>| match s { Some((true, None)) => "\"yes\"", Some((false, None)) => "\"no\"", _ => "null" };
        format!("{{\"asked_as\":{},\"yes\":{},\"each\":[{}]}}", json::quote(&self.asked_as), word(self.said), self.each.iter().map(|q| word(q.said)).collect::<Vec<_>>().join(","))
    }
    /// The same for the question of a session, with which question it is: at the next start its session can ask something else.
    fn row(&self, away: Option<f64>) -> String {
        format!("{{\"title\":{},\"mark\":{},{}", json::quote(&self.title), json::quote(&asks::mark(self)), &self.answer(away)[1..])
    }
    /// The comments that are not sent. What went out at that time is on its way, so it is not sent either.
    fn new_words(&self, away: Option<f64>) -> String {
        let new = |n: &&Note| (n.sent.is_none() || n.sent == away) && !n.text.trim().is_empty();
        let c: Vec<String> = self.notes.iter().filter(new).map(|n| format!("{{\"part\":{},\"line\":{},\"quote\":{},\"text\":{},\"at\":{}}}", json::quote(&n.part), n.line, json::quote(&n.quote), json::quote(&n.text), n.at)).collect();
        let w: Vec<String> = self.whole.iter().filter(new).map(|n| format!("{{\"text\":{},\"at\":{}}}", json::quote(&n.text), n.at)).collect();
        format!("\"comments\":[{}],\"whole\":[{}]", c.join(","), w.join(","))
    }
    /// What is not sent yet, as store.py save takes it.
    fn answer(&self, away: Option<f64>) -> String {
        let word = |s: Option<(bool, Option<f64>)>| match s { None => "false", Some((true, _)) => "true", _ => "\"no\"" };
        let each: Vec<&str> = self.each.iter().map(|q| word(q.said.or(q.was.map(|w| (w, None))))).collect();
        format!("{{{},\"yes\":{},\"each\":[{}]}}", self.new_words(away), word(self.said.or(self.was.map(|w| (w, None)))), each.join(","))
    }
}

/// Where Tab has gone to in an entry: the page itself, or one of the things that one can do there. Enter does it.
#[derive(Clone, Copy, PartialEq, Debug)]
enum At {
    Page,
    Yes,
    No,
    /// One of several things, and its yes or no.
    Each(usize, bool),
    Part(usize),
    Whole,
    Send,
}

/// An entry in the list: which one, where it begins and how high it is, and of its title the left, the middle and the size.
struct Listed {
    e: usize,
    y: f64,
    high: f64,
    title: (f64, f64, f64),
}

/// From one screen to another: 0 an entry opens out of its row and its title becomes the head, 1 the way back, 2 the next entry pushes this one out to the left.
struct Trans {
    kind: u8,
    since: Instant,
    row: i64,
    /// How many rows it has there.
    high: i64,
    /// Where the title is in the list: from the left, its middle from the top of the screen, and how large.
    title: (f64, f64, f64),
    old: Vec<u32>,
    /// The rows of the pace, which leave above the list and come back with it.
    strip: Vec<u32>,
}

/// The title of an entry as it stands in its head, to be drawn at any size and place: how light each point of it is.
struct Title {
    wide: usize,
    high: usize,
    light: Vec<f32>,
}

impl Title {
    /// Over the picture of a row, with its top left at `at`.
    fn over(&self, px: &mut [u8], wide: usize, at: (f64, f64), size: f64) {
        let high = px.len() / 4 / wide;
        let light = |x: i64, y: i64| if x < 0 || y < 0 || x >= self.wide as i64 || y >= self.high as i64 { 0.0 } else { self.light[y as usize * self.wide + x as usize] };
        let span = |from: f64, long: usize, most: usize| (from.max(0.0) as usize).min(most)..((from + long as f64 * size).ceil().max(0.0) as usize).min(most);
        for y in span(at.1, self.high, high) {
            let sy = (y as f64 + 0.5 - at.1) / size - 0.5;
            let (y0, fy) = (sy.floor() as i64, (sy - sy.floor()) as f32);
            for x in span(at.0, self.wide, wide) {
                let sx = (x as f64 + 0.5 - at.0) / size - 0.5;
                let (x0, fx) = (sx.floor() as i64, (sx - sx.floor()) as f32);
                let row = |y: i64| light(x0, y) * (1.0 - fx) + light(x0 + 1, y) * fx;
                let a = row(y0) * (1.0 - fy) + row(y0 + 1) * fy;
                if a > 0.0 {
                    px[(y * wide + x) * 4..][..4].iter_mut().for_each(|v| *v = (*v as f32 + (255.0 - *v as f32) * a) as u8);
                }
            }
        }
    }
}

/// A yes or no as it stands in a record.
fn picked(j: &J) -> Option<bool> {
    match j.str() {
        "yes" => Some(true),
        "no" => Some(false),
        _ => None,
    }
}

enum Job {
    Save(String, String),
    /// The entry, and what was pressed for it, or for a ph that knows IDs what it has: that is only written down.
    Send(String, String),
    /// The entry, the ID for ph, and the words for the phantom.
    Tell(String, String, String),
    /// ph does not have it: its comments are drafts again.
    Back(String, String),
    /// What was sent last on a card is a draft again.
    /// The words of an answer that came back are not sent any more: its card, and its line and its ID in .wrote, which goes after that.
    Again(String, String, String),
    /// All entries as they are now. The number is how much had been written when it was asked for.
    /// And which questions of sessions wait, once that is known.
    List(u64, Option<Vec<String>>),
}

/// The Python that python3 leads to. It can be the script of a manager of versions, which takes a second and more to begin on a full Mac. It is looked up beside the start, so
/// nothing waits for it, and until then and where that fails it is python3. BOARD_PYTHON names another one.
static PYTHON: std::sync::OnceLock<String> = std::sync::OnceLock::new();
#[cfg_attr(test, allow(dead_code))]
fn find_python() {
    let named = std::env::var("BOARD_PYTHON").ok().filter(|p| !p.is_empty());
    let looked = || {
        let out = std::process::Command::new("python3").args(["-c", "import sys; print(sys.executable)"]).stdin(std::process::Stdio::null()).output().ok().filter(|o| o.status.success())?;
        Some(String::from_utf8(out.stdout).ok()?.trim().to_string()).filter(|p| Path::new(p).is_absolute() && Path::new(p).is_file())
    };
    if let Some(p) = named.or_else(looked) {
        let _ = PYTHON.set(p);
    }
}
fn python() -> &'static str {
    // One that has gone since, as after an update, is not used.
    PYTHON.get().map(String::as_str).filter(|p| !p.starts_with('/') || Path::new(p).is_file()).unwrap_or("python3")
}

#[cfg(test)]
fn store_run(store: &Path, dir: &Path, args: &[&str], input: &str) -> Result<String, String> {
    ground::python(store, args, &[("BOARD_DIR", &dir.to_string_lossy()), ("BOARD_KEY", "1")], input)
}
#[cfg(not(test))]
fn store_run(store: &Path, dir: &Path, args: &[&str], input: &str) -> Result<String, String> {
    use std::process::{Command, Stdio};
    let mut c = Command::new(python()).arg(store).args(args).env("BOARD_DIR", dir).env("BOARD_KEY", "1").stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().map_err(|e| format!("python3: {e}"))?;
    if let Some(mut i) = c.stdin.take() {
        let _ = i.write_all(input.as_bytes());
    }
    let out = c.wait_with_output().map_err(|e| e.to_string())?;
    if out.status.success() { Ok(String::from_utf8_lossy(&out.stdout).into_owned()) } else { Err(String::from_utf8_lossy(&out.stderr).trim().to_string()) }
}

fn ph() -> std::process::Command {
    let mut c = std::process::Command::new(std::env::var("PH_BIN").unwrap_or("ph".into()));
    c.stdin(std::process::Stdio::null()).stdout(std::process::Stdio::null()).stderr(std::process::Stdio::null());
    c
}

/// Whoever reads it at any moment gets all of it, the old or the new. A folder that takes no new file may still take it in its place.
fn write_whole(file: &Path, words: &str) -> std::io::Result<()> {
    let mut new = file.as_os_str().to_owned();
    new.push(".new");
    std::fs::write(&new, words).and_then(|_| std::fs::rename(new, file)).or_else(|_| std::fs::write(file, words))
}

/// What is on the screen, for others: anew with each picture.
#[cfg(not(test))]
fn says_it(file: &Path, words: &str) {
    let _ = write_whole(file, words);
}
/// Nobody but the check itself asks for it there, and 2 files with each picture were a quarter of its time.
#[cfg(test)]
fn says_it(file: &Path, words: &str) {
    SAID.lock().unwrap().insert(file.into(), words.into());
}
#[cfg(test)]
static SAID: std::sync::Mutex<std::collections::BTreeMap<PathBuf, String>> = std::sync::Mutex::new(std::collections::BTreeMap::new());
#[cfg(test)]
fn said_there(file: &Path) -> String {
    SAID.lock().unwrap().get(file).cloned().unwrap_or_default()
}

/// Each key and click that answers has a line in .pressed, beside the cards and on this Mac alone. About 2000 are kept.
fn write_pressed(rx: mpsc::Receiver<String>, file: PathBuf) {
    for line in rx {
        let _ = std::fs::OpenOptions::new().create(true).append(true).open(&file).and_then(|mut f| f.write_all(line.as_bytes()));
        let all = std::fs::read_to_string(&file).unwrap_or_default();
        let n = all.lines().count();
        if n > 2100 {
            let _ = write_whole(&file, &all.split_inclusive('\n').skip(n - 2000).collect::<String>());
        }
        #[cfg(test)]
        clock::end();
    }
}
/// A time in UTC, with its thousandths.
fn utc(t: f64) -> String {
    let secs = t as libc::time_t;
    // SAFETY: a tm is plain data that the call fills.
    let tm = unsafe {
        let mut tm: libc::tm = std::mem::zeroed();
        libc::gmtime_r(&secs, &mut tm);
        tm
    };
    format!("{}-{:02}-{:02}T{:02}:{:02}:{:02}.{:03}Z", tm.tm_year + 1900, tm.tm_mon + 1, tm.tm_mday, tm.tm_hour, tm.tm_min, tm.tm_sec, (t.fract() * 1000.0) as u32)
}

/// All panes and all that waits, as `ph ls` and `ph waiting` have them, and whether anybody looks at ph. It is asked over its socket, which starts no program. A ph that
/// says it in another way is asked by the 2 commands.
fn from_ph() -> Option<(Vec<J>, Vec<J>, bool)> {
    let known = asks::request("{\"op\":\"state\",\"v\":5}", 10).ok().and_then(|t| json::parse(&t)).filter(|s| matches!((s.get("tabs"), s.get("waiting")), (J::Arr(_), J::Arr(_))) && s.get("tabs").arr().iter().flat_map(|t| t.get("panes").arr()).all(|p| matches!((p.get("name"), p.get("shown")), (J::Str(_), J::Str(_)))));
    let Some(s) = known else {
        let ask = |a: &[&str]| ph().args(a).stdout(std::process::Stdio::piped()).output().ok().filter(|o| o.status.success()).and_then(|o| json::parse(&String::from_utf8_lossy(&o.stdout)));
        // The sessions first: a question that came between the two is not given to one that came after it.
        let (ls, all) = ask(&["ls", "--json"]).zip(ask(&["waiting", "--json"]))?;
        return Some((ls.arr().to_vec(), all.arr().to_vec(), true));
    };
    let pane = |p: &J| {
        let J::Obj(fields) = p else { return J::Null };
        let name = |k: &str| match k {
            "name" => "pane",
            "shown" => "state",
            "msg" => "message",
            "prog" => "program",
            _ => k,
        }.to_string();
        // Its own "state" is another thing than what the lists show.
        J::Obj(fields.iter().filter(|f| f.0 != "state").map(|(k, v)| (name(k), v.clone())).collect())
    };
    let ls: Vec<J> = s.get("tabs").arr().iter().flat_map(|t| t.get("panes").arr()).chain(s.get("unopened").arr()).chain(Some(s.get("popup"))).map(pane).filter(|p| !p.get("pane").str().is_empty()).collect();
    // What waits says it first, and its pane the rest.
    let all = s.get("waiting").arr().iter().map(|w| match (w, ls.iter().find(|p| p.get("pane").str() == w.get("pane").str())) {
        (J::Obj(w), Some(J::Obj(p))) => J::Obj(w.iter().chain(p).cloned().collect()),
        _ => w.clone(),
    });
    let all = all.collect();
    Some((ls, all, !matches!(s.get("looking"), J::Bool(false))))
}

/// All that the list of the work comes from, but for the minutes in it: its pages, the cards, and the sessions that have a piece.
fn work_now(folder: &Path, dir: &Path, work: &str, ls: &[J], looking: bool) -> u64 {
    let mut h = std::collections::hash_map::DefaultHasher::new();
    let inside = |d: &Path| -> Vec<PathBuf> { std::fs::read_dir(d).into_iter().flatten().flatten().map(|f| f.path()).collect() };
    // The pages are in the folders of their workstreams, and those that ended one deeper, in that of their day.
    let mut files = [inside(folder), inside(dir)].concat();
    let below: Vec<PathBuf> = inside(folder).iter().filter(|p| p.is_dir()).flat_map(|p| inside(p)).collect();
    files.extend(below.iter().filter(|p| p.is_dir()).flat_map(|p| inside(p)));
    files.extend(below);
    files.retain(|p| p.to_str().is_some_and(|p| p.ends_with(".md") && p.starts_with(folder.to_str().unwrap_or("-")) || p.ends_with(".json") && !p.ends_with(".answer.json")));
    files.sort();
    files.iter().for_each(|p| (p, p.metadata().ok().and_then(|m| Some((m.modified().ok()?, m.len())))).hash(&mut h));
    ls.iter().filter(|p| work.contains(&format!("\"session\": {}", json::quote(p.get("pane").str())))).for_each(|p| ["pane", "state", "needs", "exit"].iter().for_each(|k| p.get(k).str().hash(&mut h)));
    looking.hash(&mut h);
    h.finish()
}

/// What ph has waiting for the host user goes into a file beside the entries when it changes, and store.py makes rows of it.
#[cfg_attr(test, allow(dead_code))]
fn waiting(dir: PathBuf, store: PathBuf) {
    let (mut last, mut work, mut read) = (String::new(), String::new(), None::<(Instant, u64)>);
    let phantom = dir.parent().unwrap_or(&dir).to_path_buf();
    let folder = phantom.join("work");
    loop {
        let got = from_ph();
        if let Some((ls, all, _)) = &got {
            *SESSIONS.lock().unwrap() = ls.iter().map(|p| (p.get("pane").str().into(), p.get("session").str().into())).collect();
            menus::look(ls, all, || from_ph().map(|g| (g.0, g.1)), |pane| {
                asks::request(&format!("{{\"op\":\"read\",\"v\":5,\"pane\":{}}}", json::quote(pane)), 10).ok().or_else(|| {
                    let o = ph().args(["read", pane]).stdout(std::process::Stdio::piped()).output().ok()?;
                    o.status.success().then(|| String::from_utf8_lossy(&o.stdout).into_owned())
                })
            });
            let row = |w: &J, group: &str| {
                let words: Vec<String> = ["pane", "who", "state", "kind", "message", "about", "yes", "no"].iter().zip(["pane", "who", "state", "kind", "message", "about", "does", "does_no"]).map(|(k, to)| format!("\"{to}\":{}", json::quote(w.get(k).str()))).collect();
                let session = SESSIONS.lock().unwrap().iter().find(|p| p.0 == w.get("pane").str()).map_or(String::new(), |p| p.1.clone());
                format!("{{{},\"session\":{},\"group\":{},\"n\":{},\"waiting_since\":{}}}", words.join(","), json::quote(&session), json::quote(group), w.get("n").num().unwrap_or(0.0), w.get("waiting_since").num().unwrap_or(0.0))
            };
            // ph has a session in its list only after a while. For a card that leads to its tab it counts at once.
            let still = ls.iter().filter(|p| p.get("state").str() == "blocked" || !p.get("needs").str().is_empty());
            let now = format!("[{}]", all.iter().map(|w| row(w, w.get("group").str())).chain(still.map(|p| row(p, "still"))).collect::<Vec<_>>().join(","));
            let new = dir.join(".waiting.new");
            if now != last && std::fs::write(&new, &now).is_ok() && std::fs::rename(&new, dir.join(".waiting")).is_ok() {
                last = now;
                FRESH.store(true, Relaxed);
            }
        }
        // The accepted work, for which work.py reads all of ph's log: 12 seconds after the last time if something has changed, and once a minute for the minutes in it
        // and while nobody looks.
        if folder.is_dir() {
            let (ls, looking) = got.as_ref().map_or((&[][..], true), |g| (&g.0[..], g.2));
            let now = work_now(&folder, &dir, &work, ls, looking);
            if read.is_none_or(|(at, was)| at.elapsed().as_secs() >= if looking && was != now { 11 } else { 60 }) {
                let mut c = std::process::Command::new(python());
                c.arg(store.with_file_name("work.py")).args(["ls", "--json"]).env("PH_DIR", phantom.parent().unwrap_or(&phantom)).stderr(std::process::Stdio::null());
                let new_work = c.output().ok().filter(|o| o.status.success()).map(|o| String::from_utf8_lossy(&o.stdout).into_owned());
                // As it was before the reading: what changed meanwhile is read once more, and so is one that failed.
                read = Some((Instant::now(), if new_work.is_some() { now } else { !now }));
                if let Some(new_work) = new_work.filter(|w| *w != work) {
                    let new = dir.join(".work.new");
                    if std::fs::write(&new, &new_work).is_ok() && std::fs::rename(&new, dir.join(".work")).is_ok() {
                        work = new_work;
                    }
                }
            }
        }
        std::thread::sleep(Duration::from_secs(4));
    }
}

/// What they wrote and picked on a card is on the disk before anything else happens, whatever comes: store.py may be long in coming to it. It
/// goes once store.py has the same, and what is there at a start was cut off. ID.json has the drafts, and ID.sent a message that goes out.
static TYPED: std::sync::Mutex<()> = std::sync::Mutex::new(());
fn typed(dir: &Path, id: &str, kind: &str) -> PathBuf {
    dir.join(".typed").join(format!("{id}.{kind}"))
}
fn write_typed(dir: &Path, id: &str, kind: &str, words: &str) -> std::io::Result<()> {
    let _one = TYPED.lock();
    std::fs::create_dir_all(dir.join(".typed"))?;
    let new = dir.join(".typed").join(format!("{id}.new"));
    std::fs::write(&new, words)?;
    std::fs::rename(new, typed(dir, id, kind))
}
fn has_typed(dir: &Path, id: &str, kind: &str, words: &str) {
    let _one = TYPED.lock();
    if std::fs::read_to_string(typed(dir, id, kind)).is_ok_and(|t| t == words) {
        let _ = std::fs::remove_file(typed(dir, id, kind));
    }
}
fn drop_typed(dir: &Path, id: &str) {
    let _one = TYPED.lock();
    let _ = std::fs::remove_file(typed(dir, id, "json"));
}
/// When store.py wrote down the last draft of this Floor, for each card.
static OURS: std::sync::Mutex<std::collections::BTreeMap<String, u128>> = std::sync::Mutex::new(std::collections::BTreeMap::new());

/// A message that may have gone out, on the disk as ID.doubt: ph did not say, or the Floor ended in between. The card waits for their next key, which
/// leaves out what ph has. If it was a key of this Floor, AWAY is there, and it is written down as soon as ph has it.
struct Doubt {
    record: String,
    away: Option<Away>,
}
impl Doubt {
    /// Whether an answer in it is something else on its card by now.
    fn unlike(&self, e: &Entry) -> bool {
        json::parse(&self.record).is_some_and(|j| !e.unlike(&j).is_empty())
    }
}
/// What goes out behind it: the card as E, on top of RECORD. That one CAME, or nobody knows. AGAIN is that nothing is new, so RECORD itself goes once more.
struct Behind {
    e: Entry,
    record: String,
    came: bool,
    again: bool,
}
const DOUBT: &str = "it may have gone out already, press once more";

/// What the last Floor could not hand over any more. The drafts come first. A message that was on its way is in doubt, and its words are drafts: a file
/// is no key, so nothing in it is written down as sent, whatever ph says of it. Nothing goes out here.
fn cut_off(store: &Path, dir: &Path) -> (HashMap<String, J>, HashMap<String, Doubt>) {
    let (mut rows, mut doubts) = (HashMap::new(), HashMap::new());
    let mut all: Vec<PathBuf> = std::fs::read_dir(dir.join(".typed")).into_iter().flatten().flatten().map(|f| f.path()).collect();
    all.sort_by_key(|f| f.extension().is_some_and(|e| e == "sent"));
    for f in all {
        let (Some(id), Some(kind), Ok(words)) = (f.file_stem().and_then(|s| s.to_str()), f.extension().and_then(|s| s.to_str()), std::fs::read_to_string(&f)) else { continue };
        // The question of a session has no file. Its words wait here until it is asked.
        if kind == "json" && asks::is_row(id) && !dir.join(format!("{id}.json")).exists() {
            rows.extend(json::parse(&format!("{{\"answer\":{words}}}")).map(|j| (id.into(), j)));
            continue;
        }
        if kind == "json" && store_run(store, dir, &["save", id], &words).is_ok() {
            has_typed(dir, id, kind, &words);
        }
        if !matches!(kind, "sent" | "doubt") || json::parse(&words).is_none_or(|j| j.get("id").str().is_empty()) {
            continue;
        }
        if kind == "sent" {
            match store_run(store, dir, &["unsent", id], &words) {
                Ok(said) if said.trim() == "written down" => {
                    has_typed(dir, id, kind, &words);
                    continue;
                }
                Ok(_) => drop(std::fs::rename(&f, typed(dir, id, "doubt"))),
                Err(_) => {}
            }
        }
        doubts.insert(id.to_string(), Doubt { record: words, away: None });
    }
    (rows, doubts)
}

/// What came back without proof of a key and was not sent since, also before this start. That of a card that is gone goes too.
fn no_proofs(dir: &Path) -> HashMap<String, String> {
    let all = std::fs::read_dir(dir.join(".typed")).into_iter().flatten().flatten().map(|f| f.path()).filter(|f| f.extension().is_some_and(|e| e == "unproved"));
    all.filter_map(|f| {
        let id = f.file_stem()?.to_str()?.to_string();
        if !asks::is_row(&id) && !dir.join(format!("{id}.json")).exists() {
            let _ = std::fs::remove_file(&f);
            return None;
        }
        Some((id, std::fs::read_to_string(&f).ok()?))
    })
    .collect()
}

/// Which one is next. What they send goes before all drafts, since ph looks for their key and only for some seconds. But first comes what they
/// wrote on that same card, which goes out with it. The drafts go before a new reading of the list.
fn next(queue: &VecDeque<Job>) -> usize {
    let Some(sent) = queue.iter().position(|j| !matches!(j, Job::Save(..) | Job::List(..))) else {
        return queue.iter().position(|j| matches!(j, Job::Save(..))).unwrap_or(0);
    };
    queue.iter().take(sent).position(|j| matches!((j, &queue[sent]), (Job::Save(a, _), Job::Send(b, _) | Job::Back(b, _) | Job::Again(b, ..)) if a == b)).unwrap_or(sent)
}

/// What is written goes through store.py, beside the board: no key waits for Python.
fn worker(rx: mpsc::Receiver<Job>, store: PathBuf, dir: PathBuf, pending: Arc<AtomicUsize>, errs: mpsc::Sender<(String, Result<(), String>)>, lists: mpsc::Sender<(u64, String)>, replies: mpsc::Sender<asks::Reply>) {
    let mut queue: VecDeque<Job> = VecDeque::new();
    // The cards of which the disk did not take the last words: an answer never goes out without them.
    let mut lacks = std::collections::HashSet::new();
    loop {
        if queue.is_empty() {
            match rx.recv() {
                Ok(j) => queue.push_back(j),
                Err(_) => return,
            }
        }
        queue.extend(rx.try_iter());
        let Some(job) = queue.remove(next(&queue)) else { continue };
        // There is a draft for each letter, and one with a newer draft behind it is old. So is a reading of the list with anything behind it.
        let stale = match &job {
            Job::Save(a, _) => queue.iter().find(|j| matches!(j, Job::Save(b, _) | Job::Send(b, _) | Job::Back(b, _) | Job::Again(b, ..) if a == b)).is_some_and(|j| matches!(j, Job::Save(..))),
            Job::List(..) => !queue.is_empty(),
            _ => false,
        };
        let done = match &job {
            _ if stale => Ok(String::new()),
            Job::Save(id, answer) => store_run(&store, &dir, &["save", id], answer).inspect(|at| {
                if let (Ok(mut ours), Ok(at)) = (OURS.lock(), at.trim().parse()) {
                    ours.insert(id.clone(), at);
                }
                has_typed(&dir, id, "json", answer);
            }),
            // What went out from here has its words with it.
            Job::Send(id, keys) if lacks.contains(id) && json::parse(keys).is_none_or(|j| j.get("id").str().is_empty()) => Err("the disk did not take your words".into()),
            Job::Send(id, keys) => store_run(&store, &dir, &["send", id], keys).map(|_| String::new()).inspect(|_| has_typed(&dir, id, "sent", keys)),
            Job::Tell(_, name, text) => store_run(&store, &dir, &["tell"], text).map(|_| name.clone()),
            Job::Back(id, record) => store_run(&store, &dir, &["unsent", id], record).inspect(|_| has_typed(&dir, id, "sent", record)),
            Job::Again(id, ..) => store_run(&store, &dir, &["again", id], ""),
            Job::List(n, rows) => store_run(&store, &dir, &[&["cards"][..], &rows.iter().flat_map(|r| std::iter::once("rows").chain(r.iter().map(String::as_str))).collect::<Vec<_>>()].concat(), "").inspect(|all| {
                drop(lists.send((*n, all.clone())));
                FRESH.store(true, Relaxed);
            }),
        };
        if let (Job::Save(id, _), false) = (&job, stale) {
            if done.is_err() { lacks.insert(id.clone()) } else { lacks.remove(id) };
        }
        match (&job, done) {
            (Job::Save(id, _), done) if !stale => drop(errs.send((id.clone(), done.map(drop)))),
            (Job::Send(id, _) | Job::Tell(id, _, _), done) if !id.is_empty() => drop(replies.send(asks::Reply::Job(id.clone(), done))),
            (Job::Again(_, line, name), Ok(_)) => drop(replies.send(asks::Reply::Again(line.clone(), name.clone()))),
            (_, Err(e)) => drop(errs.send((String::new(), Err(e)))),
            _ => {}
        }
        pending.fetch_sub(1, Relaxed);
        #[cfg(test)]
        clock::news();
    }
}

pub fn now() -> f64 {
    clock::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0.0, |d| d.as_secs_f64())
}

fn age(asked: f64) -> String {
    let s = (now() - asked).max(0.0);
    if s < 3600.0 { format!("{} min", (s / 60.0) as i64) } else if s < 48.0 * 3600.0 { format!("{} h", (s / 3600.0) as i64) } else { format!("{} d", (s / 86400.0) as i64) }
}

fn clock(t: f64) -> String {
    let at = |t: f64| {
        let t = t as libc::time_t;
        // SAFETY: a tm is plain data that the call fills.
        unsafe {
            let mut tm: libc::tm = std::mem::zeroed();
            libc::localtime_r(&t, &mut tm);
            tm
        }
    };
    let (tm, today) = (at(t), at(now()));
    if (tm.tm_yday, tm.tm_year) == (today.tm_yday, today.tm_year) {
        return format!("{:02}:{:02}", tm.tm_hour, tm.tm_min);
    }
    let month = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][tm.tm_mon.clamp(0, 11) as usize];
    format!("{} {month} {:02}:{:02}", tm.tm_mday, tm.tm_hour, tm.tm_min)
}

/// The metrics are asked whether they can run here.
fn can() -> Option<(std::process::Child, Instant)> {
    use std::process::{Command, Stdio};
    let path = std::env::var_os("BOARD_METRICS").filter(|p| !p.is_empty())?;
    Command::new(path).arg("can").stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null()).spawn().ok().map(|c| (c, Instant::now()))
}

/// The command that opens the metrics in the place of the Floor.
fn metrics() -> Option<String> {
    std::env::var("BOARD_METRICS").ok().map(|m| format!("'{}' floor", m.replace('\'', "'\\''")))
}

/// An answer that is on its way: since when, and where its card stood, for the case that it does not go out.
#[derive(Default, Clone)]
struct Away {
    at: f64,
    was: (String, bool),
    what: String,
    /// The question that it answers. The row of a session can have the next one before ph has said that it arrived.
    mark: String,
    /// For a card and a ph that knows IDs: its ID, and what is on the disk until store.py has written it down (Entry::record).
    name: String,
    record: String,
    /// Its session has it, and only the phantom has not. And ph has all of it, so it never goes out again.
    entered: bool,
    has: bool,
    /// All that is known of it comes from files, so its yes or no wants its own key again.
    filed: bool,
}

/// Letters that follow each other this quickly are a word and no keys.
const WORD: Duration = Duration::from_millis(300);
/// How long C-a lights the buttons without another key.
const LIT: Duration = Duration::from_secs(5);
/// An answer counts for what has stood on the screen for so long.
const STOOD: Duration = Duration::from_millis(300);
/// A click counts for what the pointer has moved to, or for what has stood under it for so long.
const RESTED: Duration = Duration::from_secs(1);
/// The ends of a line as Python has them.
const ENDS: [char; 10] = ['\n', '\r', '\u{b}', '\u{c}', '\u{1c}', '\u{1d}', '\u{1e}', '\u{85}', '\u{2028}', '\u{2029}'];
/// Words on a card that have less room than this are left out: of them only 3 dots would stand there.
const LEAST: f64 = 32.0;
/// The questions that they moved down to Open, one a line.
const LOW: &str = ".low";
const LOOK: &str = "look again, then press once more";
/// On a card that is read while its question goes.
const OVER: &str = "This question is over. The card stays until you close it";
/// The same where words on it are not sent: it stays in the list then.
const OVER_WORDS: &str = "This question is over. The card stays until your words are sent or taken away";
/// What a plain y, n or o says on a card. ph keeps the first C-a, and passes on the second.
const GUARD: &str = "Nothing was answered: C-a C-a, and then y, n or Enter";

#[derive(Default)]
struct Typed {
    last: Option<(Instant, String)>,
    /// How many different ones came in a row, and whether one of them is a key of the board.
    n: usize,
    key: bool,
    /// A key that cannot be taken back, until it is clear that no word goes on behind it.
    held: Option<(Instant, String)>,
    /// They are a word: all that come right behind it belong to it.
    word: bool,
}

/// A key at the foot: its name, what it does, what a click on it presses, and how soon it goes when the window is too narrow: the lowest first.
type Key = (&'static str, String, &'static str, u8);
/// The last row: what it says, its picture, where each key in it can be clicked, and the words of those that have room.
type Foot = (String, Rc<Canvas>, Vec<(f64, f64, &'static str)>, String);

struct App {
    tty: Tty,
    /// The part of the window that the board has: no wider than a page reads well.
    size: Size,
    /// The columns that are left free before it, in a wide window.
    left: usize,
    theme: Theme,
    dir: PathBuf,
    entries: Vec<Entry>,
    // The pictures: what a row shows, the number of its picture and when it was last in view.
    pics: HashMap<u64, (u32, u64)>,
    /// Those of them that show something selected.
    picked: std::collections::HashSet<u32>,
    next: u32,
    stamp: u64,
    tmp: PathBuf,
    old: Vec<(Instant, PathBuf)>,
    out: String,
    after: String,
    last: Vec<Row>,
    made: bool,
    uid: Cell<u64>,
    // The overview: its canvas, the entry and place of each of its rows, and how high it is.
    /// Of each row also where its title is: the middle of it, and how large.
    over: Option<(Rc<Canvas>, Vec<Listed>, f64)>,
    /// Its buttons for yes and no.
    over_hits: Vec<(Rect, usize, &'static str)>,
    sel: usize,
    /// Cards, or lines: the key v, and kept for the next start.
    cards: bool,
    /// Whether all that is in progress is shown: Tab, and kept for the next start. What waits for them is always all there.
    wide: bool,
    /// The questions that were moved down, by their marks (LOW).
    low: Vec<String>,
    /// The work is on the screen and not the floor, and which entry was chosen on the other one.
    at_work: bool,
    /// The one workstream that is shown of it, by Tab. Empty is all.
    tag: String,
    other: String,
    otop: f64,
    otop_to: i64,
    /// Where the list was when an entry opened.
    list_top: i64,
    osel: f64,
    foot: Option<Foot>,
    /// The same on an open card, and whether the last key went to a link.
    card_foot: Option<Foot>,
    linked: bool,
    /// The letters that come one right after the other outside of a comment (words).
    typed: Typed,
    /// The foot of the reader as it was written last, and where the cursor is in it.
    line: (String, Option<usize>),
    head: Option<Head>,
    /// The yes or no of entries, by what they show: the picture and how high it is.
    yes: HashMap<String, (Rc<Canvas>, f64, Hits)>,
    /// The head without its title, and the title, for the way between the list and an entry.
    bare: Option<(String, Rc<Canvas>, Title)>,
    open: Option<Open>,
    /// What Tab has chosen in it.
    at: At,
    /// The entry that comes after this one is sent, ready beforehand, and its head.
    spare: (Option<Open>, Option<Head>),
    /// An entry is on the screen, and not the overview.
    entry: bool,
    /// Since when the buttons of a card show their keys, by C-a: the next key answers, or ends it.
    lit: Option<Instant>,
    /// The letters that ph was told last, and the way there.
    named: (String, Option<mpsc::Sender<String>>),
    /// Whether the keys were drawn for one C-a.
    one: bool,
    /// The IDs of all cards, as they were written down last.
    ids: String,
    trans: Option<Trans>,
    /// The line of the page one was at in each entry.
    places: HashMap<String, usize>,
    says: String,
    moved: Instant,
    jobs: Option<mpsc::Sender<Job>>,
    /// What the last Floor had on the questions of sessions and did not send, until each is asked here.
    cut_rows: HashMap<String, J>,
    /// The words that the file of each such question had when this Floor last read or wrote it: by them it knows what another Floor did there.
    row_words: HashMap<String, Vec<(String, String)>>,
    pending: Arc<AtomicUsize>,
    errs: mpsc::Receiver<(String, Result<(), String>)>,
    /// The cards of which the disk did not take the last words, and since when. They are only here, and are written again.
    unsaved: HashMap<String, Instant>,
    /// The comments that were typed here, by card and words.
    own: std::collections::HashSet<(String, String)>,
    lists: mpsc::Receiver<(u64, String)>,
    /// How much was written so far, what the files were like when they were read last, and a list that waits.
    written: u64,
    files: u64,
    news: Option<J>,
    /// When somebody else wrote the answer of each card last.
    theirs: HashMap<String, u128>,
    /// How much had been written when it was read.
    read_at: u64,
    /// What Claude Code asks now, whether the list has it yet, and the one that is open.
    asks: Vec<asks::Ask>,
    asks_due: bool,
    /// What the menus in the tabs ask, and the words of a session that ph asks about too: its pane, whose they are, and they.
    menus: menus::Read,
    said_there: Vec<(String, String, String)>,
    answered: Vec<String>,
    /// The words of the phantom for them, what of both was seen last, and the cards that show all of their question.
    words: Vec<asks::Words>,
    asked: String,
    /// The questions of sessions that wait, as store.py had them last.
    rows: Option<Vec<String>>,
    wholes: std::collections::HashSet<String>,
    /// ph can enter an answer in a session, and why it did not take the last one of an entry.
    enters: bool,
    refused: Option<(String, String)>,
    /// The answers that are on their way, and since when. What comes back of them, and what is written once a session has its words.
    away: HashMap<String, Away>,
    doubts: HashMap<String, Doubt>,
    /// The lines in .wrote of answers that came back, until their cards have the words again.
    returns: std::collections::HashSet<String>,
    /// What came back without proof of a key, by its card.
    unproved: HashMap<String, String>,
    replies: (mpsc::Sender<asks::Reply>, mpsc::Receiver<asks::Reply>),
    later: HashMap<String, Job>,
    /// What ph says of the answers, and how often one was refused.
    states: asks::Answers,
    /// Answers to questions of agents that ph has pressed, until something has come of them.
    given: HashMap<String, asks::Given>,
    tries: HashMap<String, u32>,
    /// Which session each card and row is for: what it asked, the mark of that question, and the ID of the session that was in its pane then.
    whose: HashMap<String, (String, String, String)>,
    /// The program behind the key m, and whether ph has us beside the phantom, where nobody closes us.
    graph: Option<String>,
    /// The screen that says how the sessions do now, a program of its own. bin/board looks where it is.
    metrics: Option<String>,
    /// It is asked at the start whether it can run, since it needs an engine too. Until it says yes its key is not there.
    can: Option<(std::process::Child, Instant)>,
    /// How often they did not answer in time, and when they are asked again: on a full Mac they are only slow.
    slow: (u32, Option<Instant>),
    /// The row of keys as it stands there, and whether all keys are shown in place of the screen.
    row_was: String,
    helping: bool,
    /// The map or the metrics, if the keys were asked for there.
    asked_from: String,
    beside: bool,
    /// The card that asks whether its yes or its comment is meant, and whether the next card comes then.
    /// The strip at the very top.
    pace: pace::Pace,
    state_file: Option<PathBuf>,
    /// What stood in .shown.txt last.
    shown: String,
    on: OnScreen,
    pointer: Option<(f64, f64)>,
    /// A line for each key and click that answers, on its way to .pressed.
    pressed: Option<mpsc::Sender<String>>,
    /// What each picture shows, in words (screens.rs).
    #[cfg(test)]
    seen: HashMap<u32, (screens::Shown, u64)>,
}

/// What was drawn last: how the screen is laid out, and each card of the list, or the open one.
struct OnScreen {
    place: String,
    cards: Vec<Drawn>,
    since: Instant,
    /// How far the questions of the open card have gone out at the top.
    up: i64,
    pointer: Option<(f64, f64)>,
    /// When no key was waiting last: each one from now on is for what stood there then.
    quiet: Instant,
    /// The row with the mark has gone, and the mark is on another one.
    moved: bool,
}

/// A card as it was drawn: its ID, what it asks, its title and its row, since when it stands there like that, and where the pointer was then.
struct Drawn {
    is: (String, String, String, i64),
    since: Instant,
    pointer: Option<(f64, f64)>,
}

static RESIZED: AtomicBool = AtomicBool::new(false);
/// A helper has something new for the list: it is looked at now, and not at the next full second.
static FRESH: AtomicBool = AtomicBool::new(false);
/// The panes and the IDs of the sessions in them, as ph said last.
static SESSIONS: std::sync::Mutex<Vec<(String, String)>> = std::sync::Mutex::new(Vec::new());
static STOP: AtomicBool = AtomicBool::new(false);

extern "C" fn on_signal(s: libc::c_int) {
    if s != libc::SIGINT {
        if s == libc::SIGWINCH { &RESIZED } else { &STOP }.store(true, Relaxed);
    }
}

/// The screen of its own, the mouse in pixels, pastes and kitty keys, and all of it back.
const BEGIN: &str = "\x1b[?1049h\x1b[?25l\x1b[?1002h\x1b[?1003h\x1b[?1006h\x1b[?1016h\x1b[?2004h\x1b[>1u";
const END: &str = "\x1b[<u\x1b[?2004l\x1b[?1016l\x1b[?1006l\x1b[?1003l\x1b[?1002l\x1b[?25h\x1b[?1049l";

fn in_order(all: &J, dir: &Path) -> Vec<Entry> {
    let mut entries: Vec<Entry> = all.arr().iter().map(Entry::read).collect();
    sorted(&mut entries, dir);
    entries
}

/// The one order of all that waits for them is in .order (store.py), and the sections are made out of it here: the first five that wait are the
/// Top 5, then comes what is blocking among the rest, then the rest. So when one has its answer the next one is up in the same moment. What has no
/// place yet begins right behind the first five.
fn sorted(entries: &mut [Entry], dir: &Path) {
    let order = std::fs::read_to_string(dir.join(ORDER)).unwrap_or_default();
    let (mut here, new): (Vec<&Entry>, Vec<&Entry>) = entries.iter().filter(|e| e.state == "open" && !e.past_asking()).partition(|e| order.lines().any(|l| l == e.id));
    here.sort_by_key(|e| (e.low, order.lines().position(|l| l == e.id)));
    let at = FEW.min(here.iter().filter(|e| !e.low).count());
    here.splice(at..at, new);
    let here: Vec<String> = here.iter().map(|e| e.id.clone()).collect();
    entries.iter_mut().for_each(|e| {
        let behind = if e.state == "open" && e.past_asking() { FEW + here.len() + 1 } else { 0 };
        e.top = here.iter().position(|i| *i == e.id).map_or(behind, |n| n + 1);
    });
    // In progress what they answered last stands first, and what is on its way before that: so an answer is in sight when it has left what waits.
    let late = |e: &Entry| if e.group() == 3 { e.wrote } else { 0.0 };
    entries.sort_by(|a, b| (a.group(), a.top, !a.away).cmp(&(b.group(), b.top, !b.away)).then(late(b).total_cmp(&late(a))).then(a.asked.total_cmp(&b.asked)));
}

#[cfg_attr(test, allow(unreachable_code))]
pub fn run(mut tty: Tty, store: PathBuf, dir: PathBuf, size: Size) -> Result<(), String> {
    for s in [libc::SIGWINCH, libc::SIGHUP, libc::SIGTERM, libc::SIGINT] {
        // SAFETY: the handler only sets a flag.
        unsafe { libc::signal(s, on_signal as *const () as libc::sighandler_t) };
    }
    // What an earlier start wrote down there is old by now, and a card may end by it.
    let _ = std::fs::remove_file(dir.join(".waiting"));
    let (cut_rows, doubts) = cut_off(&store, &dir);
    let unproved = no_proofs(&dir);
    let all = json::parse(&store_run(&store, &dir, &["cards"], "")?).ok_or("store.py gave no JSON")?;
    let entries = in_order(&all, &dir);
    // The pictures of a board that was killed are still there.
    for d in std::fs::read_dir(std::env::temp_dir()).into_iter().flatten().flatten() {
        let pid = d.file_name().to_str().and_then(|n| n.strip_prefix("board-")?.parse::<i32>().ok());
        // SAFETY: signal 0 only asks whether there is such a process.
        if pid.is_some_and(|p| unsafe { libc::kill(p, 0) } != 0) {
            let _ = std::fs::remove_dir_all(d.path());
        }
    }
    let tmp = std::env::temp_dir().join(format!("board-{}", std::process::id()));
    std::fs::create_dir_all(&tmp).map_err(|e| format!("{}: {e}", tmp.display()))?;
    let (jobs, rx) = mpsc::channel();
    let (err_tx, errs) = mpsc::channel();
    let (rep_tx, rep_rx) = mpsc::channel();
    let (list_tx, lists) = mpsc::channel();
    let pending = Arc::new(AtomicUsize::new(0));
    let w = {
        let (pending, dir, store, replies) = (pending.clone(), dir.clone(), store.clone(), rep_tx.clone());
        std::thread::spawn(move || worker(rx, store, dir, pending, err_tx, list_tx, replies))
    };
    #[cfg(not(test))]
    clock::spawn(find_python);
    let (press_tx, presses) = mpsc::channel();
    let p = {
        let file = dir.join(".pressed");
        std::thread::spawn(move || write_pressed(presses, file))
    };
    asks::ready();
    let enters = asks::enters();
    #[cfg(not(test))]
    if std::env::var_os("PH_NOTES").is_some() {
        let (dir, store) = (dir.clone(), store.clone());
        std::thread::spawn(move || waiting(dir, store));
    }
    tty.write(BEGIN);
    let theme = Theme { lead: page::lead() };
    let cards = !std::fs::read_to_string(dir.join(".view")).is_ok_and(|v| v.trim() == "lines");
    let kept = std::fs::read_to_string(dir.join(".wide")).unwrap_or_default();
    let low = std::fs::read_to_string(dir.join(LOW)).unwrap_or_default().lines().map(String::from).collect();
    let pace = pace::Pace::new(&dir);
    tty.write("\x1b[2J");
    let mut a = App {
        pace, tty, size, left: 0, theme, dir, entries, pics: HashMap::new(), picked: Default::default(), next: 1, stamp: 0, tmp, old: Vec::new(), out: String::new(), after: String::new(), last: Vec::new(), made: false, uid: Cell::new(1),
        at_work: false, tag: String::new(), other: String::new(), lit: None, named: (String::new(), asks::letters()), one: false, ids: String::new(), card_foot: None, linked: false, over: None, over_hits: Vec::new(), sel: 0, cards, wide: kept.trim() == "all", low, otop: 0.0, otop_to: 0, list_top: 0, osel: 0.0, foot: None, typed: Typed::default(), line: (String::new(), None), head: None, yes: HashMap::new(), bare: None, open: None, at: At::Page, spare: (None, None), entry: false, trans: None, places: HashMap::new(), says: String::new(), moved: Instant::now(),
        jobs: Some(jobs), cut_rows, row_words: HashMap::new(), pending, errs, unsaved: HashMap::new(), own: Default::default(), theirs: HashMap::new(), lists, away: HashMap::new(), doubts, unproved, returns: Default::default(), replies: (rep_tx, rep_rx), later: HashMap::new(), states: asks::Answers::default(), given: HashMap::new(), tries: HashMap::new(), whose: HashMap::new(), written: 0, files: 0, news: None, read_at: 0, asks: Vec::new(), asks_due: false, menus: Vec::new(), said_there: Vec::new(), answered: Vec::new(), words: Vec::new(), asked: String::new(), rows: None, wholes: Default::default(), enters, refused: None,
        graph: std::env::var("PH_GRAPH").ok().filter(|g| !g.trim().is_empty()), metrics: None, can: can(), slow: (0, None), row_was: String::new(), helping: false, asked_from: String::new(), beside: std::env::var_os("PH_NOTES").is_some(), state_file: std::env::var_os("BOARD_STATE").map(PathBuf::from), shown: String::new(),
        on: OnScreen { place: String::new(), cards: Vec::new(), since: Instant::now(), up: 0, pointer: None, quiet: Instant::now(), moved: false }, pointer: None, pressed: Some(press_tx),
        #[cfg(test)]
        seen: HashMap::new(),
    };
    a.doubted();
    a.fit_in(size);
    a.osel = a.osel_to();
    #[cfg(test)]
    return ground::made(a, w, p);
    let end = a.run();
    // What they sent last is on its way: ph has some seconds to say that it has it.
    let end_by = Instant::now() + Duration::from_secs(4);
    while a.away.values().any(|w| !w.record.is_empty() && !w.has) && Instant::now() < end_by {
        a.hear_replies();
        std::thread::sleep(Duration::from_millis(20));
    }
    // What he wrote last is on its way to the file: wait for it.
    (a.jobs, a.pressed) = (None, None);
    let _ = w.join();
    let _ = p.join();
    let gone: String = a.pics.values().map(|p| term::delete(p.0)).collect();
    a.tty.write(&(gone + END));
    let _ = std::fs::remove_dir_all(&a.tmp);
    end
}

impl App {
    /// A unit of the page in pixels, the width of the screen and the height of a row.
    fn dims(&self) -> (f64, f64, f64) {
        (self.size.unit(), (self.size.cols * self.size.cell.0) as f64, self.size.cell.1 as f64)
    }
    fn blank(&self) -> Sheet {
        Sheet::new(self.size.unit(), self.theme)
    }
    fn keep(&self, md: Sheet) -> Rc<Canvas> {
        self.uid.set(self.uid.get() + 1);
        Rc::new(Canvas { uid: self.uid.get(), md })
    }
    // ---- pictures ----

    /// The picture of a row that shows these parts of these canvases, with these colours over it.
    fn pict(&mut self, parts: &[(Rc<Canvas>, f64, f64, f64)], tints: &[(Rect, Rgb)]) -> u32 {
        self.pict_with(parts, tints, None)
    }
    /// The same, with the title over it: from the left, from the top of the row, and how large.
    fn pict_with(&mut self, parts: &[(Rc<Canvas>, f64, f64, f64)], tints: &[(Rect, Rgb)], title: Option<(f64, f64, f64)>) -> u32 {
        let mut h = std::collections::hash_map::DefaultHasher::new();
        for p in parts {
            (p.0.uid, (p.1 * 4.0).round() as i64, p.2 as i64, p.3 as i64).hash(&mut h);
        }
        for t in tints {
            (t.0.x as i64, t.0.y as i64, t.0.w as i64, t.0.h as i64, t.1).hash(&mut h);
        }
        if let Some(t) = title {
            (t.0 as i64, t.1 as i64, (t.2 * 1000.0) as i64).hash(&mut h);
        }
        let key = h.finish();
        if let Some(p) = self.pics.get_mut(&key) {
            p.1 = self.stamp;
            return p.0;
        }
        // A check reads what a picture shows in words (screens.rs), and it is painted only where the check wants its number.
        #[cfg(not(test))]
        let px = self.painted(parts, tints, title);
        #[cfg(test)]
        let px = if screens::PAINTS.load(Relaxed) { self.painted(parts, tints, title) } else { Vec::new() };
        #[cfg(test)]
        self.seen.insert(self.next, (screens::shown(parts, tints, title, self.size.cell.1 as f64), screens::sum(&px)));
        self.store(key, px)
    }
    fn painted(&self, parts: &[(Rc<Canvas>, f64, f64, f64)], tints: &[(Rect, Rgb)], title: Option<(f64, f64, f64)>) -> Vec<u8> {
        let wide = self.size.cols * self.size.cell.0;
        let refs: Vec<(&Sheet, f64, f64, f64)> = parts.iter().map(|p| (&p.0.md, p.1, p.2, p.3)).collect();
        let mut px = compose(wide, self.size.cell.1, &refs);
        for t in tints {
            tint(&mut px, wide, &t.0, t.1);
        }
        if let (Some(t), Some(b)) = (title, &self.bare) {
            b.2.over(&mut px, wide, (t.0, t.1), t.2);
        }
        straight(&mut px);
        px
    }

    fn store(&mut self, key: u64, px: Vec<u8>) -> u32 {
        let (wide, high) = (self.size.cols * self.size.cell.0, self.size.cell.1);
        let id = self.next;
        self.next += 1;
        let file = self.tmp.join(format!("{id}.rgba"));
        #[cfg(test)]
        drop(px);
        #[cfg(not(test))]
        if let Err(e) = std::fs::write(&file, px) {
            self.says = format!("cannot write a picture: {e}");
        }
        self.out += &format!("\x1b_Ga=T,U=1,t=f,f=32,s={wide},v={high},i={id},c={},r=1,q=2;{}\x1b\\", self.size.cols, b64(file.to_string_lossy().as_bytes()));
        // ph sends a picture to its window only when it comes into view, and again when it comes back: its file stays as long as we may show it.
        self.pics.insert(key, (id, self.stamp));
        self.made = true;
        id
    }

    /// A row of one canvas.
    fn plain(&mut self, c: &Rc<Canvas>, y: f64) -> u32 {
        let ch = self.size.cell.1 as f64;
        self.pict(&[(c.clone(), y, 0.0, ch)], &[])
    }

    /// The mark of what is chosen, as far as it is in the row that begins at y.
    fn mark(&self, at: (f64, f64), y: f64, c: Rgb) -> Vec<(Rect, Rgb)> {
        let (u, w, ch) = self.dims();
        if at.0 >= y + ch || at.0 + at.1 <= y || at.1 <= 0.0 {
            return Vec::new();
        }
        let r = Rect { x: 14.0 * u, y: (at.0 - y).round(), w: w - 28.0 * u, h: at.1.round() };
        vec![(Rect { w: 3.0 * u, ..r }, c)]
    }

    // ---- the overview ----

    fn overview(&mut self) -> (Rc<Canvas>, f64) {
        if let Some((c, _, high)) = &self.over {
            return (c.clone(), *high);
        }
        if self.at_work {
            return self.work_drawn();
        }
        // What is chosen is never out of sight.
        if self.hidden(self.sel) && self.entries[self.sel].group() < LIST {
            self.wide = true;
        }
        let (u, w, ch) = self.dims();
        let mut m = self.blank();
        let (left, right) = (30.0 * u, w - 30.0 * u);
        m.words("\u{3c6}antom Floor", 23.0, WHITE, true, (left, ch * 0.55), w, ch * 1.4, true);
        let narrow = self.size.cols < 95;
        let names = [("Top 5", self.theme.lead[1]), ("blocking", ORANGE), ("open", self.theme.lead[0]), ("in progress", self.theme.lead[1])];
        let count = |g: usize| self.entries.iter().filter(|e| e.group() == g).count();
        let of = |f: fn(&Entry) -> bool| self.entries.iter().filter(|e| f(e)).count();
        let mut sum = vec![(of(|e| e.group() < 3 && e.holds), "blocking"), (of(|e| e.group() < 3 && !e.holds), "open")];
        if self.size.cols >= 75 {
            sum.push((count(3), "in progress"));
        }
        let sum: Vec<String> = sum.iter().filter(|s| s.0 > 0).map(|s| format!("{} {}", s.0, s.1)).collect();
        m.one(&self.beside("\u{3c6}antom Floor", sum), 12.0, DIM, false, (right, ch * 0.75), w * 0.6, ch, true);
        let (mut y, mut rows, mut hits) = (ch * 2.0, Vec::new(), Vec::new());
        if (0..LIST).all(|g| count(g) == 0) {
            m.one("Nothing waits for you.", 15.5, DIM, false, (left, y + ch), w, ch * 2.0, false);
            y += ch * 3.0;
        }
        for (g, (name, colour)) in names.iter().enumerate() {
            if count(g) == 0 {
                continue;
            }
            let mut wide = m.one(&name.to_uppercase(), 10.5, *colour, true, (left, y + ch * 0.9), w, ch, false);
            if g > 0 {
                wide += 8.0 * u + m.one(&count(g).to_string(), 10.5, *colour, false, (left + wide + 8.0 * u, y + ch * 0.9), w, ch, false);
            }
            m.fill(Rect { x: left + wide + 12.0 * u, y: y + ch * 1.4, w: right - left - wide - 12.0 * u, h: u }, LINE, 0.0);
            y += ch * 2.0;
            let colour = &if g == 0 { self.theme.lead[0] } else { *colour };
            for (i, e) in self.entries.iter().enumerate().filter(|(i, e)| e.group() == g && !self.hidden(*i)) {
                let colour = if e.holds { &ORANGE } else { colour };
                if self.cards {
                    let high = self.card(&mut m, e, *colour, y, &mut |r, k| hits.push((r, i, k)));
                    rows.push(Listed { e: i, y, high, title: (left + 12.0 * u, y + 32.2 * u, 15.5) });
                    y += high;
                    continue;
                }
                m.one("\u{25cf}", 8.0, *colour, true, (left + 6.0 * u, y), 40.0 * u, ch * 2.0, false);
                let soft = (160, 142, 214);
                let (n, new) = (e.notes.len() + e.whole.len(), e.drafts());
                let says = if new > 0 && !e.doubt && e.no_proof().is_none() { format!("{new} {}", e.to_send()) } else if let Some(mine) = e.mine() { self.brief(mine) } else if n > 0 { many(n) } else { String::new() };
                let loud = if new > 0 { self.theme.lead[2] } else { DIM };
                // From the right: how long, whose, and what he wrote or his yes or no. The title has all that is left.
                let mut end = right - 6.0 * u;
                // Three signs name it, at the end of its row as at the top right of its page.
                m.one(&format!("#{}", e.short), 12.5, self.theme.lead[1], true, (end, y), 44.0 * u, if narrow { 19.0 * u } else { ch * 2.0 }, true);
                end -= 38.0 * u;
                // In half a window it stands beside the title, over the buttons.
                let long = self.aged(&mut m, e, 12.5, if e.holds { ORANGE } else { DIM }, (end, y), if narrow { 19.0 * u } else { ch * 2.0 });
                // In a wide window the score has a column too, or the project and the buttons would stand elsewhere in each row.
                end -= (if narrow { 64.0 } else { 134.0 } * u).max(long + 12.0 * u);
                if !narrow {
                    m.one(&e.project, 12.5, soft, false, (end, y), 130.0 * u, ch * 2.0, true);
                    end -= 140.0 * u;
                }
                let mut below = right - 6.0 * u;
                if e.asks() {
                    for (k, word, yes) in [("n", "no", false), ("y", "yes", true)] {
                        // In half a window the title has the whole first line, and they are under it.
                        let r = if narrow { Rect { x: below - 38.0 * u, y: y + 17.5 * u, w: 38.0 * u, h: 15.0 * u } } else { Rect { x: end - 42.0 * u, y: y + ch - 10.0 * u, w: 42.0 * u, h: 20.0 * u } };
                        let on = matches!(e.all_said(), Some((s, _)) if s == yes);
                        let ink = if yes { GREEN } else { self.theme.lead[2] };
                        m.fill(r, if on { ink } else { (62, 52, 96) }, r.h / 2.0);
                        m.one(word, if narrow { 10.0 } else { 11.5 }, if on { DARK } else { SOFT }, true, (r.x + if yes { 11.0 } else { 13.5 } * u, r.y), r.w, r.h, false);
                        hits.push((if narrow { r } else { Rect { y, h: ch * 2.0, ..r } }, i, k));
                        *if narrow { &mut below } else { &mut end } -= if narrow { 43.0 } else { 48.0 } * u;
                    }
                } else if !narrow && !says.is_empty() {
                    end -= m.one(&says, 12.5, loud, new > 0, (end, y), 110.0 * u, ch * 2.0, true) + 12.0 * u;
                }
                // A second line under the title: what the yes does, and in a narrow window what has no column there.
                let mut under: Vec<String> = Vec::new();
                match e.answered() {
                    _ if e.yes.is_empty() => {}
                    None => under.push(format!("yes: {}", e.yes_does())),
                    Some((says, _)) => under.push(says),
                }
                if !e.label().is_empty() {
                    under.insert(0, e.label());
                }
                if g == 0 {
                    under.insert(0, e.tag().into());
                }
                if narrow {
                    under.insert(if g == 0 { 1 } else { 0 }, e.project.clone());
                    if !says.is_empty() && (new > e.picks() || e.mine().is_some()) {
                        under.push(says);
                    }
                }
                let (x, wide) = (left + 28.0 * u, (end - 12.0 * u - left - 28.0 * u).max(60.0 * u));
                let ink = SOFT;
                let mid = if under.is_empty() { (y + ch, 15.5) } else { (y + 10.0 * u, 15.0) };
                if under.is_empty() {
                    m.one(&e.headline(), 15.5, ink, e.holds, (x, y), wide, ch * 2.0, false);
                } else {
                    m.one(&e.headline(), 15.0, ink, e.holds, (x, y + 1.0 * u), wide, 18.0 * u, false);
                    m.one(&under.join("   \u{b7}   "), 11.0, if new > 0 { loud } else { DIM }, false, (x, y + 18.0 * u), if narrow { below - x - 8.0 * u } else { wide }, 13.0 * u, false);
                }
                rows.push(Listed { e: i, y, high: ch * 2.0, title: (x, mid.0, mid.1) });
                y += ch * 2.0;
            }
            // Only of what is in progress: how many more there are, and the way to them and back.
            if g == PROGRESS && count(g) > FEW {
                let first = self.first(g);
                let unsent = (first + FEW..first + count(g)).filter(|i| self.hidden(*i) && self.entries[*i].drafts() > 0).count();
                let says = if self.wide { format!("only {FEW}") } else if unsent > 0 { format!("and {} more, {unsent} of them not sent", count(g) - FEW) } else { format!("and {} more", count(g) - FEW) };
                let long = m.one(&says, 12.5, if unsent > 0 { self.theme.lead[2] } else { self.theme.lead[1] }, true, (left + 14.0 * u, y), w, ch * 2.0, false);
                m.one("tab", 11.0, DIM, false, (left + 26.0 * u + long, y), w, ch * 2.0, false);
                hits.push((Rect { x: left, y, w: right - left, h: ch * 2.0 }, first + FEW - 1, "\t"));
                y += ch * 2.0;
            }
        }
        self.over_hits = hits;
        let c = self.keep(m);
        self.over = Some((c.clone(), rows, y + ch));
        (c, y + ch)
    }

    fn kind_colour(&self, e: &Entry) -> Rgb {
        match e.kind.as_str() {
            "review" => self.theme.lead[1],
            "permission" => self.theme.lead[2],
            "waits" | "asks" => ORANGE,
            _ => self.theme.lead[0],
        }
    }

    /// An entry as a card, in the colour of its section: its signs, what it wants and since when; the title in full; whose it
    /// is and the two answers. What an answer does stands on its page. How high it is, in whole rows.
    fn card(&self, m: &mut Sheet, e: &Entry, colour: Rgb, y: f64, hit: &mut dyn FnMut(Rect, &'static str)) -> f64 {
        let (u, w, ch) = self.dims();
        let (x0, x1) = (30.0 * u, w - 30.0 * u);
        let (x, right) = (x0 + 12.0 * u, x1 - 12.0 * u);
        let (blue, pink, one) = (self.theme.lead[1], self.theme.lead[2], 16.0 * u);
        let line = y + 6.0 * u;
        let ink = if e.holds { ORANGE } else { DIM };
        // In a narrow pane the score makes room for an answer that did not get in.
        let taken = if e.failed_as.is_empty() || self.size.cols >= 60 { self.aged(m, e, 11.5, ink, (right, line), one) } else { m.one(&age(e.asked), 11.5, ink, false, (right, line), 80.0 * u, one, true) };
        // The score and the age keep their place, and all that stands at the left of them ends before it.
        let room = right - taken - 12.0 * u;
        let mut at = x;
        if !e.short.is_empty() {
            at += m.one(&format!("#{}", e.short), 11.5, blue, true, (at, line), room - at, one, false) + 9.0 * u;
        }
        // Without room for it the colour of the frame says so, and where an answer did not get in that goes first.
        if e.holds && at + 72.0 * u < room && e.failed_as.is_empty() {
            let long = m.one("Blocking", 10.5, DARK, true, (at + 7.0 * u, line), 80.0 * u, one, false) + 14.0 * u;
            m.ground(Rect { x: at, y: line + 0.5 * u, w: long, h: 15.0 * u }, (ORANGE, 1.0), ORANGE, 7.5 * u);
            at += long + 9.0 * u;
        }
        // For a research the three letters of RAV with the present one lit, and its word.
        let (label, steps) = (e.label(), e.steps());
        let word = if steps.is_empty() { label.as_str() } else { label.split(':').next().unwrap_or_default() };
        if room - at > LEAST * u {
            at += m.one(word, 11.5, self.kind_colour(e), true, (at, line), room - at, one, false) + 10.0 * u;
        }
        let side = 15.0 * u;
        if !steps.is_empty() && at + steps.len() as f64 * (side + u) < room {
            for (step, now) in &steps {
                if *now {
                    m.fill(Rect { x: at, y: line + 0.5 * u, w: side, h: side }, blue, 4.0 * u);
                }
                m.one(&step[..1], 11.5, if *now { (0, 0, 0) } else { DIM }, *now, (at + side / 2.0 - 4.0 * u, line), side, one, false);
                at += side + 1.0 * u;
            }
            let word = if e.checked.is_empty() { e.step.clone() } else { format!("{}, {} checked", e.step, e.checked) };
            if room - at - 6.0 * u > LEAST * u {
                m.one(&word, 11.5, blue, true, (at + 6.0 * u, line), room - at - 6.0 * u, one, false);
            }
        }
        let title = m.words(&e.headline(), 15.5, WHITE, true, (x, line + 17.0 * u), right - x, 18.5 * u, false);
        let (n, own) = (e.notes.len() + e.whole.len(), e.drafts() - e.picks());
        let picked = e.picks() > 0;
        let says: Vec<(String, Rgb)> = [(if own > 0 && !e.doubt && e.no_proof().is_none() { format!("{} {}", many(own), e.to_send()) } else if let Some(mine) = e.mine() { self.brief(mine) } else if n > 0 { many(n) } else { String::new() }, if own > 0 || e.no_proof().is_some() { pink } else { DIM }), (if picked { "C-a C-a Enter sends it".into() } else if e.each.is_empty() { String::new() } else { format!("{} things", e.each.len()) }, if picked { pink } else { DIM })].into_iter().filter(|s| !s.0.is_empty()).collect();
        // What they still have to do keeps its room, and whose it is has what is left.
        let mut blank = self.blank();
        let need: f64 = says.iter().filter(|s| s.1 == pink).map(|s| blank.one(&s.0, 11.5, pink, true, (0.0, 0.0), 1e6, one, false) + 12.0 * u).sum();
        // The last line ends with the two answers, or with the one that was given.
        let mut end = right;
        if let Some((says, new)) = e.answered().filter(|s| !s.1 || e.all_said().is_none()) {
            // Beside a comment that isn't sent it's cut, so that both are there.
            end -= m.one(&says, 11.5, if new { pink } else { GREEN }, true, (end, title), right - x - need.min((right - x) * 0.45), one, true) + 12.0 * u;
        } else if e.asks() {
            for (key, word, yes) in [("n", "No", false), ("y", "Yes", true)] {
                let (on, ink) = (matches!(e.all_said(), Some((s, _)) if s == yes), if yes { GREEN } else { pink });
                let long = 21.0 * u + m.one(word, 11.5, if on { WHITE } else { ink }, true, (end - 7.0 * u, title), 40.0 * u, one, true) + 7.0 * u;
                let r = Rect { x: end - long, y: title, w: long, h: one };
                m.one(if on { "\u{25cf}" } else { "\u{25cb}" }, 10.5, if on { ink } else { DIM }, true, (r.x + 6.0 * u, title), 20.0 * u, one, false);
                if on {
                    m.ground(r, (ink, 0.25), ink, 7.0 * u);
                }
                hit(r, key);
                end -= long + 3.0 * u;
            }
            end -= 9.0 * u;
        }
        let whose = if e.work_id.is_empty() { e.project.clone() } else { format!("{}, work #{}", e.project, e.work_id) };
        let mut at = x;
        if end - need - at > LEAST * u {
            at += m.one(&whose, 11.5, (160, 142, 214), false, (at, title), end - need - at, one, false) + 12.0 * u;
        }
        for (says, ink) in says {
            if end - at > LEAST * u {
                at += m.one(&says, 11.5, ink, ink == pink, (at, title), end - at, one, false) + 12.0 * u;
            }
        }
        let high = ((title + 22.0 * u - y) / ch).ceil() * ch;
        // What holds up work has the whole colour, and the others a quiet one.
        let quiet = |v: u8| (v as f64 * 0.45) as u8;
        let frame = if e.holds { colour } else { (quiet(colour.0), quiet(colour.1), quiet(colour.2)) };
        m.ground(Rect { x: x0, y: y + 3.0 * u, w: x1 - x0, h: high - 6.0 * u }, (self.theme.lead[0], 0.08), frame, 9.0 * u);
        high
    }

    /// What stands at the right of the name of a screen: all of it, or in a narrow pane what there is room for, or nothing.
    fn beside(&self, name: &str, mut all: Vec<String>) -> String {
        let (u, w, ch) = self.dims();
        let mut m = self.blank();
        let room = w - 74.0 * u - m.one(name, 23.0, WHITE, true, (0.0, 0.0), w * 2.0, ch * 1.4, false);
        while !all.is_empty() && m.one(&all.join("   \u{b7}   "), 12.0, DIM, false, (0.0, 0.0), w * 2.0, ch, false) > room {
            all.pop();
        }
        all.join("   \u{b7}   ")
    }

    /// In a narrow pane only when they answered, and not who is on it.
    fn brief(&self, mine: String) -> String {
        if self.size.cols < 60 { mine.split(", ").next().unwrap_or("").into() } else { mine }
    }

    /// Where the mark of the chosen entry belongs.
    fn osel_to(&mut self) -> f64 {
        self.overview();
        let sel = self.sel;
        self.over.as_ref().and_then(|o| o.1.iter().find(|r| r.e == sel)).map_or(0.0, |r| r.y)
    }

    /// How high the chosen entry is there.
    fn osel_high(&self) -> f64 {
        self.over.as_ref().and_then(|o| o.1.iter().find(|r| r.e == self.sel)).map_or(self.size.cell.1 as f64 * 2.0, |r| r.high)
    }

    fn over_row(&mut self, y: i64) -> u32 {
        if y == self.size.rows as i64 - 1 {
            return self.foot_row();
        }
        let (c, _) = self.overview();
        let ch = self.size.cell.1 as f64;
        let top = (self.otop.round() as i64 + y) as f64 * ch;
        let tints = self.mark((self.osel + 3.0, self.osel_high() - 6.0), top, self.theme.lead[0]);
        self.pict(&[(c, top, 0.0, ch)], &tints)
    }

    // ---- the keys at the foot, and the head of an entry ----

    /// The keys at the foot of the list. An entry has the foot of the reader.
    fn foot_row(&mut self) -> u32 {
        let mut items: Vec<Key> = if self.chosen().is_some() { vec![("enter", "open".into(), "\r", 6)] } else { Vec::new() };
        if let Some(wide) = self.folds() {
            items.insert(0, ("tab", if wide { "only 5" } else { "show all" }.into(), "\t", 4));
        }
        if self.at_work && self.ordered() {
            items.push(("tab", if self.tag.is_empty() { "1 workstream" } else { "the next workstream" }.into(), "\t", 4));
        }
        if self.chosen().is_some_and(|e| !e.go.is_empty()) {
            items.push(("t", "its tab".into(), "t", 2));
        }
        if !self.at_work {
            items.push(("v", if self.cards { "lines" } else { "cards" }.into(), "v", 3));
        }
        if !self.at_work {
            items.push(("q", if self.beside { "to the phantom" } else { "close" }.into(), "q", if self.beside { 2 } else { 7 }));
        }
        let key = format!("{items:?}|{}", self.says);
        if let Some((k, c, ..)) = &self.foot && *k == key {
            let c = c.clone();
            return self.plain(&c, 0.0);
        }
        let ink = if self.says.starts_with("sent: ") { GREEN } else { self.theme.lead[2] };
        let (m, hits, words) = self.keys_line(items, &asks::keys(&self.says), ink);
        let c = self.keep(m);
        self.foot = Some((key, c.clone(), hits, words));
        self.plain(&c, 0.0)
    }

    /// A line of keys, each with what it does, and at its right end what there is to say. Where the window is too narrow for all, the least needed go.
    fn keys_line(&self, mut items: Vec<Key>, says: &str, ink: Rgb) -> (Sheet, Vec<(f64, f64, &'static str)>, String) {
        let (u, w, ch) = self.dims();
        let mut m = self.blank();
        m.fill(Rect { x: 0.0, y: 0.0, w, h: u }, LINE, 0.0);
        let (mut x, mut hits) = (30.0 * u, Vec::new());
        let right = m.one(says, 11.5, ink, false, (w - 30.0 * u, 0.0), w * 0.5, ch, true);
        let mut scratch = self.blank();
        let mut wide = |t: &Key| scratch.one(t.0, 11.5, DIM, true, (0.0, 0.0), w, ch, false) + scratch.one(&t.1, 11.5, DIM, false, (0.0, 0.0), w, ch, false) + 24.0 * u;
        let mut all: Vec<f64> = items.iter().map(&mut wide).collect();
        while all.iter().sum::<f64>() > w - 70.0 * u - right && items.len() > 1 {
            let i = (0..items.len()).min_by_key(|i| items[*i].3).unwrap_or(0);
            items.remove(i);
            all.remove(i);
        }
        let words = items.iter().map(|i| format!("{} {}", i.0, i.1).replace(' ', "_")).collect::<Vec<_>>().join("|");
        for (k, what, sends, _) in items {
            let from = x;
            x += m.one(k, 11.5, self.theme.lead[1], true, (x, 0.0), w, ch, false) + 6.0 * u;
            x += m.one(&what, 11.5, DIM, false, (x, 0.0), w, ch, false);
            hits.push((from - 6.0 * u, x + 6.0 * u, sends));
            x += 18.0 * u;
        }
        (m, hits, words)
    }

    /// The keys of an open card: only those that do something where one is now.
    fn card_keys(&self, e: usize) -> Vec<Key> {
        let (en, Some(o)) = (&self.entries[e], self.open.as_ref()) else { return Vec::new() };
        let foot = o.foot();
        let opens = foot.contains("Enter opens") || self.linked && !foot.contains("Enter comments");
        let mut items: Vec<Key> = Vec::new();
        if self.lights() && self.lit.is_none() {
            items.push((if asks::keys("C-a C-a") == "C-a" { "C-a" } else { "C-a C-a" }, if en.asks() { "answer" } else { "send" }.into(), "\x01", 9));
        }
        if en.asks() && self.lit.is_some() {
            let (yes, no) = if let At::Each(i, _) = self.at { (format!("{}yes to {}", if en.marked(i, true) { "unmark " } else { "" }, i + 1), format!("{}no to {}", if en.marked(i, false) { "unmark " } else { "" }, i + 1)) } else { (en.does_what(true).into(), en.does_what(false).into()) };
            items.extend([("y", yes, "y", 9), ("n", no, "n", 9)]);
        }
        if en.drafts() > 0 && self.lit.is_some() {
            items.push(("enter", if en.picks() > 0 { "send all" } else if en.unsent() == 1 { "send only the comment" } else { "send only the comments" }.into(), "\r", 8));
        }
        if self.lit.is_some() {
            return items;
        }
        items.push(("enter", match self.at { At::Yes => en.does_what(true), At::No => en.does_what(false), At::Each(i, yes) if en.marked(i, yes) => if yes { "unmark yes" } else { "unmark no" }, At::Each(_, true) => "mark yes", At::Each(_, false) => "mark no", At::Send => "send", _ if opens => "open the link", _ => "comment" }.into(), "\r", 7));
        if !en.go.is_empty() {
            items.push(("t", "its tab".into(), "t", 4));
        }
        if en.asks() && !en.each.is_empty() {
            items.push(("arrows", "one by one".into(), "\x1b[C", 5));
        }
        if foot.contains(" NORMAL") {
            items.push(("escape", "back to reading".into(), "\x1b", 6));
        }
        items.push(("C", "on all of it".into(), "C", 3));
        // On a page that a link led to Tab leads to no parts, but still to the answers and to Send.
        let tab = if o.at_home() { "parts" } else if en.asks() { "yes, no" } else if en.drafts() > 0 { "send" } else { "" };
        if !tab.is_empty() {
            items.push(("tab", tab.into(), "\t", 2));
        }
        items
    }

    /// While one reads, the last row has the keys, also in normal mode, where a comment leaves one. What the reader itself has to say there comes first.
    fn reads(&self, e: usize) -> bool {
        let Some(o) = self.open.as_ref().filter(|o| o.e == e && o.leads().is_none()) else { return false };
        // Its own hints end with where one is, as 3/15, in every width.
        let foot = o.foot();
        let place = foot.trim_end().rsplit(' ').next().and_then(|p| p.split_once('/')).is_some_and(|(n, all)| [n, all].iter().all(|x| x.parse::<usize>().is_ok()));
        place || foot.contains(" kept in ")
    }

    fn keys_row(&mut self, e: usize) -> u32 {
        let items = self.card_keys(e);
        // Behind a link the name of that file stands at its right end.
        let file = self.open.as_ref().filter(|o| !o.at_home()).and_then(|o| o.foot().split_whitespace().nth(1).map(String::from)).unwrap_or_default();
        let key = format!("{items:?}{file}");
        if self.card_foot.as_ref().is_none_or(|f| f.0 != key) {
            let (m, hits, words) = self.keys_line(items, &file, DIM);
            let c = self.keep(m);
            self.card_foot = Some((key, c, hits, if file.is_empty() { words } else { format!("{words}|{file}") }));
        }
        let c = self.card_foot.as_ref().unwrap().1.clone();
        self.plain(&c, 0.0)
    }

    /// How large the title is in the head of an entry.
    fn large(&self) -> f64 {
        if self.size.cols < 75 { 16.0 } else { 19.0 }
    }

    /// The number of the section one is at, as the head shows it. 0 on the line for the whole card.
    fn section(&self, o: &Open) -> usize {
        let (e, line) = (&self.entries[o.e], o.r.line());
        let chosen = self.entry && matches!(self.at, At::Yes | At::No | At::Each(..));
        if e.can_say() && (chosen || o.up == 0 && line == 1) { 1 } else { o.place(line).map_or(0, |p| o.section(e, p.0)) }
    }

    /// A row of the head. With `title` the head is on its way: how far from the left its title is, how many pixels under the row the head begins, and how large the title is.
    fn head_row(&mut self, y: i64, title: Option<(f64, f64, f64)>) -> u32 {
        let (u, w, ch) = self.dims();
        let Some(o) = &self.open else { return 0 };
        let e = &self.entries[o.e];
        let (sections, here) = (o.sections(e), self.section(o));
        let at = if self.entry { self.at } else { At::Page };
        let chosen = matches!(at, At::Yes | At::No | At::Each(..));
        let (said_all, glows) = (e.all_said().map(|s| s.0), self.lit.is_some());
        let said = e.each.iter().filter(|q| q.said.is_some()).count();
        let key = format!("{}|{}|{here}|{}|{}{said_all:?}{said}{glows}{}|{:?}|{}{:?}", e.id, e.short, e.state, e.drafts() > 0, e.apart(), if chosen { at } else { At::Page }, e.holds, e.score) + &e.there;
        if let Some(t) = title {
            if let Some((k, c, _)) = &self.bare && *k == key {
                let c = c.clone();
                let top = y as f64 * ch - t.1;
                return self.pict_with(&[(c, top, 0.0, ch)], &[], Some((t.0, 16.0 * u - 13.0 * u * t.2 - top, t.2)));
            }
        } else if let Some((k, c, _)) = &self.head && *k == key {
            let c = c.clone();
            return self.plain(&c, y as f64 * ch);
        }
        let mut m = self.blank();
        let (left, right) = (30.0 * u, w - 30.0 * u);
        m.one("\u{2039}", 24.0, DIM, false, (left - 16.0 * u, 2.0 * u), 30.0 * u, 26.0 * u, false);
        let wide = self.beside_title(&mut m, e);
        let mut alone = None;
        if title.is_none() {
            m.one(&e.headline(), self.large(), WHITE, true, (left + 4.0 * u, 3.0 * u), wide, 26.0 * u, false);
        } else {
            let mut t = self.blank();
            let long = (t.one(&e.headline(), self.large(), WHITE, true, (0.0, 0.0), wide, 26.0 * u, false) + 2.0).min(w) as usize;
            let (all, high) = (w as usize, (26.0 * u) as usize);
            let px = compose(all, high, &[(&t, 0.0, 0.0, high as f64)]);
            let light = (0..high).flat_map(|y| px[y * all * 4..][..long * 4].chunks_exact(4)).map(|p| p[3] as f32 / 255.0).collect();
            alone = Some(Title { wide: long, high, light });
        }
        let mut tabs = Vec::new();
        let mut from = right;
        if e.can_say() {
            // As they are read from the left: Send, Yes, No. With C-a each is its key.
            for (word, key, to) in [("No", "n", At::No), ("Yes", "y", At::Yes), ("Send", "Enter", At::Send)] {
                let (yes, send) = (to == At::Yes, to == At::Send);
                let word = word.to_string();
                // As wide as its word or its key, so that nothing moves with C-a.
                let wide = [(&word[..], 11.0), (key, 12.0)].map(|t| self.blank().one(t.0, t.1, WHITE, true, (0.0, 0.0), 1e6, 18.0 * u, false)).into_iter().fold(0.0, f64::max) + 15.0 * u;
                let r = Rect { x: from - wide, y: 27.0 * u, w: wide, h: 18.0 * u };
                let can = if send { e.drafts() > 0 } else { e.asks() };
                if glows && can && (send || !matches!(at, At::Each(..))) {
                    self.key_pill(&mut m, r, key);
                } else {
                    self.pill(&mut m, r, &word, yes, !send && said_all == Some(yes), at == to);
                }
                tabs.push((r.x - 2.0 * u, r.x + r.w + 2.0 * u, to));
                from = r.x - 5.0 * u;
            }
            if !e.each.is_empty() {
                from -= 4.0 * u + m.one(&format!("{said} of {}", e.each.len()), 11.5, DIM, false, (from - 4.0 * u, 28.0 * u), 80.0 * u, 16.0 * u, true);
            }
        } else {
            let (says, ink) = match e.group() {
                0..=2 if e.holds => ("Blocking".into(), ORANGE),
                0..=2 if !e.label().is_empty() => (e.label(), self.kind_colour(e)),
                0..=2 => ("open".into(), self.theme.lead[0]),
                3 => ("in progress".into(), self.theme.lead[1]),
                _ => ("to read".into(), DIM),
            };
            from -= m.one(&says, 12.0, ink, true, (right, 29.0 * u), 300.0 * u, 16.0 * u, true);
        }
        let room = from - 14.0 * u;
        // Names that do not fit: only the section one is in has its name, and the others their number.
        let mut scratch = self.blank();
        let mut wide = |t: &str| scratch.one(t, 12.5, DIM, true, (0.0, 0.0), 1e6, 16.0 * u, false) + 20.0 * u;
        let short = left + sections.iter().enumerate().map(|(i, p)| wide(&format!("{} {}", i + 1, p.0))).sum::<f64>() > room;
        let mut x = left + 4.0 * u;
        let many = sections.len() > 1;
        for (i, (name, part)) in sections.into_iter().enumerate().filter(|_| many) {
            let (here, to) = (here == i + 1, part.map_or(At::Page, At::Part));
            let t = if short && !here { format!("{}", i + 1) } else { format!("{} {name}", i + 1) };
            if x + 12.0 * u > room {
                break;
            }
            let wide = m.one(&t, 12.5, if here { WHITE } else { DIM }, here, (x, 29.0 * u), room - x, 16.0 * u, false);
            if here {
                m.fill(Rect { x, y: 46.5 * u, w: wide, h: 2.0 * u }, self.theme.lead[1], u);
            }
            tabs.push((x - 9.0 * u, x + wide + 9.0 * u, to));
            x += wide + 20.0 * u;
        }
        m.fill(Rect { x: 0.0, y: HEAD as f64 * ch - u, w, h: u }, LINE, 0.0);
        let c = self.keep(m);
        if let Some(t) = alone {
            self.bare = Some((key, c, t));
            return self.head_row(y, title);
        }
        self.head = Some((key, c.clone(), tabs));
        self.plain(&c, y as f64 * ch)
    }

    /// What stands beside the title in the head, and how much room that leaves it.
    fn beside_title(&self, m: &mut Sheet, e: &Entry) -> f64 {
        let (u, w, _) = self.dims();
        let right = w - 30.0 * u;
        // In half a window the title has all of it: how long it waits stands on its card. Of a piece of work asked is only its place in the order.
        let about = if self.size.cols < 75 { String::new() } else if e.asked == 0.0 || e.work.is_some() { e.project.clone() } else { format!("{}   \u{b7}   asked {} ago", e.project, age(e.asked)) };
        let short = if e.short.is_empty() { 0.0 } else { m.one(&format!("#{}", e.short), 13.5, self.theme.lead[1], true, (right, 7.0 * u), 60.0 * u, 18.0 * u, true) + 12.0 * u };
        let score = if e.score.is_none() { 0.0 } else { self.score(m, e, 12.0, (right - short, 8.0 * u), 18.0 * u) + 13.0 * u };
        let taken = short + score + m.one(&about, 12.0, DIM, false, (right - short - score, 8.0 * u), 240.0 * u, 18.0 * u, true);
        right - 30.0 * u - taken - 24.0 * u
    }

    /// The question stands once on a card: the title is one, so it comes again only where the head has no room for all of it.
    fn title_is_cut(&self, e: &Entry) -> bool {
        let mut m = self.blank();
        let wide = self.beside_title(&mut m, e);
        m.one(&e.headline(), self.large(), WHITE, true, (0.0, 0.0), 1e6, 26.0 * self.size.unit(), false) > wide
    }

    // ---- an entry as a page ----

    /// A button while C-a is on: its key, bright and with a glow around it.
    fn key_pill(&self, m: &mut Sheet, r: Rect, key: &str) {
        let (u, ink) = (self.size.unit(), self.theme.lead[1]);
        let wide = self.blank().one(key, 12.0, WHITE, true, (0.0, 0.0), 1e6, r.h, false);
        m.fill(Rect { ..r }, ink, r.h / 2.0);
        m.glow(Rect { ..r }, ink, 6.0 * u);
        m.one(key, 12.0, crate::draw::DARK, true, (r.x + (r.w - wide) / 2.0, r.y - 0.5 * u), r.w, r.h, false);
    }

    /// A small yes or no.
    fn pill(&self, m: &mut Sheet, r: Rect, word: &str, yes: bool, on: bool, here: bool) {
        let (u, ink) = (self.size.unit(), if yes { GREEN } else { self.theme.lead[2] });
        let mut scratch = self.blank();
        let wide = scratch.one(word, 11.0, WHITE, true, (0.0, 0.0), 1e6, r.h, false);
        m.ground(Rect { ..r }, if on { (ink, 1.0) } else { (self.theme.lead[0], 0.12) }, if here { WHITE } else if on { ink } else { LINE }, r.h / 2.0);
        m.one(word, 11.0, if on { crate::draw::DARK } else { SOFT }, true, (r.x + (r.w - wide) / 2.0, r.y - 0.5 * u), r.w, r.h, false);
    }

    /// What is asked, above the page of an entry: the question, if the head does not say it, what a yes and a no do, and each thing by itself with
    /// its own yes and no. The picture, how high it is, and its buttons.
    fn yes_box(&self, e: &Entry, at: At, asks: Option<&str>) -> (Sheet, f64, Hits) {
        let (u, w, ch) = self.dims();
        let mut m = self.blank();
        let (x0, x1, pink) = (34.0 * u, w - 30.0 * u, self.theme.lead[2]);
        let mut y = 12.0 * u;
        let title = e.headline();
        if let Some(t) = asks.filter(|t| *t != title).or_else(|| self.title_is_cut(e).then_some(&title)) {
            y = m.words(t, 16.0, WHITE, true, (x0, y), x1 - x0, 21.0 * u, false) + 5.0 * u;
        }
        for (word, does, yes) in [("Yes", &e.yes, true), ("No", &e.no, false)] {
            m.one(word, 14.0, if yes { GREEN } else { pink }, true, (x0, y), 40.0 * u, 19.0 * u, false);
            // Of a command two rows at most, since the page has it in full.
            let most = if e.ask { ((x1 - x0 - 35.0 * u) / (6.9 * u)) as usize * 2 - 6 } else { usize::MAX };
            let does = &if yes { e.yes_does() } else { does.clone() };
            let does = if does.chars().count() > most { format!("{}\u{2026}", does.chars().take(most).collect::<String>().trim_end()) } else { does.clone() };
            y = m.words(&does, 14.0, SOFT, false, (x0 + 35.0 * u, y), x1 - x0 - 35.0 * u, 19.0 * u, false).max(y + 19.0 * u) + 2.0 * u;
        }
        if !e.go.is_empty() && !e.ask {
            y = m.words(&format!("ph adds: {}", asks::given(&e.short)), 11.0, DIM, false, (x0, y), x1 - x0, 16.0 * u, false);
        }
        let mut hits = Vec::new();
        if !e.each.is_empty() {
            m.fill(Rect { x: x0, y: y + 7.0 * u, w: x1 - x0, h: u }, LINE, 0.0);
            y += 18.0 * u;
        }
        for (i, (q, keys)) in e.each.iter().zip(EACH).enumerate() {
            let (name, more) = q.parts();
            m.one(&(i + 1).to_string(), 14.0, self.theme.lead[1], true, (x0, y), 18.0 * u, 18.0 * u, false);
            for (key, word, yes, x, wide) in [(keys.0, "yes", true, x1 - 69.0 * u, 34.0 * u), (keys.1, "no", false, x1 - 30.0 * u, 30.0 * u)] {
                let r = Rect { x, y, w: wide, h: 18.0 * u };
                self.pill(&mut m, Rect { ..r }, word, yes, matches!(q.said, Some((s, _)) if s == yes), at == At::Each(i, yes));
                hits.push((r, key));
            }
            y = m.words(name, 14.0, WHITE, true, (x0 + 20.0 * u, y), x1 - x0 - 99.0 * u, 18.0 * u, false).max(y + 18.0 * u) + u;
            if !more.is_empty() {
                y = m.words(more, 12.5, DIM, false, (x0 + 20.0 * u, y), x1 - x0 - 20.0 * u, 16.5 * u, false);
            }
            y += 9.0 * u;
        }
        (m, ((y + 2.0 * u) / ch).ceil() * ch, hits)
    }

    /// The same, kept as long as it shows the same. None where there is nothing to say yes to, and on a page that a link led to.
    fn strip(&mut self, e: usize) -> Option<(Rc<Canvas>, f64, Hits)> {
        let en = &self.entries[e];
        let o = self.open.as_ref().filter(|o| o.e != e || o.at_home())?;
        if !en.can_say() {
            return None;
        }
        // Only the entry on the screen has something chosen, and not the next one that is made ready.
        let (at, asks) = (if self.entry && o.e == e { self.at } else { At::Page }, o.asks.as_ref().filter(|_| o.e == e).map(|a| a.1.as_str()));
        let key = format!("{}|{}|{}|{:?}|{:?}|{}|{asks:?}", en.no, en.id, en.yes, en.each.iter().map(|q| q.said).collect::<Vec<_>>(), if matches!(at, At::Each(..)) { at } else { At::Page }, en.title);
        if !self.yes.contains_key(&key) {
            let (m, high, hits) = self.yes_box(en, at, asks);
            let made = (self.keep(m), high, hits);
            self.yes.insert(key.clone(), made);
        }
        self.yes.get(&key).cloned()
    }

    /// How many rows stand above the page of an entry, and how many of them have gone out at the top.
    fn above(&mut self, e: usize) -> (i64, i64) {
        let ch = self.size.cell.1 as f64;
        let all = self.strip(e).map_or(0, |s| (s.1 / ch) as i64);
        (all, self.open.as_ref().map_or(0, |o| o.up.clamp(0, all)))
    }

    /// The rows over the page of an entry: its head, and what is still there of the questions.
    fn over_page(&mut self, e: usize) -> i64 {
        let (all, up) = self.above(e);
        HEAD + all - up
    }

    /// The questions and the page scroll as one. The reader has the rows of the whole screen below the head, so what it moves to
    /// may be lower than what is seen of it: the rows that look different now say where that is.
    fn follow(&mut self, was: &[u64], at_home: bool, k: &str) {
        let Some(e) = self.open.as_ref().filter(|o| self.entry && o.at_home() && at_home).map(|o| o.e) else { return };
        let (all, up) = self.above(e);
        let (at, ch) = (self.at, self.size.cell.1 as f64);
        let hits = self.strip(e).map_or(Vec::new(), |s| s.2);
        let Some(o) = &self.open else { return };
        let (now, line) = (o.signs(), o.r.line());
        let seen = now.len() as i64 - (all - up);
        let to = match at {
            At::Part(_) | At::Whole => all,
            // All of its row, and a little above it.
            At::Each(i, _) => {
                let row = |i: usize| hits.iter().find(|h| EACH.get(i).is_some_and(|k| k.0 == h.1)).map(|h| (h.0.y / ch) as i64);
                let (top, end) = (row(i).unwrap_or(0) - 1, row(i + 1).unwrap_or(all));
                up.min(top).max(end - now.len() as i64)
            }
            _ if line == 1 => 0,
            At::Page if was.len() == now.len() => match (0..now.len()).rev().find(|y| was[*y] != now[*y]) {
                Some(y) => up + (y as i64 + 1 - seen).max(0),
                None if matches!(k, "k" | "\x1b[A" | "\x15" | "\x02" | "\x1b[5~") => up - 3,
                None => up,
            },
            _ => up,
        };
        if let Some(o) = &mut self.open {
            o.up = to.clamp(0, all);
        }
    }

    /// The line at the foot of an entry: what is picked and what sends it, or what the board has to say. None while there is nothing.
    fn bar(&self, e: usize) -> Option<(String, String, Rgb)> {
        self.bar_says(e).map(|(says, keys, ink)| {
            // C-a is pressed, and a second one would only end that.
            let keys = match keys.strip_prefix("C-a C-a ").filter(|_| self.lit.is_some()) {
                Some("answers") => "y or n answers".into(),
                Some(next) => next.into(),
                None => asks::keys(&keys),
            };
            let says = if self.lit.is_some() { says.replace("press C-a C-a Enter", "press Enter").replace("press C-a Enter", "press Enter") } else { says };
            (asks::keys(&says), keys, ink)
        })
    }

    fn bar_says(&self, e: usize) -> Option<(String, String, Rgb)> {
        let (en, o) = (&self.entries[e], self.open.as_ref().filter(|o| self.entry && o.e == e)?);
        let pink = self.theme.lead[2];
        let word = |yes| if yes { "Yes" } else { "No" };
        let none = en.no_proof();
        if let Some((_, why)) = self.refused.as_ref().filter(|r| r.0 == en.id && !(none.is_some() && asks::unproved(&r.1))) {
            return Some((why.clone(), String::new(), pink));
        }
        if !self.says.is_empty() {
            return Some((self.says.clone(), String::new(), pink));
        }
        if en.over && o.leads().is_none() {
            return Some((en.says_over().into(), String::new(), ORANGE));
        }
        match o.leads() {
            Some("Enter") if en.asks() => return Some(("Enter ends the comment, then C-a C-a answers".into(), String::new(), DIM)),
            Some(_) if en.asks() => return Some(("Escape first, then C-a C-a answers".into(), String::new(), DIM)),
            _ => {}
        }
        if !en.go.is_empty() && !self.enters && en.asks() && en.of.is_empty() && !en.tab_only {
            return Some((asks::NOT_YET.into(), String::new(), ORANGE));
        }
        if let (Some(says), false) = (none, en.doubt) {
            return Some((says, String::new(), pink));
        }
        if en.picks() > 0 {
            let all = en.all_said().filter(|s| s.1.is_none()).map(|s| s.0);
            return Some(match all {
                Some(yes) => (format!("{}{}: {}", word(yes), if en.each.is_empty() { String::new() } else { format!(" to all {}", en.each.len()) }, if yes { &en.yes } else { &en.no }), "C-a C-a Enter sends it".into(), SOFT),
                None => (format!("{} of {} answered", en.each.iter().filter(|q| q.said.is_some()).count(), en.each.len()), "C-a C-a Enter sends them".into(), SOFT),
            });
        }
        if en.doubt {
            return Some((format!("{}{DOUBT}", en.unsure()), if en.early().is_some() || en.drafts() == 0 { "C-a C-a answers" } else { "C-a C-a Enter sends" }.into(), pink));
        }
        let new = en.drafts();
        if new > 0 {
            return Some((format!("{new} not sent yet{}", en.before().map_or(String::new(), |b| format!(". {b}"))), "C-a C-a Enter sends".into(), pink));
        }
        en.answered().map(|(says, new)| (says, String::new(), if new { pink } else { GREEN }))
    }

    fn bar_row(&mut self, bar: &(String, String, Rgb)) -> u32 {
        let (u, w, ch) = self.dims();
        let key = format!("bar {bar:?}");
        if !self.yes.contains_key(&key) {
            let mut m = self.blank();
            let ends = m.one(&bar.1, 12.0, DIM, false, (w - 30.0 * u, 0.0), w * 0.6, ch, true);
            m.one(&bar.0, 12.0, bar.2, false, (34.0 * u, 0.0), w - 78.0 * u - ends, ch, false);
            m.ground(Rect { x: 0.0, y: 0.0, w, h: ch }, (self.theme.lead[0], 0.08), LINE, 0.0);
            let made = (self.keep(m), ch, Vec::new());
            self.yes.insert(key.clone(), made);
        }
        let c = self.yes[&key].0.clone();
        self.plain(&c, 0.0)
    }

    /// The reader has all the rows that are left, and its own foot.
    fn room(&self, e: usize) -> Size {
        Size { rows: ((self.size.rows + self.pace.rows) as i64 - HEAD - self.bar(e).is_some() as i64).max(2) as usize, ..self.size }
    }

    /// The line at the foot takes a row while it is there.
    fn fit(&mut self) {
        let Some(e) = self.open.as_ref().map(|o| o.e) else { return };
        let size = self.room(e);
        if let Some(o) = self.open.as_mut().filter(|o| o.size != size) {
            o.r.resize(size);
            o.size = size;
        }
    }

    /// Open an entry in the reader, without showing it. False when it was there already.
    fn prepare(&mut self, e: usize) -> bool {
        // One that was written to since is made anew, so that it can be read and answered again.
        if self.open.as_ref().is_some_and(|o| o.id == self.entries[e].id && !o.closed && o.gone.is_empty() && o.as_made()) {
            return false;
        }
        self.take_row(e, true);
        let size = self.room(e);
        let entry = &self.entries[e];
        match Open::new(e, entry, &self.dir, size, self.places.get(&entry.id).copied()) {
            Ok(o) => {
                self.open = Some(o);
                self.head = None;
                self.place_words(e);
                true
            }
            Err(why) => {
                (self.open, self.says) = (None, why);
                false
            }
        }
    }

    /// The comments of a card that has changed have the line where their words stand on its new page. One that was typed here stays one.
    fn place_words(&mut self, e: usize) {
        if let Some(mut o) = self.open.take() {
            let moved = self.take_lines(&mut o, e);
            self.open = Some(o);
            if moved {
                let _ = self.save(e);
            }
        }
    }
    fn take_lines(&mut self, o: &mut Open, e: usize) -> bool {
        let en = &mut self.entries[e];
        // Each as it was, and whether it was typed here. All of them are asked before 1 is changed: one can get the line that another had.
        let was: Vec<_> = en.notes.iter().filter(|n| n.sent.is_none()).map(|n| (en.id.clone(), n.words())).map(|w| (self.own.contains(&w), w)).collect();
        o.place_words(en);
        let now: Vec<_> = en.notes.iter().filter(|n| n.sent.is_none()).map(|n| (en.id.clone(), n.words())).collect();
        if was.iter().map(|w| &w.1).eq(&now) {
            return false;
        }
        for w in &was {
            self.own.remove(&w.1);
        }
        // Where one from elsewhere says the same on the same line now, neither counts as typed here.
        let other = |w: &(String, String)| was.iter().zip(&now).any(|(was, now)| !was.0 && now == w);
        self.own.extend(was.iter().zip(&now).filter(|(was, now)| was.0 && !other(now)).map(|(_, now)| now.clone()));
        true
    }

    /// When a card was asked anew, and before its comments go out: it can have changed since the last look, or was never opened here. The lines are found on a page of its own
    /// that nobody sees, since an answer counts only for the page that is open. If it cannot be made, the old lines go out.
    fn place_words_now(&mut self, e: usize) {
        let en = &self.entries[e];
        let there = self.open.as_ref().filter(|o| o.id == en.id);
        if !en.notes.iter().any(|n| n.sent.is_none()) || there.is_some_and(|o| !o.as_made() || !o.stale(en, &self.dir)) {
            return;
        }
        let own = self.tmp.join("lines");
        if let Ok(mut o) = Open::made_in(&own, e, en, &self.dir, self.room(e), None)
            && self.take_lines(&mut o, e)
        {
            let _ = self.save(e);
        }
        let _ = std::fs::remove_dir_all(own);
    }

    /// A row of the reader, from the first one in view on. Those above and below are for later. It says with a number what a
    /// row shows, which costs next to nothing, so only what we have no picture of is drawn.
    fn page_row(&mut self, y: i64) -> u32 {
        let Some(o) = &self.open else { return 0 };
        let mut h = std::collections::hash_map::DefaultHasher::new();
        ("page", o.r.sign(y as usize, 1)).hash(&mut h);
        let key = h.finish();
        if let Some(p) = self.pics.get_mut(&key) {
            p.1 = self.stamp;
            return p.0;
        }
        let (px, picked) = (if cfg!(test) { Vec::new() } else { o.r.picture(y as usize, 1) }, o.r.picked(y as usize, 1));
        let id = self.store(key, px);
        if picked {
            self.picked.insert(id);
        }
        id
    }

    /// A row of the screen. The last one has the keys, or it is the foot of the reader, which is text: 0.
    fn entry_row(&mut self, y: i64) -> u32 {
        let Some(e) = self.open.as_ref().map(|o| o.e) else { return 0 };
        let over = self.over_page(e);
        let last = self.size.rows as i64 - 1;
        let bar = if y == last - 1 { self.bar(e) } else { None };
        if y == last {
            if self.reads(e) { self.keys_row(e) } else { 0 }
        } else if let Some(bar) = bar {
            self.bar_row(&bar)
        } else if y < HEAD {
            self.head_row(y, None)
        } else if y < over {
            let ch = self.size.cell.1 as f64;
            let up = self.above(e).1;
            self.strip(e).map_or(0, |s| self.plain(&s.0, (y - HEAD + up) as f64 * ch))
        } else {
            self.page_row(y - over)
        }
    }

    /// Take over what was written in the reader, and what it has for the clipboard.
    fn hear(&mut self) {
        self.take_over(false, false);
    }
    /// OWN is that a comment was being typed here until now, so 1 new one is theirs. Any other has to have stood on the screen before an answer takes it along.
    fn hear_as(&mut self, own: bool) {
        self.take_over(own, true);
    }
    /// HERE is that a key or a click of this Floor came just before. Else another one wrote it.
    fn take_over(&mut self, own: bool, here: bool) {
        let Some(o) = self.open.as_mut().filter(|_| self.entry) else { return };
        if let Some(words) = o.r.copied() {
            self.after += &format!("\x1b]52;c;{}\x1b\\", b64(words));
        }
        let e = o.e;
        let was = self.entries[e].unsent_words();
        if o.hear(&mut self.entries[e], here) {
            let mut new: Vec<String> = self.entries[e].unsent_words().into_iter().filter(|w| !was.contains(w)).collect();
            if own && new.len() == 1 {
                self.own.insert((self.entries[e].id.clone(), new.remove(0)));
            }
            self.over = None;
            let _ = self.save(e);
        }
    }

    /// Enter or a click ends a comment, a click on the way back leaves the entry too, and whoever has not seen that goes on writing: then an o in the next word sent it, half
    /// written, and an n said no. So with a comment that is not sent, letters that come as a word do nothing. True if this was one.
    fn words(&mut self, k: &str) -> bool {
        let e = if self.entry { self.open.as_ref().filter(|o| !o.typing()).map(|o| o.e) } else { Some(self.sel) };
        let Some(en) = e.and_then(|e| self.entries.get(e)) else { return false };
        if !en.notes.iter().chain(&en.whole).any(|n| n.sent.is_none()) {
            self.typed = Typed::default();
            return false;
        }
        let t = &mut self.typed;
        if k.chars().count() != 1 || k.chars().any(char::is_control) {
            self.typed = Typed::default();
            return false;
        }
        let last = t.last.replace((Instant::now(), k.into()));
        let quick = last.as_ref().is_some_and(|l| l.0.elapsed() < if t.word { 2 * WORD } else { WORD });
        let same = last.as_ref().is_some_and(|l| l.1 == k);
        if !quick {
            (t.n, t.key, t.word, t.held) = (0, false, false, None);
        } else if t.word || same && t.held.is_some() {
            return true;
        }
        t.n += (!quick || !same) as usize;
        t.key |= k == "t";
        let sends = !self.entry && matches!(k, "f" | "w" | "m" | "s") || k == "t" && !en.go.is_empty();
        // The second d or x deletes a comment, and "add" has two.
        if t.held.is_some() || t.key && t.n > 2 || sends && t.n > 1 || matches!(k, "d" | "x") && t.n > 1 {
            (t.word, t.held) = (true, None);
            self.says = "Your comment had ended, so these words are not in it".into();
            return true;
        }
        if sends {
            t.held = Some((Instant::now(), k.into()));
        }
        sends
    }

    /// The key that was held back, once no word has gone on behind it, or a key comes that no word has in it.
    fn held(&mut self, now: bool) -> bool {
        let Some((_, k)) = self.typed.held.take_if(|h| now || h.0.elapsed() >= WORD) else { return false };
        self.typed = Typed::default();
        self.act(&k);
        true
    }

    /// The board takes its own keys while one only reads, and the reader has all others. Its own count from
    /// everywhere but where one types or has selected something. Only Backspace goes back, one step.
    fn entry_key(&mut self, k: &str) {
        let (was, at_home) = self.open.as_ref().map_or((Vec::new(), false), |o| (o.signs(), o.at_home()));
        // What is there before the key was not typed by it.
        self.hear();
        let typing = self.open.as_ref().is_some_and(|o| o.typing());
        self.on_page(k);
        self.hear_as(typing);
        self.follow(&was, at_home, k);
    }

    fn on_page(&mut self, k: &str) {
        self.says.clear();
        let Some(o) = &mut self.open else { return };
        let e = o.e;
        let at = std::mem::replace(&mut self.at, At::Page);
        self.linked = matches!(k, "\x1b[A" | "\x1b[B") && o.text.contains("](");
        // The arrows go between the answers once one is there, and to them from the top of the page.
        let chosen = matches!(at, At::Yes | At::No | At::Each(..));
        let arrow = self.entries[e].asks() && match k {
            "\x1b[A" => chosen || o.at_home() && o.r.line() == 1,
            "\x1b[C" | "\x1b[D" => true,
            "\x1b[B" => chosen,
            _ => false,
        };
        let own = match k {
            _ if arrow => o.leads().is_none(),
            "\r" if chosen => true,
            "\t" | "\x1b[Z" | "o" | "O" | "C" => o.leads().is_none(),
            "t" if !self.entries[e].go.is_empty() => o.leads().is_none(),
            "a" if !self.entries[e].of.is_empty() => o.leads().is_none(),
            "y" | "n" => self.entries[e].asks() && o.leads().is_none(),
            "\x7f" | "q" => !o.typing(),
            _ => false,
        } && o.calm();
        match k {
            "\x03" => STOP.store(true, Relaxed),
            _ if !own && !o.r.reading(k) => {
                o.closed = o.r.key(k);
                if o.closed {
                    self.back();
                }
            }
            // First to the links of the paragraph one is at. Where it has none left, on to the answers and the parts.
            "\t" | "\x1b[Z" if at == At::Page && o.r.tab(k == "\t") => self.linked = true,
            "\t" | "\x1b[Z" => self.tab(at, k == "\t"),
            // Enter does what Tab has chosen, and one stays there. On the last line it is the reader's.
            "t" => match self.stands(&self.entries[e].id.clone(), false) {
                true => {
                    self.focus(&self.entries[e].go);
                    self.says = "to its tab".into();
                }
                false => self.says = LOOK.into(),
            },
            "a" => self.ask_whole(e),
            "\r" if chosen || at == At::Send => {
                let counts = match at {
                    At::Each(i, yes) => self.press(e, if yes { "Enter on a yes" } else { "Enter on a no" }, |a| a.decide_one(e, i, yes)),
                    At::Send => self.press(e, "Enter on Send", |a| a.send(e, false)),
                    _ => self.press(e, if at == At::Yes { "Enter on Yes" } else { "Enter on No" }, |a| a.decide(e, at == At::Yes)),
                };
                if counts && !matches!(at, At::Each(..)) {
                    return;
                }
                self.at = at;
            }
            "y" | "n" | "o" | "O" => (self.at, self.says) = (at, if self.lights() { GUARD } else { "nothing to answer here" }.into()),
            _ if arrow => self.at = self.arrow(e, at, k),
            // Escape ends what is typed or marked, which the reader does. Here only the marks of a search are left.
            "\x1b" => o.closed = o.r.key("\x0c"),
            "q" => self.says = "Backspace goes back".into(),
            // On a page that a link led to, Backspace is the way back to the entry.
            "\x7f" if o.at_home() => self.back(),
            "C" => {
                o.r.go(o.whole);
                o.r.key("\r");
            }
            _ => o.closed = o.r.key(k),
        }
    }

    /// The keys that answer here after C-a, none where nothing can be answered.
    fn letters(&self) -> String {
        if self.lights() { "yn\r".into() } else { String::new() }
    }

    fn name_letters(&mut self) {
        let now = self.letters();
        if now != self.named.0 && let Some(to) = &self.named.1 {
            #[cfg(test)]
            clock::begin();
            let _ = to.send(now.clone());
            self.named.0 = now;
        }
    }

    /// Whether C-a does something here: on an open card that can be answered or has words to send, while nobody types.
    fn lights(&self) -> bool {
        self.entry && !self.helping && self.open.as_ref().is_some_and(|o| o.leads().is_none() && (self.entries[o.e].asks() || self.entries[o.e].drafts() > 0))
    }

    /// C-a is pressed. What the last key said is of a key without it: Enter marks there, and sends now.
    fn light(&mut self) {
        if self.lights() {
            self.lit = Some(Instant::now());
            self.says.clear();
        }
    }

    /// What comes after C-a.
    fn answers(&mut self, k: &str) {
        match k {
            "y" | "n" | "\r" | "O" if !self.lights() => self.says = "nothing to answer here".into(),
            "y" | "n" | "\r" | "O" => self.answer(k),
            _ => (),
        }
    }

    /// The key behind C-a, the only one that answers: y and n for the card or for the one thing that is chosen, Enter for what is there.
    fn answer(&mut self, k: &str) {
        let Some(e) = self.open.as_ref().and_then(|o| self.entries.iter().position(|e| e.id == o.id)) else { return };
        let what = format!("C-a {}", if k == "\r" { "Enter" } else { k });
        match (k, self.at) {
            ("\r" | "O", _) => self.press(e, &what, |a| a.send(e, k == "O")),
            _ if !self.entries[e].asks() => false,
            (_, At::Each(i, _)) => self.press(e, &what, |a| a.decide_one(e, i, k == "y")),
            _ => self.press(e, &what, |a| a.decide(e, k == "y")),
        };
    }

    /// How the screen is laid out, and the cards on it.
    fn on_screen(&mut self) -> (String, Vec<(String, String, String, i64)>) {
        let size = format!("{} {} {} {} {:?}", self.size.cols, self.size.rows, self.left, self.pace.rows, self.size.cell);
        if !self.helping && (!self.entry || self.open.is_none()) {
            self.overview();
        }
        // With what goes out beside an answer and was not typed here since the start.
        let own = &self.own;
        let beside = |e: &Entry| {
            let mut h = std::collections::hash_map::DefaultHasher::new();
            e.unsent_words().into_iter().filter(|w| !own.contains(&(e.id.clone(), w.clone()))).collect::<Vec<_>>().hash(&mut h);
            h.finish()
        };
        let is = |e: &Entry, y: i64| (e.id.clone(), format!("{} {:x}", e.asked_as, beside(e)), e.told(), y);
        if self.helping {
            return ("the keys".into(), Vec::new());
        }
        if let Some(o) = self.open.as_ref().filter(|_| self.entry) {
            return (format!("a card, {size}"), vec![is(&self.entries[o.e], 0)]);
        }
        let rows = self.over.as_ref().map_or(Vec::new(), |o| o.1.iter().filter_map(|r| Some(is(self.entries.get(r.e)?, r.y as i64))).collect());
        (format!("the list, {size} {} {}", self.at_work, self.otop_to), rows)
    }
    /// Whether this card is there as it was drawn, and has been for a moment. For a click also whether the pointer has come to where it is since
    /// then, or has rested there: a second click on the same place is for what was there before.
    fn stands(&mut self, id: &str, click: bool) -> bool {
        let (place, cards) = self.on_screen();
        let up = self.gone_up();
        let Some(d) = self.on.cards.iter().find(|d| d.is.0 == id && self.on.place == place && cards.contains(&d.is)) else { return false };
        let points = |since: Instant, was: Option<(f64, f64)>| since.elapsed() >= RESTED || self.pointer.zip(was).is_none_or(|(a, b)| (a.0 - b.0).hypot(a.1 - b.1) > self.size.cell.1 as f64);
        let stood = self.on.quiet.saturating_duration_since(d.since.max(self.on.since)) >= STOOD;
        stood && (!click || up == self.on.up && points(d.since, d.pointer) && points(self.on.since, self.on.pointer))
    }
    fn gone_up(&mut self) -> i64 {
        let open = self.open.as_ref().filter(|_| self.entry).map(|o| o.e);
        open.map_or(0, |e| self.above(e).1)
    }
    /// Every key and click that answers comes through here. It counts for the card that is shown, and else it changes nothing. True if it counts.
    fn press(&mut self, e: usize, key: &str, act: impl FnOnce(&mut App)) -> bool {
        // What came since the last look belongs to what has to have stood there.
        self.hear();
        let id = self.entries[e].id.clone();
        let (at, counts) = (now(), self.stands(&id, key.starts_with("a click")));
        let e = &self.entries[e];
        let drawn = self.on.cards.iter().find(|d| d.is.0 == id);
        let stood = drawn.map_or(0, |d| d.since.max(self.on.since).elapsed().as_millis());
        // The question of a session is its whole text, so here is only a number for it. Of an agent's there is no title: its command can stand in that.
        let asked = if e.asked_as.len() == 16 && !e.ask && e.go.is_empty() {
            e.asked_as.clone()
        } else {
            let mut h = std::collections::hash_map::DefaultHasher::new();
            e.asked_as.hash(&mut h);
            format!("{:016x}", h.finish())
        };
        let drawn = drawn.filter(|_| !e.ask).map_or("", |d| &d.is.2);
        let line = format!("{{\"at\":\"{}\",\"key\":{},\"id\":{},\"short\":{},\"asked_as\":{},\"title\":{},\"stood_ms\":{stood}", utc(at), json::quote(key), json::quote(&id), json::quote(&e.short), json::quote(&asked), json::quote(drawn));
        let (was_away, picks) = (self.away.contains_key(&id), e.picks());
        if counts { act(self) } else { self.says = LOOK.into() }
        let is = match self.entries.iter().find(|e| e.id == id) {
            _ if !counts => "held back",
            _ if !was_away && self.away.contains_key(&id) => "went out",
            Some(e) if e.picks() != picks => "marked",
            _ => "nothing went out",
        };
        if let Some(to) = &self.pressed {
            #[cfg(test)]
            clock::begin();
            let _ = to.send(format!("{line},\"is\":\"{is}\"}}\n"));
        }
        counts
    }

    /// Tab: on to the next thing that one can do in this entry, and round at the end.
    fn tab(&mut self, at: At, on: bool) {
        let Some(o) = &mut self.open else { return };
        let e = &self.entries[o.e];
        let mut all = vec![At::Page];
        if e.asks() {
            all.extend([At::Yes, At::No]);
            all.extend((0..e.each.len()).flat_map(|i| [At::Each(i, true), At::Each(i, false)]));
        }
        // The parts are not on a page that a link led to.
        let home = o.at_home();
        if home && e.parts.len() > 1 {
            all.extend((0..e.parts.len()).filter(|i| o.asks.as_ref().is_none_or(|a| a.0 != *i)).map(At::Part));
        }
        if home {
            all.push(At::Whole);
        }
        if e.drafts() > 0 {
            all.push(At::Send);
        }
        let i = all.iter().position(|a| *a == at).unwrap_or(0);
        self.at = all[(i + if on { 1 } else { all.len() - 1 }) % all.len()];
        let says = match self.at {
            At::Page => {
                if home {
                    o.r.go(1);
                }
                ""
            }
            At::Yes if e.in_tab => "Enter opens its tab",
            At::Yes => "Enter sends yes",
            At::Each(i, yes) if e.marked(i, yes) => if yes { "Enter unmarks yes" } else { "Enter unmarks no" },
            At::Each(_, true) => "Enter marks yes",
            At::No if e.tab_only => "Enter moves it down",
            At::No => "Enter sends no",
            At::Each(_, false) => "Enter marks no",
            At::Part(p) => {
                o.r.go(o.starts[p]);
                ""
            }
            At::Whole => {
                o.r.go(o.whole);
                "Enter comments on all of it"
            }
            At::Send => "Enter sends it to the phantom",
        };
        self.says = says.into();
    }

    /// Where an arrow leads among the answers: yes, no, and the things of a card that asks for several.
    fn arrow(&mut self, e: usize, at: At, k: &str) -> At {
        let n = self.entries[e].each.len();
        match (at, k) {
            (At::Each(i, _), "\x1b[C") => At::Each(i, false),
            (At::Each(i, _), "\x1b[D") => At::Each(i, true),
            (At::Each(0, _), "\x1b[A") => At::No,
            (At::Each(i, yes), "\x1b[A") => At::Each(i - 1, yes),
            (At::Each(i, yes), _) if i + 1 < n => At::Each(i + 1, yes),
            (At::No, "\x1b[B") if n > 0 => At::Each(0, true),
            (At::Yes, "\x1b[A") | (At::No, "\x1b[B") | (At::Each(..), _) => At::Page,
            (At::Yes, "\x1b[B" | "\x1b[C") | (At::No, "\x1b[C") => At::No,
            _ => At::Yes,
        }
    }

    /// To a part, or to the line for the whole entry after the last one.
    fn part(&mut self, p: usize) {
        if let Some(o) = &mut self.open {
            o.r.go(o.starts.get(p).copied().unwrap_or(o.whole));
            o.up = i64::MAX;
        }
    }

    /// To what is asked, at the very top.
    fn part_top(&mut self) {
        if let Some(o) = &mut self.open {
            o.r.go(1);
            o.up = 0;
        }
    }

    /// A second Floor on the same cards writes the words on a session's question into the same file. What it wrote there since comes to this one, and what
    /// it sent or took away goes here too. What they took away here stays away. Without MORE nothing new comes: an answer that goes out takes nothing along
    /// that they have not seen here.
    fn take_row(&mut self, e: usize, more: bool) {
        let en = &mut self.entries[e];
        if !en.ask {
            return;
        }
        let there = match std::fs::read_to_string(typed(&self.dir, &en.id, "json")) {
            Ok(t) => json::parse(&format!("{{\"answer\":{t}}}")),
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => Some(J::Null),
            Err(_) => None,
        };
        let Some(j) = there else { return };
        let mut there = Entry::read(&j);
        (there.id, there.title) = (en.id.clone(), en.title.clone());
        asks::about(&mut there, j.get("answer").get("title").str());
        let words = asks::row_words(&there);
        let was = self.row_words.remove(&en.id).unwrap_or_default();
        self.row_words.insert(en.id.clone(), words.iter().filter(|w| more || was.contains(w)).cloned().collect());
        let mut gone = Vec::new();
        for (own, new) in [(&mut en.notes, there.notes), (&mut en.whole, there.whole)] {
            own.retain(|n| {
                let stays = n.sent.is_some() || !was.contains(&asks::word(n)) || words.contains(&asks::word(n));
                if !stays {
                    gone.push(asks::word(n));
                }
                stays
            });
            if more {
                let new: Vec<Note> = new.into_iter().filter(|n| !was.contains(&asks::word(n)) && !own.iter().any(|o| o.sent.is_none() && asks::word(o) == asks::word(n))).collect();
                own.extend(new);
            }
        }
        // Its page may be open here, and has them still.
        for o in self.open.iter_mut().chain(&mut self.spare.0).filter(|o| o.id == en.id) {
            o.gone.extend(gone.iter().cloned());
        }
    }

    fn save(&mut self, e: usize) -> std::io::Result<()> {
        self.take_row(e, true);
        // They took away what came back without proof.
        if !self.entries[e].unproved.is_empty() && self.entries[e].no_proof().is_none() {
            self.goes_anew(e);
        }
        let e = &self.entries[e];
        // While an answer is on its way store.py has what goes out, and nothing comes over it. What they write meanwhile is only in this file.
        let away = self.away.get(&e.id).map(|a| a.at);
        let (id, answer, alone) = (e.id.clone(), if e.ask { e.row(away) } else { e.answer(away) }, e.ask || away.is_some());
        // The question of a session has no file but this one, and only while words on it are not sent.
        if e.ask && away.is_none() && e.unsent() == 0 {
            self.unsaved.remove(&id);
            self.row_words.remove(&id);
            drop_typed(&self.dir, &id);
            return Ok(());
        }
        let wrote = write_typed(&self.dir, &id, "json", &answer);
        if let Err(e) = &wrote {
            self.says = format!("your words are only in memory, the disk takes nothing: {e}");
        } else if e.ask {
            self.row_words.insert(id.clone(), asks::row_words(&Entry::read(&json::parse(&format!("{{\"answer\":{answer}}}")).unwrap_or(J::Null))));
        }
        match (alone, &wrote) {
            (false, _) => self.job(Job::Save(id, answer)),
            (true, Ok(())) => drop(self.unsaved.remove(&id)),
            (true, Err(_)) => drop(self.unsaved.insert(id, Instant::now())),
        }
        wrote
    }

    /// What came back without proof goes out once more, or not at all, so nothing is said of it any more.
    fn goes_anew(&mut self, e: usize) {
        let e = &mut self.entries[e];
        e.unproved.clear();
        if self.unproved.remove(&e.id).is_some() {
            let _ = std::fs::remove_file(typed(&self.dir, &e.id, "unproved"));
        }
    }

    /// A number for how the files are now: the entries, their parts and the list of tasks.
    fn look(&mut self) -> u64 {
        // While something is on its way to store.py, nobody can say yet whose an answer is.
        let quiet = self.files == 0 || self.pending.load(Relaxed) == 0;
        let mut h = std::collections::hash_map::DefaultHasher::new();
        let mut one = |p: &Path| (p, p.metadata().ok().and_then(|m| Some((m.modified().ok()?, m.len())))).hash(&mut h);
        let mut all: Vec<PathBuf> = std::fs::read_dir(&self.dir).into_iter().flatten().flatten().map(|f| f.path()).collect();
        all.retain(|p| p.to_str().is_some_and(|p| p.ends_with(".json")));
        all.sort();
        for p in &all {
            let Some(id) = p.file_name().and_then(|n| n.to_str()).and_then(|n| n.strip_suffix(".answer.json")) else {
                one(p);
                continue;
            };
            // The answers too: a second floor may have written there, and what this one did not know of it would write over. Its own drafts,
            // one for each letter, are no news.
            let at = p.metadata().and_then(|m| m.modified()).ok().and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok()).map_or(0, |t| t.as_nanos());
            if quiet && !OURS.lock().is_ok_and(|o| o.get(id) == Some(&at)) {
                self.theirs.insert(id.into(), at);
            }
            // One that only this floor has written is not even new.
            if let Some(at) = self.theirs.get(id) {
                one(Path::new(&format!("{id} {at}")));
            }
        }
        self.entries.iter().filter(|e| e.group() < LIST).flat_map(|e| &e.parts).for_each(|p| one(&self.dir.join(&p.1)));
        one(&self.dir.with_file_name("tasks.md"));
        one(&self.dir.join(".waiting"));
        one(&self.dir.join(ORDER));
        one(&self.dir.join(asks::WROTE));
        if let Some(p) = std::env::var_os("PH_ANSWERS") {
            one(Path::new(&p));
        }
        one(&self.dir.join(".work"));
        h.finish()
    }

    /// What the disk took and what it did not. A card stays among the unsaved until a saving of it succeeded.
    fn hear_disk(&mut self) {
        while let Ok((id, done)) = self.errs.try_recv() {
            let Err(e) = done else {
                self.unsaved.remove(&id);
                continue;
            };
            if !id.is_empty() {
                self.unsaved.insert(id, Instant::now());
            }
            self.says = format!("not written: {}. Your words are still here", e.lines().last().unwrap_or(""));
            self.draw();
        }
    }

    /// Once a second: whether the phantom has put up or changed something. True when there is something new to draw.
    fn watch(&mut self) -> bool {
        let files = self.look();
        if files != self.files {
            self.files = files;
            self.list();
        }
        let menus = menus::all();
        if menus != self.menus {
            (self.menus, self.asks_due) = (menus, true);
        }
        while let Ok((written, all)) = self.lists.try_recv() {
            // One wrote meanwhile: this list does not have it.
            if written == self.written { (self.news, self.read_at) = (json::parse(&all), written) } else { self.list() }
        }
        // A list is read after the savings before it, so what the disk said of them is here by now. It must be known before the list is laid over the cards.
        self.hear_disk();
        if self.hear_asks() {
            self.asks_due = true;
            // What waits in its tab is not there twice, and is back when it is over here.
            self.list();
        }
        // What was read before they went on writing does not have their words: it must not come over them.
        if self.news.is_some() && self.read_at != self.written {
            self.news = None;
            self.list();
        }
        // While a comment or a command is typed or something is selected, the page stays as it is.
        if self.news.is_none() && !self.asks_due || self.trans.is_some() || self.entry && self.open.as_ref().is_some_and(|o| !o.rests()) {
            return false;
        }
        self.asks_due = false;
        let seen = self.entry || self.mark_seen();
        let was: Vec<(String, usize, f64)> = {
            // An answer to a session that had no effect brings its question back, and the foot has just said why. So that is no new one.
            let back = |e: &Entry| e.given && !e.failed_as.is_empty();
            self.entries.iter().map(|e| (e.id.clone(), if back(e) { 0 } else { e.group() }, e.asked)).collect()
        };
        let over = self.open.as_ref().and_then(|o| self.entries.get(o.e)).is_some_and(|e| e.over);
        let before = std::mem::take(&mut self.entries);
        // The card that is open stays until they close it, also when its question is over.
        let reads = self.open.as_ref().filter(|_| self.entry).map(|o| o.id.clone());
        // What is only in memory keeps from the old list what they picked and wrote.
        let (new, mut old): (Vec<Entry>, Vec<Entry>) = match self.news.take() {
            Some(all) => {
                let mut new = in_order(&all, &self.dir);
                self.said_there = new.iter().filter(|e| !e.by.is_empty()).map(|e| (e.go.clone(), e.by.clone(), e.message.clone())).collect();
                for e in &mut new {
                    if let Some(old) = before.iter().find(|o| o.id == e.id && !o.ask) {
                        e.keep(old);
                        // Until the disk has their words, and until store.py has written down what is sent, only we know them.
                        if self.unsaved.contains_key(&e.id) || self.away.contains_key(&e.id) {
                            (e.notes, e.whole) = (old.notes.clone(), old.whole.clone());
                            if !e.over && e.asked_as == old.asked_as && e.each.len() == old.each.len() {
                                (e.said, e.was, e.each) = (old.said, old.was, old.each.clone());
                            }
                        }
                    }
                }
                // One that is settled is in no list any more once its words are sent, and stays until it is known that they arrived.
                let stays = |e: &Entry| reads.as_ref() == Some(&e.id) || e.over && self.away.contains_key(&e.id);
                let old = before.into_iter().filter(|e| e.ask || stays(e) && !new.iter().any(|n| n.id == e.id)).collect();
                (new, old)
            }
            // By what it is, and not by whether it is still asked: one that is over may have an answer on its way.
            // The rows of sessions come with the list, so without a new one they are as they were.
            None => before.into_iter().partition(|e| (!e.ask || e.id.starts_with("wait-")) && !e.over),
        };
        // The row of a session goes while its dialog has a card. A card of the phantom that is answered there is another question.
        let (mut new, gone): (Vec<Entry>, Vec<Entry>) = new.into_iter().partition(|e| e.of.is_empty() && !((e.ask || e.parts.is_empty()) && (self.asks.iter().any(|a| a.pane == e.go) || self.given.iter().any(|(id, g)| *id != e.id && g.panes.contains(&e.go) && !self.all_done(g)))));
        // One that was kept may have words in it.
        old.extend(gone.into_iter().filter(|e| e.ask));
        for e in new.iter_mut().filter(|e| !e.go.is_empty() && (e.ask || e.parts.is_empty())) {
            let menu = self.menus.iter().find(|m| m.0 == e.go && m.1 == e.menu_since).and_then(|m| m.2.as_ref());
            asks::wait_card(e, menu);
        }
        let mut cards = self.ask_cards();
        self.sign(&mut cards);
        cards.extend(new);
        for e in cards.iter_mut().filter(|e| e.ask) {
            if let Some(old) = old.iter_mut().find(|o| o.id == e.id) {
                // A yes that was sent is to that question only: when the same is asked once more, it takes another.
                e.said = old.said.filter(|s| e.asked_as == old.asked_as && (s.1.is_none() || asks::mark(e) == asks::mark(old)));
                (e.notes, e.whole) = (std::mem::take(&mut old.notes), std::mem::take(&mut old.whole));
                asks::about(e, &old.title);
            } else if let Some(j) = self.cut_rows.remove(&e.id) {
                let cut = Entry::read(&j);
                self.row_words.insert(e.id.clone(), asks::row_words(&cut));
                let until = asks::sent_until(&self.dir, j.get("answer").get("mark").str(), cut.notes.iter().chain(&cut.whole).map(|n| n.at).fold(f64::MAX, f64::min));
                (e.notes, e.whole) = (cut.notes, cut.whole);
                for list in [&mut e.notes, &mut e.whole] {
                    list.retain(|n| n.at > until);
                }
                asks::about(e, j.get("answer").get("title").str());
                if e.unsent() == 0 {
                    drop_typed(&self.dir, &e.id);
                }
            }
        }
        // A question that is over goes from the list, but not what they wrote on it: that stays until it is sent or taken away.
        let there: Vec<String> = cards.iter().map(|e| e.id.clone()).collect();
        let failed = self.refused.as_ref().filter(|r| r.1.starts_with("not sent")).cloned();
        for mut o in old.into_iter().filter(|o| !there.contains(&o.id) && (reads.as_ref() == Some(&o.id) || o.unsent() > 0 || !o.failed_as.is_empty() || self.away.contains_key(&o.id) || self.given.contains_key(&o.id) || failed.as_ref().is_some_and(|f| f.0 == o.id))) {
            // An answer that did not get in is said on its card, also when ph has let go of the question.
            if let Some(f) = failed.as_ref().filter(|f| f.0 == o.id) {
                o.failed_as = f.1.trim_start_matches("not sent: ").split(". Your ").next().unwrap_or("").into();
            }
            (o.holds, o.state) = (false, "open".into());
            // The page of a card keeps its form while it is read, and what is in no file has all of its page in it.
            if o.ask {
                (o.said, o.was) = (None, None);
                (o.yes, o.no, o.enter) = (String::new(), String::new(), Default::default());
                o.of.clear();
            }
            (o.over, o.away) = (true, false);
            cards.push(o);
        }
        let wrote = asks::wrote(&self.dir);
        for e in &mut cards {
            e.failed = self.refused.as_ref().filter(|r| !e.over && r.0 == e.id && r.1.starts_with("not sent")).map(|r| asks::again(&r.1));
            if let Some(at) = self.away.get(&e.id) {
                // Else one with a question left would go and come back as a new one.
                if e.leaves() {
                    (e.state, e.holds, e.wrote) = ("progress".into(), false, at.at);
                }
                e.away = !at.has;
                e.how = if at.has { "it has arrived".into() } else { String::new() };
            }
        }
        for e in cards.iter_mut().filter(|e| e.ask && !e.away) {
            if let Some((at, _)) = wrote.get(&asks::mark(e)) {
                (e.state, e.holds, e.wrote) = ("progress".into(), false, *at);
            } else if e.id.starts_with("wait-") {
                // The phantom has brought the question back, so it takes another yes or no. That of an agent is never written down there.
                e.said = e.said.filter(|s| s.1.is_none());
            }
        }
        self.states = asks::Answers::read();
        for e in cards.iter_mut().filter(|e| e.state == "progress" && !e.away) {
            if let Some((_, id)) = wrote.get(&asks::mark(e)) {
                (e.how, e.stuck) = (self.states.words(id).unwrap_or(std::mem::take(&mut e.how)), self.states.stuck(id));
            }
        }
        self.show_given(&mut cards);
        cards.iter_mut().for_each(|e| e.low = e.tab_only && !e.over && self.low.contains(&asks::low_mark(e)));
        sorted(&mut cards, &self.dir);
        self.entries = cards;
        // The questions of sessions are in no file, so store.py hears here which of them wait.
        let rows: Vec<String> = self.entries.iter().filter(|e| e.top > 0 && !e.past_asking() && (e.ask || e.parts.is_empty())).map(|e| self.for_store(e)).collect();
        if self.rows.as_ref() != Some(&rows) {
            self.rows = Some(rows);
            self.list();
        }
        self.come_back();
        self.turned_up();
        self.doubted();
        // One that comes back with an answer of theirs is no new one. Only on that card itself the key may be named.
        let open = self.open.as_ref().filter(|_| self.entry).map(|o| o.id.clone());
        let fresh = self.entries.iter().find(|e| e.group() < 3 && !was.iter().any(|w| w.0 == e.id && w.1 < 3));
        let fresh = fresh.map(|e| if open.as_ref() == Some(&e.id) { e.mine() } else { e.came_back() }.unwrap_or_else(|| format!("new: {}", e.told())));
        let place = |id: &str| self.entries.iter().position(|e| e.id == id);
        let still = was.get(self.sel).and_then(|w| place(&w.0));
        self.on.moved |= still.is_none();
        self.sel = still.unwrap_or(self.sel.min(self.entries.len().saturating_sub(1)));
        // The last piece of the workstream that is shown may be gone, and then all are shown.
        if !self.entries.iter().any(|e| e.work.as_ref().is_some_and(|w| w.tag == self.tag)) {
            self.tag.clear();
        }
        if !self.entry && self.hidden(self.sel) {
            let near = (0..self.entries.len()).find(|i| !self.hidden(*i)).unwrap_or(self.sel);
            self.sel = if self.at_work || self.entries[self.sel].group() == WORK { near } else { self.first(self.entries[self.sel].group()) + FEW - 1 };
        }
        self.over = None;
        self.spare = (None, None);
        if let Some(mut o) = self.open.take() {
            let line = o.r.line();
            match place(&o.id) {
                Some(e) if !o.stale(&self.entries[e], &self.dir) => {
                    o.e = e;
                    self.open = Some(o);
                    self.fit();
                }
                Some(e) if self.entry => {
                    self.places.insert(o.id.clone(), line);
                    self.prepare(e);
                    self.says = "this entry has changed".into();
                }
                None if self.entry => {
                    self.entry = false;
                    self.says = "that entry is settled".into();
                }
                _ => {}
            }
            self.entry &= self.open.is_some();
        }
        // One that was asked anew has other lines, also where nobody is on it.
        for e in 0..self.entries.len() {
            let it = &self.entries[e];
            if !it.ask && was.iter().any(|w| w.0 == it.id && w.2 != it.asked) {
                self.place_words_now(e);
            }
        }
        self.forget();
        // Its question went just now, while they read it: that is said, in place of what was said before. Only that an answer of theirs did
        // not go out stays said.
        if self.entry && !over && self.open.as_ref().is_some_and(|o| self.entries[o.e].over) {
            self.says.clear();
            self.refused = self.refused.take().filter(|r| r.1.starts_with("not sent"));
        }
        if let Some(says) = fresh {
            self.says = says;
        }
        // Who has scrolled away from the mark stays where they are.
        if seen { self.settle() } else { self.keep_in() }
        (self.otop, self.osel) = (self.otop_to as f64, self.osel_to());
        true
    }

    /// An answer is for the session that was in the pane when its card or row came here, and never for one that came since. Only what is
    /// asked anew is for the one that is there now, and what they read only with other words, since then its page is a new one.
    /// True if a card says something else by that.
    fn know_whose(&mut self) -> bool {
        let now = SESSIONS.lock().unwrap();
        let reads = self.open.as_ref().filter(|_| self.entry).map(|o| &o.id);
        let mut new = false;
        for e in self.entries.iter_mut().filter(|e| !e.go.is_empty() && !e.over) {
            let (mark, was) = (asks::mark(e), self.whose.get(&e.id).filter(|w| w.0 == e.asked_as));
            if was.is_some_and(|w| w.1 == mark || reads == Some(&e.id)) {
                continue;
            }
            let Some(p) = now.iter().find(|p| p.0 == e.go) else {
                self.whose.remove(&e.id);
                continue;
            };
            // What was refused before can go to this one, with a key of theirs.
            if let Some(r) = self.refused.as_mut().filter(|r| r.0 == e.id && r.1.contains(asks::OTHER) && was.is_some_and(|w| w.2 != p.1)) {
                r.1 = asks::ANEW.into();
                (e.failed, new) = (Some(asks::again(&r.1)), true);
            }
            self.whose.insert(e.id.clone(), (e.asked_as.clone(), mark, p.1.clone()));
        }
        if new {
            self.over = None;
        }
        new
    }
    /// The ID of that session, or nothing if ph named none.
    fn whose(&self, id: &str) -> String {
        self.whose.get(id).map_or(String::new(), |w| w.2.clone())
    }
    /// Which cards are in doubt: only as long as there is something on them that a key would send, or something that ph may have and they took away.
    fn doubted(&mut self) {
        for e in &mut self.entries {
            e.unproved = self.unproved.get(&e.id).cloned().unwrap_or_default();
            e.doubt = self.doubts.get(&e.id).is_some_and(|d| e.drafts() > 0 || e.early().is_some() || d.unlike(e));
        }
    }

    fn list(&mut self) {
        self.job(Job::List(self.written, self.rows.clone()));
    }

    fn job(&mut self, j: Job) {
        // With an ID it goes out at once and by itself: ph looks for their key only for some seconds, and store.py can take longer.
        if let Job::Tell(id, name, text) = &j && asks::known() && !name.is_empty() {
            let (to, id, name, text) = (self.replies.0.clone(), id.clone(), name.clone(), text.clone());
            clock::spawn(move || drop(to.send(asks::Reply::Job(id, asks::floor(&text, &name).map(|_| name)))));
            return;
        }
        self.written += !matches!(j, Job::List(..)) as u64;
        if let Some(jobs) = &self.jobs {
            self.pending.fetch_add(1, Relaxed);
            let _ = jobs.send(j);
        }
    }

    /// No to a question that only its tab can answer: it stands under Open from now on, also after a start, until its session asks something else.
    fn move_down(&mut self, e: usize) {
        let mark = asks::low_mark(&self.entries[e]);
        if !self.low.contains(&mark) {
            self.low.push(mark);
            // Those of questions that are over go in time.
            self.low.drain(..self.low.len().saturating_sub(50));
            let all = self.low.join("\n");
            self.remember(LOW, &all);
        }
        if self.entry {
            self.back();
        }
        self.asks_due = true;
        FRESH.store(true, Relaxed);
        self.says = "nothing is pressed, and it stands under Open now".into();
    }
    /// Yes or no to the whole entry. It goes out at once, with all comments.
    fn decide(&mut self, e: usize, yes: bool) {
        if self.entries[e].over {
            return self.says = self.entries[e].says_over().into();
        }
        // Neither is an answer, so nothing is written down and nothing goes out.
        if yes && self.entries[e].in_tab {
            self.focus(&self.entries[e].go);
            return self.says = "to its tab".into();
        }
        if !yes && self.entries[e].tab_only {
            return self.move_down(e);
        }
        let en = &mut self.entries[e];
        self.says = if en.yes.is_empty() {
            "nothing to say yes or no to here: write a comment".into()
        } else if !en.asks() {
            "that was sent already: write a comment".into()
        } else if !en.each.is_empty() && en.each.iter().all(|q| q.said.is_some()) && en.each.iter().any(|q| q.said.is_some_and(|s| s.0 != yes)) {
            // An answer to all never goes over one that was given by itself.
            "each has its answer: C-a C-a Enter sends them".into()
        } else {
            if en.each.is_empty() {
                (en.said, en.was) = (Some((yes, None)), None);
            }
            for q in en.each.iter_mut().filter(|q| q.said.is_none()) {
                (q.said, q.was) = (Some((yes, None)), None);
            }
            self.decided(e);
            return self.send(e, false);
        };
        self.fit();
    }

    /// Yes or no to one of several things.
    fn decide_one(&mut self, e: usize, i: usize, yes: bool) {
        if self.entries[e].over {
            return self.says = self.entries[e].says_over().into();
        }
        let Ask { said, was, .. } = &mut self.entries[e].each[i];
        *was = None;
        match said {
            Some((_, Some(_))) => self.says = "that was sent already: write a comment".into(),
            _ => *said = if *said == Some((yes, None)) { None } else { Some((yes, None)) },
        }
        self.decided(e);
    }

    fn decided(&mut self, e: usize) {
        self.refused = None;
        self.over = None;
        self.fit();
        let _ = self.save(e);
    }

    /// A click on an answer: y or n, or one of those in EACH.
    fn pick(&mut self, e: usize, k: &str) {
        match EACH.iter().position(|q| q.0 == k || q.1 == k) {
            Some(i) => self.press(e, if EACH[i].0 == k { "a click on a yes" } else { "a click on a no" }, |a| a.decide_one(e, i, EACH[i].0 == k)),
            None => self.press(e, if k == "y" { "a click on Yes" } else { "a click on No" }, |a| a.decide(e, k == "y")),
        };
    }

    /// The entry that comes once this one is sent.
    fn after(&self, was: usize) -> Option<usize> {
        let n = self.entries.len();
        (was + 1..n).chain(0..was).find(|i| self.entries[*i].state == "open" && !self.entries[*i].over && self.entries[*i].go.is_empty() && !self.entries[*i].ask)
    }

    /// Where the mark goes in the list once a card has its answer and the others have moved up: to what stands in its place now, or above that if
    /// nothing there waits. None if nothing waits any more.
    fn stays(&self, was: usize) -> Option<usize> {
        (0..self.entries.len().min(was + 1)).rev().find(|i| self.entries[*i].group() < 3 && !self.hidden(*i))
    }

    /// Nothing went out, and the card says why.
    fn stays_here(&mut self, e: usize, why: String) {
        self.says = format!("not sent: {why}");
        self.refused = Some((self.entries[e].id.clone(), self.says.clone()));
        self.entries[e].failed = Some(asks::again(&self.says));
        self.fit();
    }

    /// All that is new on an entry goes to the phantom. Then the list is there, at the next open one, or that one as a page.
    fn send(&mut self, was: usize, on: bool) {
        self.hear();
        if self.entries[was].only_dots() {
            self.says = "not sent: only a dot. Write a word".into();
            return;
        }
        if self.away.contains_key(&self.entries[was].id) {
            self.says = "that is on its way".into();
            return;
        }
        if self.entries[was].ask {
            return self.ask_send(was);
        }
        self.place_words_now(was);
        let mut enters = None;
        // Only they can say what counts in place of an answer that may be with ph and that they took away.
        let record = self.doubts.get(&self.entries[was].id).and_then(|d| json::parse(&d.record));
        let taken = record.and_then(|j| self.entries[was].unlike(&j).into_iter().find(|q| q.1.is_none()).map(|q| q.0.to_string()));
        if let Some(name) = taken {
            return self.stays_here(was, format!("your answer to {name} may have gone out already. Press y or n for it once more"));
        }
        if self.entries[was].drafts() == 0 {
            self.says = if self.entries[was].early().is_some() { "that answer is from before: answer it once more" } else { "nothing new to send" }.into();
            return;
        }
        // Nothing goes out over older words that nobody can read, or that were put aside: neither to the phantom nor into a session.
        if self.open.as_ref().is_some_and(|o| self.entry && o.e == was && !o.as_made()) {
            return self.stays_here(was, asks::REWRITTEN.into());
        }
        if let Some(why) = self.entries[was].not_sound(&self.dir, self.unsaved.contains_key(&self.entries[was].id)) {
            return self.stays_here(was, why);
        }
        if asks::known() && self.entries[was].picks() > 0 && self.entries[was].changed(&self.dir) {
            self.list();
            return self.stays_here(was, "the card has changed since. Read it, and press y or n once more".into());
        }
        // A message in doubt is behind this one, for its session and for the phantom: what ph has of it is left out, and else it is named.
        let doubt = self.doubts.get(&self.entries[was].id).map(|d| d.record.clone());
        let there = doubt.as_ref().and_then(|_| asks::Answers::there());
        if doubt.is_some() && there.is_none() {
            return self.stays_here(was, "the list of what ph has cannot be read, and this may have gone out already. Try it again".into());
        }
        if doubt.is_some() && self.entries[was].early().is_some() {
            return self.stays_here(was, "your answer may have gone out already. Press y or n once more, and your words go along".into());
        }
        let behind = |key: &str| self.entries[was].behind(doubt.as_deref().unwrap_or(""), key, &there.clone().unwrap_or_default());
        let (entered, told) = (behind("id"), behind("tell"));
        let e = &entered.e;
        if let (false, Some((yes, None))) = (e.go.is_empty(), e.said) {
            let words = if yes { &e.enter.0 } else { &e.enter.1 };
            let words = &if let Some((old, _, came)) = e.instead { format!("{words}\nThis is in place of the {} before{}", if old { "yes" } else { "no" }, if came { "" } else { ", if that one came" }) } else { words.clone() };
            if !self.enters {
                self.refused = Some((e.id.clone(), asks::NOT_YET.into()));
                self.says = asks::NOT_YET.into();
                self.fit();
                return;
            }
            // What they wrote beside it can change what the answer means, so the session never gets the one without the other.
            let wrote = asks::comments(e);
            let words = if wrote.is_empty() { words.clone() } else { format!("{words}\nAnd a comment beside it, which counts where it says something else: {wrote}") };
            enters = Some((e.go.clone(), e.short.clone(), yes, e.title.clone(), words.clone(), self.name(was, &words)));
        }
        self.refused = None;
        let kept = self.save(was);
        let t = now();
        let mut away = Away { at: t, mark: asks::mark(&self.entries[was]), ..Away::default() };
        let mut tell = None;
        if asks::known() {
            // What is not on the disk is not sent: after an end in between nobody would know that it was.
            let e = &self.entries[was];
            let (text, mark) = (told.e.message(), asks::mark(e));
            // Nothing is new: the same words once more under their old name. ph takes a name only once, and says no if it has other words under it.
            let (name, text, old, came) = match json::parse(&told.record).filter(|_| told.again) {
                Some(j) => (j.get("tell").str().to_string(), j.get("text").str().to_string(), j.get("old").str().to_string(), j.get("came").yes()),
                None => (self.name_with(was, &text, &told.e.allows()), text, told.record, told.came),
            };
            // Its session has it already, by the name from then.
            let had = json::parse(&entered.record).filter(|_| entered.came && !e.go.is_empty()).map(|j| j.get("id").str().to_string());
            away.name = enters.as_ref().map(|e| e.5.clone()).or(had).unwrap_or(name.clone());
            away.record = e.record(&away.name, &name, &mark, &text, t, &old, came);
            if let Err(why) = kept.and_then(|_| write_typed(&self.dir, &e.id, "sent", &away.record)) {
                return self.stays_here(was, format!("the disk takes nothing: {why}. Your words are kept, send it again"));
            }
            tell = Some(Job::Tell(e.id.clone(), name, text));
            let _ = std::fs::remove_file(typed(&self.dir, &e.id, "doubt"));
            self.doubts.remove(&self.entries[was].id);
            self.entries[was].doubt = false;
        }
        let next = if self.at_work { Some(self.entries[was].id.clone()) } else { self.after(was).map(|n| self.entries[n].id.clone()) };
        let on = on && !self.at_work;
        let e = &mut self.entries[was];
        away.was = (e.state.clone(), e.holds);
        let (id, keys, what) = (e.id.clone(), e.keys(), e.going());
        for list in [&mut e.notes, &mut e.whole] {
            list.retain(|n| n.sent.is_some() || !n.text.trim().is_empty());
            list.iter_mut().filter(|n| n.sent.is_none()).for_each(|n| n.sent = Some(t));
        }
        for said in std::iter::once(&mut e.said).chain(e.each.iter_mut().map(|q| &mut q.said)) {
            if let Some((_, sent @ None)) = said {
                *sent = Some(t);
            }
        }
        if e.state == "open" && e.leaves() {
            (e.state, e.holds, e.wrote) = ("progress".into(), false, t);
        }
        away.what = what.clone();
        self.away.insert(id.clone(), away);
        self.entries[was].away = true;
        self.goes_anew(was);
        let job = tell.unwrap_or(Job::Send(id.clone(), keys));
        match enters {
            // Into the session first, beside the screen, and what it took is written down then.
            Some((pane, short, yes, title, words, name)) => {
                self.later.insert(id.clone(), job);
                let (to, id, session) = (self.replies.0.clone(), id.clone(), self.whose(&id));
                clock::spawn(move || drop(to.send(asks::Reply::Entered(id, name.clone(), asks::enter(&pane, &session, &short, yes, &title, &words, &name)))));
            }
            None => self.job(job),
        }
        self.places.remove(&id);
        // It waits no more, so all behind it have moved up.
        sorted(&mut self.entries, &self.dir);
        (self.over, self.open, self.head) = (None, None, None);
        let next = if on || self.at_work { next.and_then(|id| self.entries.iter().position(|e| e.id == id)) } else { self.stays(was) };
        let (spare, head) = std::mem::take(&mut self.spare);
        match next {
            Some(n) if !on => {
                self.sel = n;
                self.entry = false;
                self.says = format!("sending: {what}");
                self.settle();
            }
            Some(n) => {
                self.sel = n;
                if let Some(mut o) = spare.filter(|o| o.id == self.entries[n].id) {
                    o.e = n;
                    (self.open, self.head) = (Some(o), head);
                }
                self.show(n, if self.entry { 2 } else { 0 });
                self.says = format!("sending: {what}. This is the next open card");
            }
            None => {
                self.sel = self.entries.iter().position(|e| e.id == id).unwrap_or(0);
                self.entry = false;
                self.says = format!("sending: {what}. Nothing else is open");
                self.settle();
            }
        }
    }

    /// Whether the card with the mark is whole on the screen: with the wheel the list goes on without it.
    fn mark_seen(&mut self) -> bool {
        let ch = self.size.cell.1 as f64;
        let (from, high) = ((self.osel_to() / ch) as i64, (self.osel_high() / ch) as i64);
        self.over.is_none() || from >= self.otop_to && from + high < self.otop_to + (self.size.rows + self.pace.rows - self.pace.high()) as i64
    }

    /// The list never ends above the foot of the screen.
    fn keep_in(&mut self) {
        // This lays the list out.
        self.osel_to();
        let (ch, rows) = (self.size.cell.1 as f64, (self.size.rows + self.pace.rows - self.pace.high()) as i64 - 1);
        let all = self.over.as_ref().map_or(0.0, |o| o.2);
        self.otop_to = self.otop_to.clamp(0, ((all / ch) as i64 - rows).max(0));
    }

    /// The overview with the chosen entry in view, and all of it where it belongs.
    fn settle(&mut self) {
        let ch = self.size.cell.1 as f64;
        let rows = (self.size.rows + self.pace.rows - self.pace.high()) as i64 - 1;
        let to = self.osel_to();
        let high = self.over.as_ref().map_or(0.0, |o| o.2);
        let row = (to / ch) as i64;
        if row < self.otop_to + 2 {
            self.otop_to = row - 3;
        }
        let below = row + (self.osel_high() / ch) as i64;
        // One row of what comes next stays in sight.
        if below >= self.otop_to + rows - 1 {
            self.otop_to = below + 2 - rows;
        }
        self.otop_to = self.otop_to.clamp(0, ((high / ch) as i64 - rows).max(0));
    }

    /// A card opens by its ID from outside: ph reads in .ids which there are, and writes the one that was clicked into .open. True if the screen has changed.
    fn asked_for(&mut self) -> bool {
        let ids: String = self.entries.iter().filter(|e| !e.short.is_empty()).map(|e| format!("{}\n", e.short)).collect();
        if ids != self.ids {
            let new = self.dir.join(".ids.new");
            if std::fs::write(&new, &ids).is_ok() && std::fs::rename(&new, self.dir.join(".ids")).is_ok() {
                self.ids = ids;
            }
        }
        let file = self.dir.join(".open");
        let Ok(id) = std::fs::read_to_string(&file) else { return false };
        let id = id.trim().to_string();
        // What somebody types is never left for another card. It opens once that is ended.
        if self.entry && self.open.as_ref().is_some_and(|o| o.typing()) {
            let says = format!("#{id} waits: end your comment first");
            return std::mem::replace(&mut self.says, says.clone()) != says;
        }
        let _ = std::fs::remove_file(&file);
        self.help(false);
        let Some(i) = self.entries.iter().position(|e| e.short == id && !e.over).or_else(|| self.entries.iter().position(|e| e.short == id)) else {
            self.says = format!("#{} is settled", id.chars().take(8).collect::<String>());
            return true;
        };
        if self.entry && self.open.as_ref().is_some_and(|o| o.e == i && o.at_home()) {
            return true;
        }
        if self.entry {
            self.back();
            self.trans = None;
        }
        let work = self.entries[i].group() == WORK;
        if self.at_work != work {
            self.show_work(work);
        }
        if work {
            self.tag.clear();
            self.over = None;
        }
        // Showing the work can move them.
        let Some(i) = self.entries.iter().position(|e| e.short == id) else { return true };
        if self.hidden(i) {
            self.wide = true;
            self.over = None;
        }
        self.sel = i;
        self.settle();
        self.show(i, 0);
        true
    }

    /// The row of the screen that the chosen entry has in the overview.
    fn sel_row(&mut self) -> i64 {
        (self.osel_to() / self.size.cell.1 as f64) as i64 - self.otop_to
    }

    /// Where the title of the chosen entry is on the screen, in the list.
    fn listed(&mut self) -> (f64, f64, f64) {
        let (u, _, ch) = self.dims();
        self.overview();
        let t = self.over.as_ref().and_then(|o| o.1.iter().find(|r| r.e == self.sel)).map_or((58.0 * u, ch, 15.5), |r| r.title);
        (t.0, t.1 - self.otop_to as f64 * ch, t.2 / self.large())
    }

    /// How the list looks, for the next start. Without a word it would look kept until then.
    fn remember(&mut self, file: &str, what: &str) {
        if let Err(e) = std::fs::write(self.dir.join(file), what) {
            self.says = format!("not kept for the next start: {e}");
        }
    }

    /// To the tab of a session, by ph and beside the screen. Only what fails comes back.
    fn focus(&self, pane: &str) {
        let (pane, to) = (pane.to_string(), self.replies.0.clone());
        clock::spawn(move || {
            let why = match ph().args(["focus", &pane]).stderr(std::process::Stdio::piped()).output() {
                Ok(o) if o.status.success() => return,
                Ok(o) => String::from_utf8_lossy(&o.stderr).lines().last().unwrap_or("ph did not say why").trim_start_matches("ph: ").to_string(),
                Err(e) => e.to_string(),
            };
            let _ = to.send(asks::Reply::Focus(format!("the tab of {pane} did not open: {why}")));
        });
    }

    fn show(&mut self, e: usize, kind: u8) {
        // What was said last may be of another card. A key clears it by itself, a click does not.
        self.says.clear();
        while self.prepare(e) {}
        if self.open.is_none() {
            self.entry = false;
            return self.settle();
        }
        let was = std::mem::replace(&mut self.entry, true);
        self.at = At::Page;
        // The page has the whole pane from the first picture on, so nothing jumps at the end. The strip leaves with the list.
        let strip = if was { Vec::new() } else { self.pace_pics() };
        let more = self.pace_fit();
        if !was {
            self.list_top = self.otop_to;
            (self.otop_to, self.otop) = (self.otop_to - more, self.otop - more as f64);
        }
        // For the next entry the list is not on the screen, and not laid out for it.
        let (row, title) = if kind == 2 { (0, (0.0, 0.0, 1.0)) } else { (self.sel_row(), self.listed()) };
        let old = self.last.iter().map(|r| if r.2 > 0 { r.1 } else { r.0 }).collect();
        let high = (self.osel_high() / self.size.cell.1 as f64) as i64;
        self.trans = Some(Trans { kind, since: Instant::now(), row, high, title, old, strip });
    }

    /// The first entry of a section.
    fn first(&self, g: usize) -> usize {
        self.entries.iter().position(|e| e.group() == g).unwrap_or(0)
    }
    /// Whether it is behind "and N more". Nothing that waits for them ever is.
    fn hidden(&self, i: usize) -> bool {
        let work = self.entries.get(i).is_some_and(|e| e.group() == WORK);
        if self.at_work || work {
            return self.at_work != work || !self.tagged(i);
        }
        !self.wide && self.entries.get(i).is_some_and(|e| e.group() == PROGRESS) && i >= self.first(PROGRESS) + FEW
    }
    /// Whether all that is in progress is shown, if one is there and it is more than a few.
    fn folds(&self) -> Option<bool> {
        if self.at_work {
            return None;
        }
        let there = |e: &&Entry| e.group() == PROGRESS;
        (self.entries.get(self.sel).is_some_and(|e| there(&e)) && self.entries.iter().filter(there).count() > FEW).then_some(self.wide)
    }

    /// The entry that is chosen. None where the screen is empty, also when the other one, the Floor or the Work, has some.
    fn chosen(&self) -> Option<&Entry> {
        self.entries.get(self.sel).filter(|e| (e.group() == WORK) == self.at_work)
    }

    fn over_key(&mut self, k: &str) {
        self.says.clear();
        let n = self.entries.len().max(1);
        match k {
            "\x7f" | "q" if self.at_work => self.show_work(false),
            "p" => self.pace_key(),
            "v" if self.at_work => {}
            // Beside the phantom nobody closes it: q goes over to the talk.
            "q" | "\x03" if self.beside => {
                self.focus("phantom");
            }
            "q" | "\x03" => STOP.store(true, Relaxed),
            "v" => {
                self.cards = !self.cards;
                self.over = None;
                self.remember(".view", if self.cards { "cards" } else { "lines" });
            }
            "\t" | "\x1b[Z" if self.at_work => self.next_tag(k == "\t"),
            // What is in progress shows all of its rows, or few again.
            "\t" => {
                if let Some(wide) = self.folds() {
                    self.wide = !wide;
                    if wide {
                        self.sel = self.sel.min(self.first(PROGRESS) + FEW - 1);
                    }
                    self.over = None;
                    self.remember(".wide", if wide { "few" } else { "all" });
                }
            }
            // Half a screen or a whole one, and the entry that is there.
            "\x04" | "\x15" | "\x1b[6~" | "\x1b[5~" => {
                let by = self.size.rows as f64 * self.size.cell.1 as f64 / if k.len() == 1 { 2.0 } else { 1.0 };
                let to = self.osel_to() + if matches!(k, "\x04" | "\x1b[6~") { by } else { -by };
                let near = self.over.as_ref().and_then(|o| o.1.iter().min_by(|a, b| (a.y - to).abs().total_cmp(&(b.y - to).abs()))).map(|r| r.e);
                self.sel = near.unwrap_or(self.sel);
            }
            "j" | "\x1b[B" => self.sel = (self.sel + 1..n).find(|i| !self.hidden(*i)).unwrap_or(self.sel),
            "k" | "\x1b[A" => self.sel = (0..self.sel).rfind(|i| !self.hidden(*i)).unwrap_or(self.sel),
            "g" | "\x1b[H" => self.sel = (0..n).find(|i| !self.hidden(*i)).unwrap_or(0),
            "G" | "\x1b[F" => self.sel = (0..n).rfind(|i| !self.hidden(*i)).unwrap_or(0),
            "t" | "\r" | "l" | "\x1b[C" if self.on.moved => self.says = LOOK.into(),
            "t" if self.chosen().is_some_and(|e| !e.go.is_empty()) => {
                self.focus(&self.entries[self.sel].go);
                self.says = "to its tab".into();
            }
            "\r" | "l" | "\x1b[C" if self.chosen().is_some() => return self.show(self.sel, 0),
            // It is answered only where all of it stands.
            "y" | "n" | "o" | "O" if self.chosen().is_some() => self.says = "Enter opens the card, and there it is answered".into(),
            _ => {}
        }
        self.settle();
    }


    fn key(&mut self, k: &str) {
        // On a busy Mac the next key can be read before the one that was held back long enough.
        self.held(k.chars().count() != 1 || k.chars().any(char::is_control));
        // A ph that takes our letters says by signs of its own when C-a is on, and which letter came after it. Then nothing else answers.
        if let Some(n) = k.strip_prefix("\x1b[9").and_then(|k| k.strip_suffix('~')).filter(|n| n.len() == 3).and_then(|n| n.parse::<u32>().ok()).filter(|_| asks::one()) {
            let led = self.lit.take().is_some();
            if n == 1 {
                self.light();
            }
            if let Some(c) = char::from_u32(n).filter(|c| led && self.lights() && self.letters().contains(*c)) {
                self.says.clear();
                self.answers(&c.to_string());
            }
            return;
        }
        if !asks::one() && self.lit.take().is_some() {
            self.says.clear();
            return self.answers(k);
        }
        // Also where nothing can be answered: what comes after a C-a never does what it does alone.
        if k == "\x01" && self.entry && !self.helping && self.open.as_ref().is_some_and(|o| o.leads().is_none()) {
            if !asks::one() {
                self.says.clear();
                self.lit = Some(Instant::now());
            }
            return;
        }
        if !self.words(k) {
            self.act(k);
        }
    }

    fn act(&mut self, k: &str) {
        // A key counts at once, also while the list still comes back.
        if self.lands() {
            self.land();
        }
        // Any key leads back from there, and one of the row to its screen.
        if self.helping {
            if k == "?" || !self.row_key(k) {
                self.help(false);
                let from = std::mem::take(&mut self.asked_from);
                if !from.is_empty() {
                    self.go_to(from);
                }
            }
            return;
        }
        if self.row_key(k) {
            return;
        }
        if self.entry { self.entry_key(k) } else { self.over_key(k) }
    }

    fn back(&mut self) {
        self.hear();
        // What became of an answer has been read, so its card can go.
        if let Some(e) = self.open.as_ref().map(|o| o.e).and_then(|i| self.entries.get_mut(i)).filter(|e| e.over && e.unsent() == 0) {
            e.failed_as.clear();
            self.refused = None;
            self.asks_due = true;
        }
        if let Some(o) = &self.open {
            self.places.insert(o.id.clone(), o.r.line());
        }
        self.entry = false;
        self.spare = (None, None);
        self.otop_to = self.list_top;
        self.settle();
        // The strip comes back with the list, which has its own height once it has landed.
        self.list_top = self.otop_to;
        self.otop_to -= self.pace.high() as i64 - self.pace.rows as i64;
        (self.otop, self.osel) = (self.otop_to as f64, self.osel_to());
        let strip = self.pace_pics();
        let row = self.sel_row();
        let high = (self.osel_high() / self.size.cell.1 as f64) as i64;
        self.trans = Some(Trans { kind: 1, since: Instant::now(), row, high, title: self.listed(), old: Vec::new(), strip });
    }

    /// Whether the list is on its way back.
    fn lands(&self) -> bool {
        self.trans.as_ref().is_some_and(|t| t.kind == 1)
    }
    /// The list is where it belongs, at once. Also where a card went away by itself.
    fn land(&mut self) {
        if self.lands() {
            self.trans = None;
        }
        if self.pace_fit() != 0 && !self.entry {
            self.otop_to = self.list_top;
            self.settle();
            (self.otop, self.osel) = (self.otop_to as f64, self.osel_to());
        }
    }
    /// How far the movement is, from 0 to 1.
    fn gone(&self) -> f64 {
        self.trans.as_ref().map_or(1.0, |t| (t.since.elapsed().as_secs_f64() * 1000.0 + 14.0) / if t.kind == 2 { SWIPE } else { OPENS })
    }
    /// A row of the list while it moves, with the strip above it.
    fn list_row(&mut self, y: i64, strip: &[u32]) -> u32 {
        match usize::try_from(y).ok().and_then(|y| strip.get(y)) {
            Some(id) => *id,
            None => self.over_row(y),
        }
    }

    fn mouse(&mut self, b: u32, x: f64, y: f64, press: bool) {
        // It has left our pane, by ph and as in kitty. The place in it means nothing.
        if b & 256 != 0 {
            self.pointer = None;
            return self.pace_at(None);
        }
        self.pointer = Some((x, y));
        if press && self.lands() {
            self.land();
        }
        let (u, _, ch) = self.dims();
        let high = self.pace.rows as f64 * ch;
        self.pace_at((y < high).then(|| x - (self.left * self.size.cell.0) as f64));
        // Only the strip hears a pointer that moves with no button down.
        if y < high || b & 0x23 == 0x23 {
            return;
        }
        let lit = self.lit.take().is_some();
        let y = y - high;
        // The row of keys, on every screen.
        if (y / ch) as usize >= self.size.rows {
            let col = (x / self.size.cell.0 as f64) as usize;
            let key = self.row(self.here()).keys.iter().find(|k| (k.1..k.2).contains(&col)).map(|k| k.0);
            return match key {
                Some("\x7f") if b == 0 && press => self.act("\x7f"),
                Some(k) if b == 0 && press => self.go_to(k.into()),
                _ => {}
            };
        }
        if self.helping {
            return;
        }
        let x = x - (self.left * self.size.cell.0) as f64;
        let row = (y / ch) as i64;
        if let Some(e) = self.open.as_ref().filter(|_| self.entry).map(|o| o.e) {
            let over = self.over_page(e);
            if row == self.size.rows as i64 - 1 && b == 0 && press && self.reads(e) {
                let key = self.card_foot.as_ref().and_then(|f| f.2.iter().find(|h| x >= h.0 && x < h.1)).map(|h| h.2);
                return match key {
                    Some("\x01") => self.light(),
                    Some(k) if lit => self.answers(k),
                    Some(k) => self.act(k),
                    None => (),
                };
            }
            // The page has the mouse whole: moves with the button down, letting go, the wheel both ways.
            if row >= over || b != 0 || !press {
                self.hear();
                let (all, up) = self.above(e);
                let Some(o) = &mut self.open else { return };
                // The wheel takes the questions away before the page moves, and brings them back when it is at its top.
                if b == 65 && up < all && o.at_home() {
                    o.up = up + 3;
                    return;
                }
                let (was, typing) = (o.signs(), o.typing());
                o.r.mouse(b, x, y - over as f64 * ch, press);
                if b == 64 && o.at_home() && was == o.signs() {
                    o.up = (up - 3).max(0);
                }
                return self.hear_as(typing);
            }
            if row >= HEAD {
                let up = self.above(e).1;
                let hit = self.strip(e).and_then(|s| s.2.iter().find(|h| h.0.has(x, y + (up - HEAD) as f64 * ch)).map(|h| h.1));
                return hit.map_or((), |k| self.pick(e, k));
            }
            let tab = self.head.as_ref().and_then(|h| h.2.iter().find(|t| x >= t.0 && x < t.1)).map(|t| t.2);
            if row >= 1 && let Some(to) = tab {
                match to {
                    At::Yes | At::No => self.pick(e, if to == At::Yes { "y" } else { "n" }),
                    At::Send => drop(self.press(e, "a click on Send", |a| a.send(e, false))),
                    At::Part(p) => self.part(p),
                    _ => self.part_top(),
                }
            } else if x < 60.0 * u {
                self.back();
            }
            return;
        }
        if b == 64 || b == 65 {
            self.otop_to += if b == 64 { -1 } else { 1 };
            self.overview();
            let high = self.over.as_ref().map_or(0.0, |o| o.2);
            self.otop_to = self.otop_to.clamp(0, ((high / ch) as i64 - (self.size.rows as i64 - 1)).max(0));
            self.otop = self.otop_to as f64;
            return;
        }
        if !press || b != 0 {
            return;
        }
        if row == self.size.rows as i64 - 1 {
            let key = self.foot.as_ref().and_then(|f| f.2.iter().find(|h| x >= h.0 && x < h.1)).map(|h| h.2);
            return key.map_or((), |k| self.key(k));
        }
        let at = y + self.otop.round() * ch;
        if let Some((i, k)) = self.over_hits.iter().find(|h| h.0.has(x, at)).map(|h| (h.1, h.2)) {
            let answers = matches!(k, "y" | "n") && !self.entries[i].ask && self.entries[i].go.is_empty();
            if !answers && !self.stands(&self.entries[i].id.clone(), false) {
                return self.says = LOOK.into();
            }
            // Of a card that the edge of the screen cuts not all has been seen, so its Yes and No only open it.
            let (from, rows) = (self.otop.round() * ch, (self.size.rows - 1) as f64 * ch);
            let whole = self.over.as_ref().and_then(|o| o.1.iter().find(|r| r.e == i)).is_some_and(|r| r.y >= from && r.y + r.high <= from + rows + 1.0);
            self.sel = i;
            return match k {
                // It is answered only where all of it stands.
                // Beside an answer goes what is not sent on it, and the row has only the number of that: what was not typed here is read first.
                "y" | "n" if answers && whole && !self.entries[i].unsent_words().into_iter().any(|w| !self.own.contains(&(self.entries[i].id.clone(), w))) => self.pick(i, k),
                "y" | "n" => self.show(i, 0),
                _ => self.over_key(k),
            };
        }
        let hit = self.over.as_ref().and_then(|o| o.1.iter().find(|r| at >= r.y && at < r.y + r.high)).map(|r| r.e);
        if let Some(i) = hit {
            if !self.stands(&self.entries[i].id.clone(), false) {
                return self.says = LOOK.into();
            }
            self.sel = i;
            self.osel = self.osel_to();
            self.show(i, 0);
        }
    }

    // ---- movement ----

    fn moving(&mut self) -> bool {
        let to = if self.entry { self.osel } else { self.osel_to() };
        self.trans.is_some() || self.otop != self.otop_to as f64 || self.osel != to
    }

    /// The list goes a part of its way, by how long it is since the last picture. After 180 ms it is there.
    fn step(&mut self, ms: f64) {
        let part = if self.moved.elapsed() > Duration::from_millis(180) { 1.0 } else { 1.0 - (-ms / 28.0).exp() };
        let ease = |v: &mut f64, to: f64, near: f64| {
            *v += (to - *v) * part;
            if (to - *v).abs() < near {
                *v = to;
            }
        };
        let to = if self.entry { self.osel } else { self.osel_to() };
        ease(&mut self.otop, self.otop_to as f64, 0.5);
        ease(&mut self.osel, to, 1.0);
    }

    /// The pictures of all rows of the screen.
    fn frame(&mut self, p: f64) -> Vec<Row> {
        let (rows, cols) = (self.size.rows as i64, self.size.cols);
        let (u, _, ch) = self.dims();
        if self.trans.as_ref().is_some_and(|t| t.kind == 2 && t.old.len() != rows as usize) {
            self.trans = None;
        }
        let Some(t) = &self.trans else { return (0..rows).map(|y| (if self.entry { self.entry_row(y) } else { self.over_row(y) }, 0, 0)).collect() };
        let (kind, row, high, title, old, strip) = (t.kind, t.row, t.high, t.title, t.old.clone(), t.strip.clone());
        let e = 1.0 - (1.0 - p).powi(3);
        if kind == 2 {
            let d = (cols as f64 * e).round() as usize;
            return (0..rows).map(|y| if y == rows - 1 || d == cols { (self.entry_row(y), 0, 0) } else { (old[y as usize], self.entry_row(y), d) }).collect();
        }
        // What is above the row of the entry leaves upwards, what is under it downwards, and the page is between. Its
        // head goes up from that row by pixels, and the title in it grows from its size in the list.
        let e = if kind == 1 { 1.0 - e } else { e };
        let top = (title.1 - 16.0 * u).max(0.0) * (1.0 - e);
        let a = (top / ch) as i64;
        let b = ((row + high) as f64 + (rows - row - high) as f64 * e).round() as i64;
        let between = |from: f64, to: f64| from + (to - from) * e;
        let at = (between(title.0, 34.0 * u), (top - a as f64 * ch).round(), between(title.2, 1.0));
        let mut all = Vec::with_capacity(rows as usize);
        for y in 0..rows {
            let id = if y == rows - 1 {
                if self.entry { 0 } else { self.foot_row() }
            } else if y < a {
                self.list_row(y + row - a, &strip)
            } else if y >= b {
                self.list_row(y - (b - row - high), &strip)
            } else if y - a < HEAD + (at.1 > 0.0) as i64 {
                self.head_row(y - a, Some(at))
            } else {
                self.entry_row(y)
            };
            all.push((id, 0, 0));
        }
        all
    }

    fn draw(&mut self) {
        // C-a is for the card that it was pressed on.
        let now = self.on_screen().1;
        if self.entry && !self.on.cards.iter().map(|d| &d.is).eq(&now) {
            self.lit = None;
        }
        self.paint();
        let (place, cards) = self.on_screen();
        let (now, pointer) = (Instant::now(), self.pointer);
        self.on.up = self.gone_up();
        if place != self.on.place {
            (self.on.place, self.on.since, self.on.pointer) = (place, now, pointer);
        }
        let mut was: HashMap<String, Drawn> = std::mem::take(&mut self.on.cards).into_iter().map(|d| (d.is.0.clone(), d)).collect();
        self.on.cards = cards.into_iter().map(|is| was.remove(&is.0).filter(|d| d.is == is).unwrap_or(Drawn { is, since: now, pointer })).collect();
    }

    fn paint(&mut self) {
        for e in &mut self.entries {
            if e.unsaved != self.unsaved.contains_key(&e.id) {
                (e.unsaved, self.over) = (!e.unsaved, None);
            }
        }
        self.name_letters();
        self.stamp += 1;
        // The first picture after the key shows that it moves already.
        let p = self.gone();
        if p >= 1.0 || !self.lands() {
            self.land();
        }
        if p >= 1.0 {
            self.trans = None;
        }
        if self.entry {
            self.fit();
        }
        let keys = self.row(self.here()).text;
        if self.helping {
            if keys != self.row_was {
                let s = format!("\x1b[?2026h\x1b[0m\x1b[2J{}\x1b[{};1H\x1b[?7l{keys}\x1b[?7h\x1b[?2026l", self.help_page(), self.pace.rows + self.size.rows + 1);
                self.pace_anew();
                (self.row_was, self.out) = (keys, String::new());
                self.tty.write(&s);
                self.last.clear();
            }
            let strip = self.pace_rows();
            if !strip.is_empty() {
                let s = format!("{}\x1b[?2026h{strip}\x1b[39m\x1b[?2026l", std::mem::take(&mut self.out));
                self.tty.write(&s);
            }
            self.tell(self.in_words());
            return;
        }
        let rows = self.frame(p);
        let mut f = self.pace_rows();
        let (cols, down) = (self.size.cols, self.pace.rows);
        // The foot of the reader is text, and has the cursor while one searches.
        let foot = self.open.as_ref().filter(|_| self.entry).map_or((String::new(), None), |o| (o.r.foot().0.to_string(), o.r.foot().1));
        // ph's shader looks for what is selected only in rows whose cells are bold, which no cell of a picture shows.
        let put = |id: u32, from: usize, n: usize| if self.picked.contains(&id) { format!("\x1b[1m{}\x1b[22m", place(id, from, n)) } else { place(id, from, n) };
        for (y, r) in rows.iter().enumerate() {
            let text = y + 1 == rows.len() && r.0 == 0;
            if self.last.get(y) == Some(r) && !(text && foot != self.line) {
                continue;
            }
            f += &format!("\x1b[{};{}H", down + y + 1, self.left + 1);
            f += &if text { format!("\x1b[0m{} \x1b[0m\x1b[K", foot.0) } else { put(r.0, r.2, cols - r.2) + &put(r.1, 0, r.2) };
        }
        if keys != self.row_was {
            f += &format!("\x1b[{};1H\x1b[?7l{keys}\x1b[0m\x1b[K\x1b[?7h", down + self.size.rows + 1);
            self.row_was = keys;
        }
        if let Some(x) = foot.1.filter(|_| !f.is_empty()) {
            f += &format!("\x1b[{};{}H\x1b[?25h", down + rows.len(), self.left + x + 1);
        }
        self.line = foot;
        if !f.is_empty() || !self.after.is_empty() {
            let s = format!("{}\x1b[?2026h\x1b[?25l{f}\x1b[39m\x1b[?2026l{}", std::mem::take(&mut self.out), std::mem::take(&mut self.after));
            self.tty.write(&s);
        }
        self.last = rows;
        // Pictures that were long out of view go, the oldest first.
        if self.pics.len() > 520 {
            let mut by_age: Vec<(u64, u64, u32)> = self.pics.iter().map(|(k, v)| (v.1, *k, v.0)).collect();
            by_age.sort();
            let held = self.trans.as_ref().map_or(Vec::new(), |t| [&t.old[..], &t.strip].concat());
            let shown: Vec<u32> = self.last.iter().flat_map(|r| [r.0, r.1]).chain(held).chain(self.pace_ids()).collect();
            for (_, key, id) in by_age.into_iter().take(160).filter(|p| !shown.contains(&p.2)) {
                if let Some((id, _)) = self.pics.remove(&key) {
                    self.picked.remove(&id);
                }
                self.after += &term::delete(id);
                self.old.push((Instant::now(), self.tmp.join(format!("{id}.rgba"))));
            }
        }
        self.tidy();
        self.tell(self.in_words());
        let up = self.open.as_ref().map(|o| o.e).map_or(0, |e| self.above(e).1);
        if let Some(f) = &self.state_file {
            let s = match self.open.as_ref().filter(|_| self.entry) {
                Some(o) => {
                    let (e, line) = (&self.entries[o.e], o.place(o.r.line()).map_or(0, |p| p.1));
                    let part = match self.section(o) { 0 => o.sections(e).len() + 1, n => n };
                    let at = match self.at { At::Page => "page".into(), At::Yes => "yes".into(), At::No => "no".into(), At::Each(i, yes) => format!("{}{i}", if yes { "yes" } else { "no" }), At::Part(p) => format!("part{}", o.section(e, p)), At::Whole => "whole".into(), At::Send => "send".to_string() };
                    format!("screen=entry id={} at={at} home={} part={part} line={line} editing={} drafts={} comments={} pick={} lit={} refused={} leads={} pics={} up={} bar={} keys={}\n", e.id, o.at_home() as u8, o.foot().contains(" COMMENT") as u8, e.drafts(), e.notes.len() + e.whole.len(), e.all_said().map_or("nothing", |s| if s.0 { "yes" } else { "no" }), self.lit.is_some() as u8, self.refused.as_ref().is_some_and(|r| r.0 == e.id) as u8, o.leads().unwrap_or("none"), self.pics.len(), up, self.bar(o.e).map_or(String::new(), |b| b.0.replace(' ', "_")), self.card_foot.as_ref().filter(|_| self.reads(o.e)).map_or("", |f| &f.3))
                }
                None => format!("screen={} id={} row={} entries={} list={} bar={} keys={}\n", if self.at_work { "work" } else { "overview" }, self.entries.get(self.sel).map_or("", |e| &e.id), self.sel, self.entries.len(), self.otop_to, self.says.replace(' ', "_"), self.foot.as_ref().map_or("", |f| &f.3)),
            };
            says_it(f, &format!("{} {}\n", s.trim_end(), self.pace_state()));
        }
    }

    fn tell(&mut self, shown: String) {
        if shown != self.shown {
            says_it(&self.dir.join(".shown.txt"), &shown);
            self.shown = shown;
        }
    }

    /// The first line of what sessions read, on every screen. ph work takes from it which commit runs here.
    fn program(&self) -> String {
        let at = std::env::var("FLOOR_AT").ok().filter(|a| !a.is_empty()).map(|a| format!(" at {a}")).unwrap_or_default();
        format!("program {}{at} of {}, {}\n", std::process::id(), env!("CARGO_PKG_VERSION"), self.pace.says())
    }

    /// What is on the screen, in words, for sessions: they cannot read pictures. Of a comment only its line and whether it
    /// was sent, since what is not sent yet is nobody's business.
    fn in_words(&self) -> String {
        let mut out = self.program();
        if self.helping {
            return out + "the keys are shown, in place of the screen, and any key leads back\n";
        }
        let Some(o) = self.open.as_ref().filter(|_| self.entry) else {
            if self.at_work {
                return out + &self.work_words();
            }
            out += "the list\n";
            for (i, e) in self.entries.iter().enumerate() {
                if self.hidden(i) {
                    continue;
                }
                // As the pill on its card says it, also in the Top 5.
                let tag = if e.group() == 0 { format!(" {}", e.tag().to_lowercase()) } else { String::new() };
                let back = e.unproved_picks();
                let group = format!("{}{tag}{}", ["Top 5", "blocking", "open", "in progress", "to read"][e.group()], e.mine().into_iter().chain(e.before().filter(|_| back == 0 || !e.each.is_empty() && e.picks() > 0)).map(|m| format!(", {m}")).collect::<String>());
                out += &format!("{} {:3} {group}, {}: {} ({}, {} not sent{}{})\n", if i == self.sel { ">" } else { " " }, e.short, e.label(), e.told(), many(e.notes.len() + e.whole.len()), e.drafts() + back, if e.unsaved { ", only in memory" } else { "" }, e.score_says().map_or(String::new(), |s| format!(", {s}")));
            }
            for g in 1..LIST {
                let more = (0..self.entries.len()).filter(|i| self.entries[*i].group() == g && self.hidden(*i)).count();
                if more > 0 {
                    out += &format!("section {g}: and {more} more\n");
                }
            }
            return out;
        };
        let e = &self.entries[o.e];
        // The parts as the head counts them, so that a number that somebody says is the one that a session finds.
        let (sections, here) = (o.sections(e), self.section(o));
        // At what is asked no line of the page is meant, unless the summary belongs to it.
        let line = o.place(o.r.line()).filter(|p| o.section(e, p.0) == here).map_or(String::new(), |p| format!(", line {}", p.1));
        let at = if here == 0 { "at the line for the whole card".into() } else { format!("at part {here} of {}{line}", sections.len()) };
        // Whoever wants to start ph anew looks here first.
        if o.foot().contains(" COMMENT") {
            out += "a comment is open for typing\n";
        }
        out += &format!("entry {} {}, {}: {}\n{at}\n", e.short, e.id, e.label(), e.told());
        if e.asks() {
            out += &format!("yes: {}\nno: {}\n", asks::flat(&e.yes), asks::flat(&e.no));
        }
        out += &e.score_says().map_or(String::new(), |s| s + "\n");
        for (i, (name, _)) in sections.iter().enumerate() {
            out += &format!("part {}: {name}\n", i + 1);
            for n in e.notes.iter().filter(|n| e.parts.iter().position(|p| p.1 == n.part).is_some_and(|p| o.section(e, p) == i + 1)) {
                out += &format!("  comment on line {}, {}\n", n.line, if n.sent.is_some() { "sent" } else { "not sent" });
            }
        }
        out + &format!("on the whole: {}\n", many(e.whole.len()))
    }

    /// The files of pictures that are not shown any more.
    fn tidy(&mut self) {
        let now = Instant::now();
        self.old.retain(|(at, f)| {
            let keep = now.duration_since(*at) < Duration::from_secs(2);
            if !keep {
                let _ = std::fs::remove_file(f);
            }
            keep
        });
    }

    /// With nothing to do: get ready what one may want next. In the list the entry one is at, in an entry the rows near the
    /// ones in view and the entry that comes next. One thing at a time; false when there was nothing.
    fn ahead(&mut self) -> bool {
        self.made = false;
        let rows = self.size.rows as i64;
        if !self.entry {
            // A session that waits has no page.
            if self.entries.get(self.sel).is_none_or(|e| e.parts.is_empty()) {
                return false;
            }
            if self.prepare(self.sel) {
                return true;
            }
            // The head without its title, for the way there.
            self.head_row(0, Some((0.0, 0.0, 1.0)));
            for y in (0..rows - 1).take_while(|_| self.open.is_some()).collect::<Vec<_>>() {
                if !self.made {
                    self.entry_row(y);
                }
            }
        } else if let Some(body) = self.open.as_ref().map(|o| o.r.rows() as i64) {
            for d in 0..body {
                // First what is near, then the entry that comes after this one, then what is far.
                if d == body / 2 && self.prepare_next() {
                    if self.made {
                        break;
                    }
                    return true;
                }
                for y in [body + d, -1 - d] {
                    if !self.made {
                        self.page_row(y);
                    }
                }
                if self.made {
                    break;
                }
            }
        }
        if self.made {
            let s = std::mem::take(&mut self.out);
            self.tty.write(&s);
        }
        self.made
    }

    /// One step of getting the next entry ready. False when it is.
    fn prepare_next(&mut self) -> bool {
        let Some(n) = self.open.as_ref().and_then(|o| self.after(o.e)) else { return false };
        std::mem::swap(&mut self.open, &mut self.spare.0);
        std::mem::swap(&mut self.head, &mut self.spare.1);
        let more = self.prepare(n);
        if !more && self.open.is_some() {
            for y in 0..self.size.rows as i64 - 1 {
                if !self.made {
                    self.entry_row(y);
                }
            }
        }
        std::mem::swap(&mut self.open, &mut self.spare.0);
        std::mem::swap(&mut self.head, &mut self.spare.1);
        more || self.made
    }

    fn resize(&mut self, size: Size) {
        // Who has scrolled away from the mark stays there.
        let seen = self.entry || self.mark_seen();
        self.fit_in(size);
        self.row_was.clear();
        // Before the new picture, not after it: that left the board black until the next key.
        self.out += "\x1b[2J";
        for (id, _) in std::mem::take(&mut self.pics).into_values() {
            self.after += &term::delete(id);
            self.old.push((Instant::now(), self.tmp.join(format!("{id}.rgba"))));
        }
        self.last.clear();
        self.yes.clear();
        self.spare = (None, None);
        (self.over, self.head, self.bare, self.foot, self.card_foot, self.trans) = (None, None, None, None, None, None);
        // The reader keeps the line one is at, and what is being typed.
        self.fit();
        if seen { self.settle() } else { self.keep_in() }
        (self.otop, self.osel) = (self.otop_to as f64, self.osel_to());
    }

    /// The files once more, after so many seconds or, with no key waiting, when a helper has something new. True if there was something to draw.
    fn look_again(&mut self, seen: &mut Instant, secs: u64) -> bool {
        if seen.elapsed() < Duration::from_secs(secs) && (secs > 1 || !FRESH.load(Relaxed) && self.news.is_none()) {
            return false;
        }
        FRESH.store(false, Relaxed);
        *seen = Instant::now();
        // ph's word that one C-a is enough can come after the card is drawn.
        let one = std::mem::replace(&mut self.one, asks::one()) != asks::one();
        let new = self.watch() | self.know_whose() | self.asked_for() | one;
        if new {
            self.draw();
        }
        new
    }

    fn run(&mut self) -> Result<(), String> {
        // A check goes in here again and again, and draws the first picture itself.
        #[cfg(not(test))]
        self.settle();
        #[cfg(not(test))]
        self.draw();
        let (mut more, mut at, mut idle, mut seen) = (true, Instant::now(), Instant::now(), Instant::now());
        // self.files stays empty: what a helper wrote down during the first picture would be taken for known, and never read.
        while !STOP.load(Relaxed) {
            let moving = self.moving();
            // What is got ready ahead waits until he has rested a moment: it must not stand in the way of his next key.
            let rest = 120 - self.moved.elapsed().as_millis().min(120) as i32;
            let wait = if moving { 7 } else if more { rest } else if self.pending.load(Relaxed) > 0 { 50 } else { 200 };
            // The page or its comments may be written by somebody else.
            let wait = if self.entry { wait.min(500) } else { wait };
            let wait = if self.typed.held.is_some() || self.can.is_some() || !self.away.is_empty() { wait.min(20) } else { wait };
            let wait = if self.pace_waits() { wait.min(100) } else { wait };
            // A look for keys right when the last of it has stood long enough.
            let last = self.on.cards.iter().map(|d| d.since).fold(self.on.since, Instant::max) + STOOD;
            let wait = if self.on.quiet >= last { wait } else { wait.min(last.saturating_duration_since(Instant::now()).as_millis() as i32 + 1) };
            // What a key has set going shows right behind it: a page that is made anew, or the whole screen as for p and ?.
            let wait = if FRESH.load(Relaxed) || RESIZED.load(Relaxed) { 0 } else { wait };
            // A GIF on the open page shows its next picture when its time comes.
            let film = self.open.as_ref().filter(|_| self.entry && !self.helping).and_then(|o| o.r.moves()).map(|t| Instant::now() + t);
            let wait = film.map_or(wait, |t| wait.min(t.saturating_duration_since(Instant::now()).as_millis() as i32 + 1));
            if !self.tty.wait(wait) {
                break;
            }
            if RESIZED.swap(false, Relaxed) {
                let (size, _) = self.tty.ask();
                self.resize(size);
                self.draw();
            }
            self.hear_disk();
            if let Some(id) = self.unsaved.iter().find(|u| self.pending.load(Relaxed) == 0 && u.1.elapsed() >= Duration::from_secs(1)).map(|u| u.0.clone()) {
                match self.entries.iter().position(|e| e.id == id) {
                    Some(e) => {
                        self.unsaved.insert(id, Instant::now());
                        let _ = self.save(e);
                    }
                    None => drop(self.unsaved.remove(&id)),
                }
            }
            if self.entries.iter().any(|e| e.unsaved != self.unsaved.contains_key(&e.id)) {
                self.draw();
            }
            // After three seconds without a word the card says so.
            let quiet = self.away.values().any(|a| (3.0..3.5).contains(&(now() - a.at)));
            if quiet {
                self.over = None;
            }
            if self.hear_replies() || quiet {
                self.draw();
            }
            if self.slow.1.is_some_and(|t| t <= Instant::now()) {
                (self.can, self.slow.1) = (can(), None);
            }
            if let Some((mut child, since)) = self.can.take() {
                match child.try_wait() {
                    Ok(None) if since.elapsed() < Duration::from_secs(if self.slow.0 == 0 { 3 } else { 15 }) => self.can = Some((child, since)),
                    Ok(Some(done)) if done.success() => {
                        self.metrics = metrics();
                        if std::mem::take(&mut self.pace.gone) {
                            RESIZED.store(true, Relaxed);
                        }
                        self.draw();
                    }
                    Ok(Some(_)) => (self.pace.gone, _) = (true, RESIZED.store(true, Relaxed)),
                    // One that does not know the question has begun its screen, where nobody sees it.
                    _ => {
                        let _ = child.kill();
                        let _ = child.wait();
                        if !std::mem::replace(&mut self.pace.gone, true) {
                            RESIZED.store(true, Relaxed);
                        }
                        self.slow.0 += 1;
                        self.slow.1 = (self.slow.0 < 6).then(|| Instant::now() + Duration::from_secs(5 << self.slow.0));
                    }
                }
            }
            if self.pace_due() {
                self.draw();
            }
            let mut events = self.tty.events();
            let strip = (self.pace.rows * self.size.cell.1) as f64;
            // Away from the strip a pointer that only moves is nothing to do.
            if let Some(In::Mouse(_, x, y, _)) = events.iter().rfind(|e| matches!(e, In::Mouse(..))) {
                self.pointer = Some((*x, *y));
            }
            events.retain(|e| !matches!(e, In::Mouse(b, _, y, _) if b & 0x23 == 0x23 && *y >= strip && !self.pace_on()));
            if events.is_empty() {
                self.on.quiet = Instant::now();
                self.on.moved &= self.on.cards.iter().map(|d| d.since).fold(self.on.since, Instant::max).elapsed() < STOOD;
            }
            // A key comes before a new reading of the list.
            if events.is_empty() && self.look_again(&mut seen, 1) {
                more = true;
            }
            if !asks::one() && self.lit.is_some_and(|t| t.elapsed() >= LIT) {
                self.lit = None;
                self.draw();
            }
            if events.is_empty() && self.held(false) {
                (self.moved, at, more) = (Instant::now(), Instant::now(), true);
                self.step(14.0);
                self.draw();
                continue;
            }
            if events.is_empty() {
                if !moving && film.is_some_and(|t| t <= Instant::now()) {
                    self.draw();
                }
                if moving {
                    self.step(at.elapsed().as_secs_f64() * 1000.0);
                    at = Instant::now();
                    self.draw();
                    more = true;
                } else if more && rest == 0 {
                    more = self.ahead();
                } else {
                    self.tidy();
                }
                if self.entry && idle.elapsed() >= Duration::from_millis(500) {
                    idle = Instant::now();
                    if self.open.as_mut().is_some_and(|o| o.r.idle()) {
                        self.hear();
                        self.draw();
                    }
                }
                continue;
            }
            for e in events {
                match e {
                    In::Key(k) => self.key(&k),
                    In::Paste(t) => {
                        self.hear();
                        let typing = self.open.as_ref().is_some_and(|o| o.typing());
                        if let Some(o) = self.open.as_mut().filter(|_| self.entry) {
                            o.r.paste(&t);
                        }
                        self.hear_as(typing);
                    }
                    In::Mouse(b, x, y, press) => self.mouse(b, x, y, press),
                }
            }
            (self.moved, at, more) = (Instant::now(), Instant::now(), true);
            self.step(14.0);
            self.draw();
            // Also while keys keep coming the list is read.
            self.look_again(&mut seen, 2);
        }
        if STOP.load(Relaxed) { Ok(()) } else { Err("the terminal is gone".into()) }
    }
}

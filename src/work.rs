// ph work: the accepted work, a page for each piece in phantom/work. Where a piece stands is typed by nobody: it is looked up from the cards, the sessions of ph
// and git (src/work/look.rs). The one order of all work is in work/priority.md (src/work/order.rs), and what sessions and the phantom say to it in src/work/says.rs.
use crate::json::{self, J};
use crate::py::*;
use crate::store::{self, Store, answers, ask_ph, is_no, is_sent, is_short, pages, placed};
use std::cell::{OnceCell, RefCell};
use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use std::ffi::{CString, c_char, c_int, c_uint, c_void};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::rc::Rc;
use std::fs;

mod look;
mod order;
mod says;
use look::*;

const STEPS: [(&str, &str); 3] = [("R", "Research"), ("A", "ADRs"), ("V", "Verification")];
/// The lines at the top of a page, in their order.
static HEAD: [&str; 27] = [
    "id", "title", "project", "session", "branch", "steps", "page", "ends", "yes", "yes at", "source", "cards", "thought", "guess", "after", "found in", "order", "started", "ended", "took", "rest",
    "imported", "why", "proof", "seen by", "replaced by", "workstream",
];
/// The order in which they stand in the list.
const PLACES: [&str; 14] = [
    "waits for the host user", "to be ended", "not in use", "waits for a merge", "waits for a test run", "waits for another piece", "waits", "stands still", "unknown", "at work", "next", "needs a card", "done", "dropped",
];
/// What the last word of a session can be.
const WORDS: [&str; 10] = ["given", "going", "review", "question", "stuck", "waits", "done", "piece", "checked", "failed"];

thread_local!(static SAID: RefCell<String> = const { RefCell::new(String::new()) });
/// A line of what a command says. It goes out at the end, or before ph is told something.
fn line(l: impl AsRef<str>) {
    SAID.with_borrow_mut(|s| {
        *s += l.as_ref();
        s.push('\n');
    });
}
fn say_it() {
    let _ = std::io::stdout().write_all(SAID.take().as_bytes()).and_then(|()| std::io::stdout().flush());
}
fn warn(what: &str) {
    eprintln!("work: {what}");
}

/// ph work with these words. Gives its exit code.
pub fn run(words: &[String]) -> i32 {
    let folder = order::folder();
    let first = words.first().map_or("", String::as_str);
    // With the one order of all work the short words are those of the order, and what sessions and the Floor say goes to a piece.
    let of_the_order = folder.join("priority.md").exists() && !matches!(first, "ls" | "card" | "give" | "yes" | "approved" | "check" | "skip") && {
        let is_three = first.len() == 3 && first.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit());
        !is_three || matches!(first, "add" | "end" | "all") || folder.join(first).is_dir()
    };
    let done = if of_the_order { order::command(words).map(|()| true) } else { Work::new().command(words) };
    say_it();
    match done {
        Ok(good) => i32::from(!good),
        Err(why) => {
            warn(&format!("refused, {why}"));
            1
        }
    }
}
/// What was answered on this card, for the work beside this folder of cards. Gives what there is to say of it.
#[cfg(test)]
pub fn by_card(board: &Path, short: &str) -> Out<String> {
    let w = Work { tells: false, ..Work::at(board.into()) };
    let done = w.alone().and_then(|()| w.by_card(short));
    let said = SAID.take();
    done.map(|()| said)
}
/// The list for a program, of the work beside this folder of cards.
#[cfg(test)]
pub fn list(board: &Path) -> String {
    Work::at(board.into()).show(true);
    SAID.take()
}

// ---- a page

#[derive(Clone, Default)]
pub struct Piece {
    head: HashMap<&'static str, String>,
    /// The name of the folder that its page is in.
    folder: String,
    state: &'static str,
    /// Whether it has passed its check, what it is, and the proof.
    pieces: Vec<(bool, String, String)>,
    reports: Vec<String>,
    /// What somebody wrote on the page by hand is theirs, and stands behind the reports from then on.
    own: String,
}

/// The name of a step by its letter.
fn step(letter: &str) -> Option<&'static str> {
    STEPS.iter().find(|s| s.0 == letter).map(|s| s.1)
}
/// The line of a piece: what stands in its box, and what stands behind it.
fn boxed(l: &str) -> Option<(char, &str)> {
    let l = l.strip_prefix("- [")?;
    let c = l.chars().next()?;
    Some((c, l[c.len_utf8()..].strip_prefix("] ")?))
}
/// The time of a report, and the rest of it.
fn stamped(r: &str) -> Option<(&str, &str)> {
    let (at, rest) = r.split_at(r.char_indices().nth(16)?.0);
    Some((at, rest.strip_prefix(' ')?))
}
fn starts_with_word(s: &str, w: &str) -> bool {
    s.strip_prefix(w).is_some_and(is_over)
}

impl Piece {
    fn get(&self, k: &str) -> &str {
        self.head.get(k).map_or("", String::as_str)
    }
    fn set(&mut self, k: &'static str, v: impl Into<String>) {
        self.head.insert(k, v.into());
    }
    fn id(&self) -> &str {
        self.get("id")
    }
    fn is_open(&self) -> bool {
        matches!(self.state, "next" | "going")
    }
    /// The names of its steps.
    fn steps(&self) -> Vec<&'static str> {
        split(self.get("steps")).filter_map(step).collect()
    }
    fn order(&self) -> i64 {
        int(self.get("order")).unwrap_or(0)
    }
    /// How many of its pieces have passed their check.
    fn passed(&self) -> usize {
        self.pieces.iter().filter(|p| p.0).count()
    }
    /// The last report of its session: the word and what is behind it.
    fn last_word(&self) -> (&'static str, &str) {
        let word = |r: &'_ String| -> Option<(&'static str, usize)> {
            let (_, rest) = stamped(r)?;
            let word = WORDS.into_iter().find(|w| starts_with_word(rest, w))?;
            // The first colon is the one behind the word and its number.
            let at = rest.find(':')?;
            rest[at + 1..].starts_with(' ').then(|| (word, r.len() - rest.len() + at + 2))
        };
        self.reports.iter().rev().find_map(|r| word(r).map(|(w, at)| (w, &r[at..]))).unwrap_or(("", ""))
    }
    /// A page, or why it is none. Only the faults of a page that are named here stop a command.
    fn parse(id: &str, all: &str) -> Out<Piece> {
        fn is_known(l: &str) -> bool {
            let k = l.split_once(": ").map_or(l.strip_suffix(':').unwrap_or(l), |p| p.0);
            HEAD.contains(&k) || matches!(k, "state" | "step" | "checked")
        }
        let (head, rest) = all.split_once("\n\n").unwrap_or((all, ""));
        let mut w = Piece::default();
        let (mut its_id, mut is_old) = ("", false);
        for l in head.split('\n') {
            let (k, v) = l.split_once(": ").unwrap_or((l.trim_end_matches(':'), ""));
            is_old |= matches!(k, "steps" | "project" | "order");
            if k == "id" {
                its_id = v;
            }
            // An older page also has a state and a step, which are looked up now.
            if let Some(&k) = HEAD.iter().find(|h| **h == k) {
                w.set(k, v);
            }
        }
        // A page of the order has none of these 3. Any other without steps has lost them, and nobody writes over it.
        let is_small = its_id == id && !w.get("title").is_empty() && rest_has_reports(all, head) && !is_old;
        w.set("id", id);
        w.state = match ["replaced by", "ended", "session"].iter().position(|k| !w.get(k).is_empty()) {
            Some(0) => "dropped",
            Some(1) => "done",
            Some(_) => "going",
            None => "next",
        };
        let (pieces, reports) = rest.split_once("## Reports\n").unwrap_or((rest, ""));
        for (sign, l) in pieces.split('\n').filter_map(boxed) {
            let (what, proof) = l.split_once(". Proof: ").unwrap_or((l, ""));
            w.pieces.push((sign == 'x', what.into(), proof.into()));
        }
        let lines: Vec<&str> = reports.trim_matches('\n').split('\n').collect();
        let n = lines.iter().take_while(|l| l.starts_with("- ")).count();
        w.reports = lines[..n].iter().map(|l| l[2..].to_string()).collect();
        let by_hand = |l: &&str| !l.trim_matches(space).is_empty() && !l.starts_with("## Pieces, each") && boxed(l).is_none();
        let own: Vec<&str> = head.split('\n').filter(|l| !is_known(l)).chain(pieces.split('\n').filter(by_hand)).chain(lines[n..].iter().copied()).collect();
        w.own = own.join("\n").trim_matches('\n').into();
        if is_small {
            w.set("steps", "V");
        }
        if split(w.get("steps")).next().is_none() || split(w.get("steps")).any(|s| step(s).is_none()) {
            return Err("it does not say its steps".into());
        }
        let wrong = |k: &str, what: &str| Err(format!("\"{}\" is no {what}, at {k}", cut(&one_line(w.get(k)), 20)));
        if !w.get("order").is_empty() && int(w.get("order")).is_none() {
            return wrong("order", "number");
        }
        // The start is only counted from while it goes on.
        if w.state == "going" && !w.get("started").is_empty() && when(w.get("started")).is_none() {
            return wrong("started", "time");
        }
        Ok(w)
    }
    fn page(&self) -> String {
        let head: Vec<String> = HEAD.iter().filter(|k| !self.get(k).is_empty()).map(|k| format!("{k}: {}", one_line(self.get(k))).trim_end_matches(space).to_string()).collect();
        let proof = |p: &str| if p.is_empty() { String::new() } else { format!(". Proof: {p}") };
        let pieces: Vec<String> = self.pieces.iter().map(|(passed, what, p)| format!("- [{}] {what}{}", if *passed { 'x' } else { ' ' }, proof(p))).collect();
        let reports: Vec<String> = self.reports.iter().map(|r| format!("- {r}")).collect();
        let own = if self.own.is_empty() { String::new() } else { format!("\n{}\n", self.own) };
        format!("{}\n\n## Pieces, each with its check\n\n{}\n\n## Reports\n\n{}\n{own}", head.join("\n"), pieces.join("\n"), reports.join("\n"))
    }
}
/// Whether a line of a page, behind its head, begins its reports.
fn rest_has_reports(all: &str, head: &str) -> bool {
    all.get(head.len() + 2..).is_some_and(|rest| rest.contains("\n## Reports"))
}

// ---- a card

/// Whether a card names this piece, or was put to it by hand.
fn is_named(c: &J, w: &Piece) -> bool {
    split(&or_nothing(c.get("work"))).any(|i| i == w.id()) || matches!(c.get("short"), J::Str(s) if split(w.get("cards")).any(|x| x == s))
}
/// The three signs behind each of these words in a text, where BEHIND them stands what may.
fn signs_in(all: &str, what: &str, behind: impl Fn(Option<char>) -> bool) -> Vec<String> {
    let one = |(i, _): (usize, &str)| {
        let mut rest = all[i + what.len()..].chars();
        let s: String = rest.by_ref().take(3).collect();
        (s.chars().filter(|c| is_word(*c)).count() == 3 && behind(rest.next())).then_some(s)
    };
    all.match_indices(what).filter_map(one).collect()
}
/// All its cards, the newest last: those that name it, that were put to it by hand, or that a yes of it comes from.
fn cards_of<'a>(w: &Piece, floor: &'a [J]) -> Vec<&'a J> {
    let mut from = signs_in(&format!(" {}", w.get("source")), " card ", |c| !c.is_some_and(is_word));
    from.extend(w.reports.iter().flat_map(|r| signs_in(r, "(card ", |c| c == Some(')'))));
    let mut out: Vec<&J> = floor.iter().filter(|c| is_named(c, w) || matches!(c.get("short"), J::Str(s) if from.contains(s))).collect();
    out.sort_by(|a, b| number(a.get("asked")).total_cmp(&number(b.get("asked"))));
    out
}
/// When they said yes on a card as it is asked now, or nothing. One that asks several things has it once each is answered. With a piece for each only the questions of
/// this one count.
fn yes_on(c: &J, a: &J, id: &str) -> Option<f64> {
    let (asks, work) = (c.get("asks").arr().len(), or_nothing(c.get("work")));
    let all: Vec<&J> = if asks == 0 { vec![a.get("yes")] } else { a.get("each").arr().iter().take(asks).collect() };
    if all.len() < asks.max(1) || !all.iter().all(|x| is_sent(x)) {
        return None;
    }
    let its: Vec<&str> = split(&work).collect();
    let apart = asks > 1 && its.len() == asks && its.contains(&id);
    all.iter().enumerate().find(|(n, x)| !is_no(x) && (!apart || its[*n] == id))?;
    // Without pieces of their own the last answer counts, also a no beside a yes.
    all.iter().enumerate().filter(|(n, x)| !apart || its[*n] == id && !is_no(x)).map(|(_, x)| number(x.get("sent"))).max_by(f64::total_cmp)
}

/// All that 1 command knows. What is looked up is looked up once.
pub struct Work {
    ph: PathBuf,
    board: PathBuf,
    work: PathBuf,
    /// The pane that calls.
    me: String,
    now: f64,
    /// Whether what it says goes out at once, before ph is told something.
    tells: bool,
    lock: RefCell<Option<fs::File>>,
    /// The pages that cannot be read, with why. They hold up no other one.
    unread: RefCell<BTreeMap<String, String>>,
    /// The files of cards and answers that cannot be read.
    broken: RefCell<BTreeSet<String>>,
    sessions: OnceCell<Sessions>,
    running: OnceCell<Vec<String>>,
    log: OnceCell<HashMap<String, Vec<(f64, bool)>>>,
    branches: RefCell<HashMap<String, Branches>>,
    /// For a repository and a commit: whether it brings something for the program that does not run here yet.
    to_run: RefCell<HashMap<(String, String), bool>>,
}

/// The folder of the cards. It had another name before.
fn floor_of(phantom: &Path) -> PathBuf {
    ["floor", "board"].iter().map(|n| phantom.join(n)).find(|p| p.is_dir()).unwrap_or_else(|| phantom.join("floor"))
}

impl Work {
    fn new() -> Work {
        Work::at(set("WORK_BOARD").map_or_else(|| floor_of(&ph_dir().join("phantom")), PathBuf::from).components().collect())
    }
    fn at(board: PathBuf) -> Work {
        Work {
            ph: ph_dir(),
            work: board.with_file_name("work"),
            board,
            me: set("PH_PANE").unwrap_or_default(),
            now: set("WORK_NOW").and_then(|n| n.parse().ok()).unwrap_or_else(now),
            tells: true,
            lock: RefCell::default(),
            unread: RefCell::default(),
            broken: RefCell::default(),
            sessions: OnceCell::new(),
            running: OnceCell::new(),
            log: OnceCell::new(),
            branches: RefCell::default(),
            to_run: RefCell::default(),
        }
    }
    fn stamp(&self) -> String {
        stamp(self.now)
    }
    fn has_order(&self) -> bool {
        self.work.join("priority.md").exists()
    }
    /// From here on nobody else writes: two reports at the same moment would each write the page without the other's. It is over with the end of this command, or
    /// once ph is told something, which comes after all writing and may take long.
    fn alone(&self) -> Out<()> {
        self.lock.replace(Some(lock(&self.work)?));
        Ok(())
    }
    /// A command of ph for a session.
    fn tell(&self, words: &[&str], quiet: bool) -> Out<()> {
        self.lock.take();
        if self.tells {
            say_it();
        }
        let r = ph(words, 600).map_err(disk(Path::new("ph")))?;
        if r.code != 0 && !quiet {
            warn(&format!("ph {} said: {}", words[0], or(&r.err, &r.out).trim_matches(space)));
        }
        Ok(())
    }

    // ---- the pages

    /// Where the page of a piece is. A new one waits in work/unsorted for its workstream, where there are any.
    fn page_of(&self, id: &str) -> PathBuf {
        pages(&self.work).remove(id).unwrap_or_else(|| if self.has_order() { self.work.join("unsorted") } else { self.work.clone() }.join(format!("{id}.md")))
    }
    /// A piece, or why nothing can be done with its page.
    fn read(&self, id: &str, at: &Path) -> Out<Piece> {
        if !is_short(id) {
            return Err("its name is no ID".into());
        }
        let folder = at.parent().and_then(Path::file_name).unwrap_or_default().to_string_lossy().into_owned();
        Ok(Piece { folder, ..Piece::parse(id, &strict(at)?)? })
    }
    fn load(&self, id: &str) -> Out<Piece> {
        let at = self.page_of(id);
        if !is_short(id) || !at.exists() {
            return Err(format!("there is no work {id}. ph work lists it"));
        }
        self.read(id, &at).map_err(|e| format!("the page of {id} cannot be read: {e}. No program changes it, so put {} right by hand", at.display()))
    }
    fn save(&self, w: &Piece) -> Out<()> {
        put(&self.page_of(w.id()), &w.page())
    }
    /// Every piece whose page can be read. The others are in `unread`.
    fn all_work(&self) -> Vec<Piece> {
        pages(&self.work).iter().filter_map(|(id, at)| self.read(id, at).map_err(|e| self.unread.borrow_mut().insert(id.clone(), e)).ok()).collect()
    }
    /// Whether a page that cannot be read has one of these in it. What can be seen of it still counts, so that nobody takes its yes or its card for free.
    fn says_unread(&self, id: &str, words: &[&str]) -> bool {
        loose(&self.page_of(id)).is_ok_and(|all| words.iter().any(|x| stands(&all, x)))
    }

    // ---- the cards

    fn cards(&self) -> Vec<J> {
        let one = |n: String| {
            let c = strict(&self.board.join(&n)).ok().and_then(|s| json::whole(&s).ok()).filter(|c| c.get("id").full());
            if c.is_none() {
                self.broken.borrow_mut().insert(n);
            }
            c
        };
        names_in(&self.board).into_iter().filter(|n| n.ends_with(".json") && !n.ends_with(".answer.json")).filter_map(one).collect()
    }
    fn answer_file(&self, c: &J) -> PathBuf {
        self.board.join(format!("{}.answer.json", say(c.get("id"))))
    }
    /// What was answered on a card. An empty one is a card without an answer, and nothing is one that cannot be read: then nobody knows what they said or wrote there.
    fn answer(&self, c: &J) -> Option<J> {
        let p = self.answer_file(c);
        if !p.exists() {
            return Some(J::Obj(Vec::new()));
        }
        let a = strict(&p).ok().and_then(|s| json::whole(&s).ok()).filter(|a| matches!(a, J::Obj(_)));
        if a.is_none() {
            self.broken.borrow_mut().insert(p.file_name().unwrap_or_default().to_string_lossy().into());
        }
        a
    }
    /// The step by the newest word on one: a card that names the piece, or a yes that was written down. After a yes comes the next.
    fn step_of(&self, w: &Piece, floor: &[J]) -> &'static str {
        let mine = w.steps();
        // When, which of its steps, and whether it is behind it. In the same minute the later step is the newer word.
        let mut seen: Vec<(String, usize, bool)> = Vec::new();
        for c in cards_of(w, floor).into_iter().filter(|c| is_named(c, w) && STEPS.iter().any(|s| s.1 == c.get("step").str())) {
            let Some(a) = self.answer(c) else { return "unknown" };
            let yes = yes_on(c, &a, w.id());
            if let Some(n) = mine.iter().position(|m| *m == c.get("step").str()) {
                seen.push((stamp(yes.unwrap_or(number(c.get("asked")))), n, yes.is_some()));
            }
        }
        for (at, rest) in w.reports.iter().filter_map(|r| stamped(r)) {
            let rest = rest.strip_prefix("step: ").unwrap_or(rest);
            if let Some((n, rest)) = mine.iter().enumerate().find_map(|(n, m)| Some((n, rest.strip_prefix(m)?))) {
                let yes = rest.starts_with(" approved:");
                if yes || rest.starts_with(',') {
                    seen.push((at.into(), n, yes));
                }
            }
        }
        seen.iter().max().map_or(mine[0], |(_, n, yes)| mine[(n + usize::from(*yes)).min(mine.len() - 1)])
    }
}

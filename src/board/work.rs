//! The Phactory Work: all accepted work as a second screen of the floor, one line for each piece. ph work keeps it, and this only shows
//! it. It is the list of the floor once more with other entries in it, so moving, opening, a comment and the way back are the same.
use super::*;

/// Where there is no work. It names no command: ph work is a plugin of its own, and not everybody has it.
const NONE: &str = "No work is accepted yet. A yes on a card that names a session for its work puts it here.";

/// The groups in their order, as ph work names them, and what stands over them.
const GROUPS: [(&str, &str); 10] = [
    ("waits for the host user", "waits for you"),
    ("to be ended", "to be ended"),
    ("waits for a merge", "waits for a merge"),
    ("stands still", "stands still"),
    ("unknown", "unknown"),
    ("at work", "at work"),
    ("next", "next"),
    ("needs a card", "needs a card"),
    ("not in use", "finished, not in use"),
    ("done", "done today"),
];
const DONE: usize = 9;

/// What ph work says of a piece.
#[derive(Default, Clone)]
pub(super) struct Work {
    is: String,
    /// What says so: a card, a session, a branch.
    by: String,
    /// Both in the words that everybody reads: Running, Waits for, You, Ready, Stopped, Nobody has it, Finished or Done, and the rest of it.
    says: String,
    steps: Vec<String>,
    step: String,
    checked: String,
    after: String,
    card: String,
    session: String,
    /// Its session is at this one of its pieces now, and not at another.
    at: bool,
    last: String,
    took: i64,
    ready: bool,
    /// Its place in the one order of all work, from 1, and its workstream. Without that order 0 and nothing.
    place: i64,
    pub(super) tag: String,
    /// It was at work before it came into the list, so nobody saw when it began.
    imported: bool,
}

/// How a step stands: done, running, waiting for them, or to come.
#[derive(Clone, Copy, PartialEq)]
enum Mark {
    Done,
    Runs,
    Waits,
    ToCome,
}

fn time(min: i64) -> String {
    if min < 60 { format!("{min} min") } else if min % 60 == 0 { format!("{} h", min / 60) } else { format!("{} h {:02}", min / 60, min % 60) }
}

impl Work {
    pub fn read(j: &J) -> Work {
        let s = |k: &str| j.get(k).str().to_string();
        let n = |k: &str| j.get(k).num().unwrap_or_else(|| j.get(k).str().parse().unwrap_or(0.0)) as i64;
        Work { place: n("place"), tag: s("tag"), is: s("is"), by: s("by"), says: s("says"), steps: s("steps").split_whitespace().map(String::from).collect(), step: s("step"), checked: s("checked"), after: s("after"), card: s("card"), session: s("session"), at: j.get("at").yes(), last: s("last"), took: n("took"), ready: j.get("ready").yes(), imported: !s("imported").is_empty() }
    }
    /// A state that is not among them stands under unknown, so that no piece is lost unseen.
    fn group(&self) -> usize {
        let at = |is: &str| GROUPS.iter().position(|g| g.0 == is);
        at(&self.is).or(at("unknown")).unwrap_or(DONE)
    }
    /// Its own steps with how each stands. The present one is written out, the others are letters.
    fn marks(&self) -> Vec<(Mark, String)> {
        let now = self.steps.iter().position(|s| self.step.starts_with(s.as_str())).unwrap_or(0);
        let mark = |(i, s): (usize, &String)| match self.is.as_str() {
            "done" => (Mark::Done, s.clone()),
            _ if i < now => (Mark::Done, s.clone()),
            "next" | "needs a card" => (Mark::ToCome, s.clone()),
            _ if i > now => (Mark::ToCome, s.clone()),
            is => {
                let word = if self.checked.is_empty() { self.step.clone() } else { format!("V, {} checked", self.checked) };
                (if is == "waits for the host user" { Mark::Waits } else { Mark::Runs }, word)
            }
        };
        self.steps.iter().enumerate().map(mark).collect()
    }
    /// A session is at this piece now.
    pub fn is_with(&self, pane: &str) -> bool {
        self.session == pane && self.at
    }
    /// What is now, in a few words.
    fn now(&self) -> String {
        match self.is.as_str() {
            "next" if self.ready => "ready".into(),
            "next" => format!("after {}", self.after),
            "waits for the host user" if !self.card.is_empty() => format!("card {} on the floor", self.card),
            "at work" | "done" => self.last.trim_start_matches("going: ").into(),
            _ => self.by.clone(),
        }
    }
    fn times(&self) -> String {
        if matches!(self.is.as_str(), "next" | "needs a card") || self.imported { String::new() } else { time(self.took) }
    }
}

impl App {
    /// w: from the floor to the work and back. Each remembers where one was.
    pub(super) fn show_work(&mut self, on: bool) {
        let first = |a: &App| (0..a.entries.len()).find(|i| !a.hidden(*i)).unwrap_or(0);
        let was = self.entries.get(self.sel).map(|e| e.id.clone()).unwrap_or_default();
        self.at_work = on;
        let to = std::mem::replace(&mut self.other, was);
        self.sel = self.entries.iter().position(|e| e.id == to).filter(|i| !self.hidden(*i)).unwrap_or_else(|| first(self));
        (self.over, self.foot, self.otop, self.otop_to) = (None, None, 0.0, 0);
        self.settle();
        (self.otop, self.osel) = (self.otop_to as f64, self.osel_to());
    }

    /// The pieces in a group, by their place in the list.
    fn pieces(&self, g: usize) -> Vec<(usize, &Entry, &Work)> {
        self.entries.iter().enumerate().filter_map(|(i, e)| e.work.as_ref().filter(|w| w.group() == g).map(|w| (i, e, w))).collect()
    }

    fn sum(&self) -> String {
        if self.ordered() {
            let all: Vec<&str> = self.entries.iter().filter_map(|e| e.work.as_ref()).map(|w| w.says.as_str()).collect();
            let of = |word: &str| all.iter().filter(|s| s.starts_with(word)).count();
            let none = of("Nobody");
            return format!("{} open, {} running, {} for you", all.len(), of("Running"), of("You")) + &if none > 0 { format!(", {none} that nobody has") } else { String::new() };
        }
        let n = |g: usize| self.pieces(g).len();
        let mut a = format!("{} open", (0..DONE).map(n).sum::<usize>());
        for (g, word) in [(0, "for you"), (1, "to be ended"), (3, "still")] {
            if n(g) > 0 {
                a += &format!(", {} {word}", n(g));
            }
        }
        a
    }

    /// The whole screen as one picture, as the list of the floor is one.
    pub(super) fn work_drawn(&mut self) -> (Rc<Canvas>, f64) {
        let (u, w, ch) = self.dims();
        let mut m = self.blank();
        let (left, right, wide) = (30.0 * u, w - 30.0 * u, self.size.cols >= 95);
        let blue = self.theme.lead[1];
        m.words("\u{3c6}actory Work", 23.0, WHITE, true, (left, ch * 0.55), w, ch * 1.4, true);
        m.one(&self.beside("\u{3c6}actory Work", vec![self.sum()]), 12.0, DIM, false, (right, ch * 0.75), w * 0.6, ch, true);
        if self.ordered() {
            return self.work_listed(m);
        }
        let mut y = ch * 2.0;
        let mut rows = Vec::new();
        // Where the columns begin in a wide window: the session, since the project stands in the title, then the steps, what is now, and the time.
        let at = [0.32, 0.43, 0.64, 0.84].map(|p| left + p * (right - left));
        for (g, (_, name)) in GROUPS.iter().enumerate() {
            let all = self.pieces(g);
            if all.is_empty() {
                continue;
            }
            let inks: [_; GROUPS.len()] = [ORANGE, self.theme.lead[2], self.theme.lead[2], self.theme.lead[2], DIM, blue, self.theme.lead[0], DIM, self.theme.lead[2], DIM]; // one for each, or it is not built
            let ink = inks[g];
            let long = m.one(&name.to_uppercase(), 10.5, ink, true, (left, y + ch * 0.9), w, ch, false) + 8.0 * u;
            let long = long + m.one(&all.len().to_string(), 10.5, ink, false, (left + long, y + ch * 0.9), w, ch, false) + 12.0 * u;
            m.fill(Rect { x: left + long, y: y + ch * 1.4, w: right - left - long, h: u }, LINE, 0.0);
            y += ch * 2.0;
            for (i, e, p) in all {
                let quiet = g == DONE;
                let title = if quiet { SOFT } else { WHITE };
                m.one(&e.short, 12.5, blue, true, (left + 6.0 * u, y), 40.0 * u, ch, false);
                let x = left + 44.0 * u;
                if wide {
                    m.one(&e.title, 13.5, title, !quiet, (x, y), at[0] - x - 10.0 * u, ch, false);
                    m.one(&p.session, 12.0, (160, 142, 214), false, (at[0], y), at[1] - at[0] - 10.0 * u, ch, false);
                    self.steps(&mut m, p, at[1], y, at[2] - at[1] - 10.0 * u);
                    m.one(&p.now(), 12.0, SOFT, false, (at[2], y), at[3] - at[2] - 14.0 * u, ch, false);
                    m.one(&p.times(), 12.0, DIM, false, (at[3], y), right - at[3], ch, false);
                } else {
                    let end = right - m.one(&p.times(), 11.5, DIM, false, (right, y), 170.0 * u, ch, true) - 10.0 * u;
                    m.one(&e.title, 13.5, title, !quiet, (x, y), end - x, ch, false);
                    let after = self.steps(&mut m, p, x, y + ch, right - x);
                    let about = if g == DONE || p.session.is_empty() { p.now() } else { format!("{}   {}", p.session, p.now()) };
                    m.one(&about, 11.5, DIM, false, (after + 8.0 * u, y + ch), right - after - 8.0 * u, ch, false);
                }
                let high = if wide { ch } else { ch * 2.0 };
                rows.push(Listed { e: i, y, high, title: (x, y + ch / 2.0, 13.5) });
                y += high;
            }
        }
        if rows.is_empty() {
            m.one(NONE, 13.5, DIM, false, (left, y + ch), right - left, ch * 2.0, false);
            y += ch * 3.0;
        }
        self.over_hits = Vec::new();
        let c = self.keep(m);
        self.over = Some((c.clone(), rows, y + ch));
        (c, y + ch)
    }

    /// There is one order of all work, so the list has that and no groups.
    pub(super) fn ordered(&self) -> bool {
        self.entries.iter().any(|e| e.work.as_ref().is_some_and(|w| w.place > 0))
    }
    /// Whether it is in the workstream that is shown.
    pub(super) fn tagged(&self, i: usize) -> bool {
        self.tag.is_empty() || self.entries.get(i).and_then(|e| e.work.as_ref()).is_none_or(|w| w.tag == self.tag)
    }
    /// Tab: the next workstream by its name, and all again behind the last one.
    pub(super) fn next_tag(&mut self, on: bool) {
        let mut all: Vec<String> = self.entries.iter().filter_map(|e| e.work.as_ref()).map(|w| w.tag.clone()).collect();
        all.push(String::new());
        all.sort();
        all.dedup();
        let at = all.iter().position(|t| *t == self.tag).unwrap_or(0);
        self.tag = all[(at + if on { 1 } else { all.len() - 1 }) % all.len()].clone();
        self.over = None;
        if self.hidden(self.sel) {
            self.sel = (0..self.entries.len()).find(|i| !self.hidden(*i)).unwrap_or(self.sel);
        }
    }

    /// The pieces that are shown, in their order, each with the heading it stands under.
    fn in_order(&self) -> Vec<(usize, &Entry, &Work, &'static str)> {
        let under = |w: &Work| match w.place { ..=30 => "Curated", 31..=60 => "Rough", _ => "Piled" };
        self.entries.iter().enumerate().filter(|(i, _)| self.tagged(*i)).filter_map(|(i, e)| e.work.as_ref().map(|w| (i, e, w, under(w)))).collect()
    }

    /// Two lines for each piece: its place, ID and title, and below them its workstream and where it stands.
    fn work_listed(&mut self, mut m: Sheet) -> (Rc<Canvas>, f64) {
        let (u, w, ch) = self.dims();
        let (left, right, blue, lead) = (30.0 * u, w - 30.0 * u, self.theme.lead[1], self.theme.lead[2]);
        let (mut y, mut rows, mut was) = (ch * 2.0, Vec::new(), "");
        for (i, e, p, under) in self.in_order() {
            if under != was {
                let name = if self.tag.is_empty() { under.to_uppercase() } else { format!("{} #{}", under.to_uppercase(), self.tag) };
                let long = m.one(&name, 10.5, lead, true, (left, y + ch * 0.9), w, ch, false) + 12.0 * u;
                m.fill(Rect { x: left + long, y: y + ch * 1.4, w: right - left - long, h: u }, LINE, 0.0);
                y += ch * 2.0;
                was = under;
            }
            let ink = match p.says.split([' ', ',']).next() {
                Some("You") => ORANGE,
                Some("Running") => GREEN,
                Some("Ready") => blue,
                _ => DIM,
            };
            m.one(&p.place.to_string(), 12.5, DIM, false, (left + 20.0 * u, y), 30.0 * u, ch, true);
            m.one(&e.short, 12.5, blue, true, (left + 29.0 * u, y), 36.0 * u, ch, false);
            let x = left + 66.0 * u;
            m.one(&e.title, 13.5, WHITE, true, (x, y), right - x, ch, false);
            let long = if p.tag.is_empty() { 0.0 } else { m.one(&format!("#{}", p.tag), 11.5, lead, false, (x, y + ch), right - x, ch, false) + 9.0 * u };
            m.one(&p.says, 11.5, ink, false, (x + long, y + ch), right - x - long, ch, false);
            rows.push(Listed { e: i, y, high: ch * 2.0, title: (x, y + ch / 2.0, 13.5) });
            y += ch * 2.0;
        }
        self.over_hits = Vec::new();
        let c = self.keep(m);
        self.over = Some((c.clone(), rows, y + ch));
        (c, y + ch)
    }

    /// The steps of a piece from there on, and where they end.
    fn steps(&self, m: &mut Sheet, p: &Work, x: f64, y: f64, wide: f64) -> f64 {
        let (u, ch) = (self.size.unit(), self.size.cell.1 as f64);
        let mut at = x;
        for (mark, word) in p.marks() {
            let (sign, ink) = match mark {
                Mark::Done => ("\u{25a0}", GREEN),
                Mark::Runs => ("\u{25b6}", self.theme.lead[1]),
                Mark::Waits => ("\u{25cf}", ORANGE),
                Mark::ToCome => ("\u{25a1}", DIM),
            };
            at += m.one(sign, 9.0, ink, false, (at, y), 20.0 * u, ch, false) + 4.0 * u;
            let loud = matches!(mark, Mark::Runs | Mark::Waits);
            at += m.one(&word, 11.5, if loud { ink } else { SOFT }, loud, (at, y), (x + wide - at).max(20.0 * u), ch, false) + 9.0 * u;
        }
        at
    }

    /// The same in words, for whoever looks at .shown.txt.
    pub(super) fn work_words(&self) -> String {
        let mut out = format!("the work\n{}\n", self.sum());
        if self.ordered() {
            let mut was = "";
            for (i, e, p, under) in self.in_order() {
                if under != was {
                    out += &format!("{under}\n");
                    was = under;
                }
                out += &format!("{} {} {} {} #{}: {}\n", if i == self.sel { ">" } else { " " }, p.place, e.short, e.title, p.tag, p.says);
            }
            return out;
        }
        for (g, (_, name)) in GROUPS.iter().enumerate() {
            let all = self.pieces(g);
            if all.is_empty() {
                continue;
            }
            out += &format!("{name}\n");
            for (i, e, p) in all {
                let steps: Vec<String> = p.marks().iter().map(|(m, s)| format!("{s}{}", match m { Mark::Done => " done", Mark::Waits => " waits for you", Mark::Runs => "", Mark::ToCome => " to come" })).collect();
                out += &format!("{} {} {} ({}): {}; {}; {} min\n", if i == self.sel { ">" } else { " " }, e.short, e.title, p.session, steps.join(", "), p.now(), p.took);
            }
        }
        if (0..GROUPS.len()).all(|g| self.pieces(g).is_empty()) {
            out += &format!("{NONE}\n");
        }
        out
    }
}

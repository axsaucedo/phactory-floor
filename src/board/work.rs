//! The Phactory Work: all accepted work as a second screen of the floor, one line for each piece. ph work keeps it, and this only shows
//! it. It is the list of the floor once more with other entries in it, so moving, opening, a comment and the way back are the same.
use super::*;

/// Where there is no work. It names no command: ph work is a plugin of its own, and not everybody has it.
const NONE: &str = "No work is accepted yet. A yes on a card that names a session for its work puts it here.";

/// The groups in their order, as ph work names them, and what stands over them.
const GROUPS: [(&str, &str); 5] = [("waits for the host user", "waits for you"), ("stands still", "stands still"), ("at work", "at work"), ("next", "next"), ("done", "done today")];

/// What ph work says of a piece.
#[derive(Default, Clone)]
pub(super) struct Work {
    is: String,
    steps: Vec<String>,
    step: String,
    checked: String,
    after: String,
    card: String,
    session: String,
    last: String,
    since: String,
    took: i64,
    guess: i64,
    ready: bool,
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
        Work { is: s("is"), steps: s("steps").split_whitespace().map(String::from).collect(), step: s("step"), checked: s("checked"), after: s("after"), card: s("card"), session: s("session"), last: s("last"), since: s("since"), took: n("took"), guess: n("guess"), ready: j.get("ready").yes(), imported: !s("imported").is_empty() }
    }
    fn group(&self) -> usize {
        GROUPS.iter().position(|g| g.0 == self.is).unwrap_or(GROUPS.len())
    }
    /// Its own steps with how each stands. The present one is written out, the others are letters.
    fn marks(&self) -> Vec<(Mark, String)> {
        let now = self.steps.iter().position(|s| self.step.starts_with(s.as_str())).unwrap_or(0);
        let mark = |(i, s): (usize, &String)| match self.is.as_str() {
            "done" => (Mark::Done, s.clone()),
            _ if i < now => (Mark::Done, s.clone()),
            "next" if i > now || now == 0 || i == now => (Mark::ToCome, s.clone()),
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
        self.session == pane && !["done", "dropped", "next"].contains(&self.is.as_str())
    }
    /// What is now, in a few words.
    fn now(&self) -> String {
        match self.is.as_str() {
            "next" if self.ready => "ready".into(),
            "next" => format!("after {}", self.after),
            "waits for the host user" if !self.card.is_empty() => format!("card {} on the floor", self.card),
            "waits for the host user" => format!("it asks in {}", self.session),
            "stands still" => self.since.clone(),
            _ => self.last.trim_start_matches("going: ").into(),
        }
    }
    fn times(&self) -> String {
        if self.is == "next" || self.imported { format!("about {}", time(self.guess)) } else { format!("{} of about {}", time(self.took), time(self.guess)) }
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

    fn sum(&self) -> (String, String) {
        let n = |g: usize| self.pieces(g).len();
        let open = n(0) + n(1) + n(2);
        let mut a = format!("{open} open");
        for (g, word) in [(0, "for you"), (1, "still")] {
            if n(g) > 0 {
                a += &format!(", {} {word}", n(g));
            }
        }
        let ready: i64 = self.pieces(3).iter().filter(|p| p.2.ready).map(|p| p.2.guess).sum();
        (a, format!("{} h {:02} min of work is ready", ready / 60, ready % 60))
    }

    /// The whole screen as one picture, as the list of the floor is one.
    pub(super) fn work_drawn(&mut self) -> (Rc<Canvas>, f64) {
        let (u, w, ch) = self.dims();
        let mut m = self.blank();
        let (left, right, wide) = (30.0 * u, w - 30.0 * u, self.size.cols >= 95);
        let blue = self.theme.lead[1];
        m.words("\u{3c6}actory Work", 23.0, WHITE, true, (left, ch * 0.55), w, ch * 1.4, true);
        let (open, ready) = self.sum();
        m.one(&self.beside("\u{3c6}actory Work", if wide { vec![open, ready.clone()] } else { vec![open] }), 12.0, DIM, false, (right, ch * 0.75), w * 0.6, ch, true);
        let mut y = ch * 2.0;
        if !wide {
            m.one(&ready, 12.5, blue, true, (left, y + ch * 0.4), right - left, ch, false);
            y += ch * 1.5;
        }
        let mut rows = Vec::new();
        // Where the columns begin in a wide window: the session, since the project stands in the title, then the steps, what is now, and the time.
        let at = [0.32, 0.43, 0.64, 0.84].map(|p| left + p * (right - left));
        for (g, (_, name)) in GROUPS.iter().enumerate() {
            let all = self.pieces(g);
            if all.is_empty() {
                continue;
            }
            let ink = [ORANGE, self.theme.lead[2], blue, self.theme.lead[0], DIM][g];
            let long = m.one(&name.to_uppercase(), 10.5, ink, true, (left, y + ch * 0.9), w, ch, false) + 8.0 * u;
            let long = long + m.one(&all.len().to_string(), 10.5, ink, false, (left + long, y + ch * 0.9), w, ch, false) + 12.0 * u;
            m.fill(Rect { x: left + long, y: y + ch * 1.4, w: right - left - long, h: u }, LINE, 0.0);
            y += ch * 2.0;
            for (i, e, p) in all {
                let quiet = g == 4;
                let title = if quiet { SOFT } else { WHITE };
                m.one(&e.short, 12.5, blue, true, (left + 6.0 * u, y), 40.0 * u, ch, false);
                let x = left + 44.0 * u;
                // A guess that was far off can be seen at once.
                let late = p.is != "next" && !p.imported && p.took > 2 * p.guess;
                if wide {
                    m.one(&e.title, 13.5, title, !quiet, (x, y), at[0] - x - 10.0 * u, ch, false);
                    m.one(&p.session, 12.0, (160, 142, 214), false, (at[0], y), at[1] - at[0] - 10.0 * u, ch, false);
                    self.steps(&mut m, p, at[1], y, at[2] - at[1] - 10.0 * u);
                    m.one(&p.now(), 12.0, SOFT, false, (at[2], y), at[3] - at[2] - 14.0 * u, ch, false);
                    m.one(&p.times(), 12.0, if late { ORANGE } else { DIM }, false, (at[3], y), right - at[3], ch, false);
                } else {
                    let end = right - m.one(&p.times(), 11.5, if late { ORANGE } else { DIM }, false, (right, y), 170.0 * u, ch, true) - 10.0 * u;
                    m.one(&e.title, 13.5, title, !quiet, (x, y), end - x, ch, false);
                    let after = self.steps(&mut m, p, x, y + ch, right - x);
                    let about = if g == 4 || p.session.is_empty() { p.now() } else { format!("{}   {}", p.session, p.now()) };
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
        let (open, ready) = self.sum();
        let mut out = format!("the work\n{open}; {ready}\n");
        for (g, (_, name)) in GROUPS.iter().enumerate() {
            let all = self.pieces(g);
            if all.is_empty() {
                continue;
            }
            out += &format!("{name}\n");
            for (i, e, p) in all {
                let steps: Vec<String> = p.marks().iter().map(|(m, s)| format!("{s}{}", match m { Mark::Done => " done", Mark::Waits => " waits for you", Mark::Runs => "", Mark::ToCome => " to come" })).collect();
                out += &format!("{} {} {} ({}): {}; {}; {} of {} min\n", if i == self.sel { ">" } else { " " }, e.short, e.title, p.session, steps.join(", "), p.now(), p.took, p.guess);
            }
        }
        if (0..GROUPS.len()).all(|g| self.pieces(g).is_empty()) {
            out += &format!("{NONE}\n");
        }
        out
    }
}

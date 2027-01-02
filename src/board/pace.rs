//! The pace of the day, as a strip at the very top of every screen of ours. phantom-metrics counts and draws it, into two files: the
//! picture, and what the pointer finds in it. Here stand only its place, and the line, the dot and the box of the pointer.
use super::*;

/// So often it is asked for anew. One count takes about 5 seconds of a processor.
const EVERY: Duration = Duration::from_secs(300);
/// The same, or what a check says that has no 5 minutes.
fn every() -> Duration {
    std::env::var("BOARD_EVERY").ok().and_then(|s| s.parse().ok()).map_or(EVERY, Duration::from_secs)
}
/// And while it has none, for a Mac that is busy at the start.
const AGAIN: Duration = Duration::from_secs(10);
/// Leaving the pane says nothing, so the box of a pointer that rests goes by itself.
const RESTS: Duration = Duration::from_secs(10);
const BOX: Rgb = (27, 17, 48);
const EDGE: Rgb = (168, 112, 255);
const WORDS: Rgb = (187, 181, 204);

/// What the pointer finds: words, and the point of the day that they are of, if it is not the number.
type Found = (Vec<String>, Option<(f64, f64)>);

/// The strip in one size: its picture, and what the pointer finds in it.
#[derive(Default)]
struct Shape {
    size: (usize, usize),
    px: Vec<u8>,
    say: Option<J>,
    /// The file that was read last, by when it was written.
    read: Option<std::time::SystemTime>,
    /// The command, and since when it runs.
    runs: Option<(std::process::Child, Instant)>,
    began: Option<Instant>,
    /// The same by the clock of the files: what was written before is no answer.
    asked: Option<std::time::SystemTime>,
    /// When the last one came, or when it was first asked for.
    since: Option<Instant>,
    /// Why there is none, or nothing.
    bad: &'static str,
}

impl Shape {
    /// Asks for it when it is time, and takes it when it is there. Whether it is new, and whether it cannot be had.
    fn due(&mut self, tmp: &Path) -> (bool, bool) {
        let out = tmp.join(format!("pace-{}x{}", self.size.0, self.size.1));
        let file = |end: &str| PathBuf::from(format!("{}.{end}", out.display()));
        if let Some(done) = self.runs.as_mut().and_then(|c| c.0.try_wait().ok().flatten()) {
            self.runs = None;
            if !done.success() && self.read.is_none() && self.began.is_some() {
                self.bad = "fails";
            }
        }
        // One that fails, hangs or writes nothing leaves the old picture, which is right for a while and then no longer. Without one nobody waits that long.
        let late = 3 * every();
        if self.since.is_some_and(|s| s.elapsed() >= if self.read.is_none() { late.min(6 * AGAIN) } else { late }) {
            self.bad = "gives nothing new";
        }
        if let Some((mut c, _)) = self.runs.take_if(|r| r.1.elapsed() >= late) {
            let _ = c.kill();
            let _ = c.wait();
        }
        let every = if self.read.is_none() || !self.bad.is_empty() { AGAIN.min(every()) } else { every() };
        if self.runs.is_none() && self.began.is_none_or(|b| b.elapsed() >= every) {
            let Some(m) = std::env::var_os("BOARD_METRICS") else { return (false, true) };
            let none = std::process::Stdio::null;
            let run = std::process::Command::new(m).args(["strip", &self.size.0.to_string(), &self.size.1.to_string()]).arg(&out).stdin(none()).stdout(none()).stderr(none()).spawn();
            if run.is_err() {
                self.bad = "does not start";
            }
            (self.asked, self.began) = (Some(std::time::SystemTime::now()), Some(Instant::now()));
            self.runs = run.ok().zip(self.began);
            self.since = self.since.or(self.began);
        }
        // The words are written after the picture.
        let written = std::fs::metadata(file("json")).and_then(|m| m.modified()).ok();
        if written.is_some() && written != self.read {
            let (px, say) = (std::fs::read(file("rgba")).unwrap_or_default(), std::fs::read_to_string(file("json")).ok().and_then(|s| json::parse(&s)));
            if px.len() == self.size.0 * self.size.1 * 4 && say.is_some() {
                (self.px, self.say, self.read) = (px, say, written);
                if self.asked.is_some() && written >= self.asked {
                    (self.since, self.bad) = (Some(Instant::now()), "");
                }
                return (true, !self.bad.is_empty());
            }
        }
        (false, !self.bad.is_empty())
    }
}

#[derive(Default)]
pub(super) struct Pace {
    /// Whether it has its full height where there is room. Else it is low, as in a low window.
    pub on: bool,
    /// The rows that it takes of the pane now.
    pub rows: usize,
    /// It cannot be had now: the metrics are missing, too old to know it, or did not answer. It is asked for all the same.
    pub gone: bool,
    /// It was there before, also before this start, so whoever looks for it has to read why it isn't.
    had: bool,
    /// The whole pane, with the rows of the strip and of the keys.
    pane: Option<Size>,
    now: Shape,
    /// Where the pointer is on it, and since when.
    at: Option<(f64, Instant)>,
    /// The pictures of its rows, and those on the screen.
    ids: Vec<u32>,
    shown: Vec<u32>,
}

impl Pace {
    pub fn new(dir: &Path) -> Pace {
        let on = std::fs::read_to_string(dir.join(".pace")).map_or(true, |v| v.trim() != "off");
        Pace { on, gone: std::env::var_os("BOARD_METRICS").is_none_or(|m| m.is_empty()), had: dir.join(".charts").exists(), ..Default::default() }
    }
    /// Its rows over a list in this pane. Over a card it has none, since that needs the room.
    pub fn high(&self) -> usize {
        if self.gone { (self.had && self.tall() > 0) as usize } else { self.tall() }
    }
    /// The same, if it can be had.
    fn tall(&self) -> usize {
        match self.pane.map_or(0, |s| s.rows) { 30.. if self.on => 7, 16.. => 2, _ => 0 }
    }
    /// For whoever looks after the Floor: whether it is as it should be.
    pub fn says(&self) -> &'static str {
        if self.tall() == 0 { "no chart" } else if self.gone || self.now.read.is_none() { "chart missing" } else { "chart there" }
    }
}

impl App {
    /// The size that is left for all else, once the row of keys and the strip have their rows.
    pub(super) fn fit_in(&mut self, size: Size) {
        let (reads, p) = (self.entry || self.lands(), &mut self.pace);
        p.pane = Some(size);
        p.rows = if reads { 0 } else { p.high() };
        self.left = size.cols.saturating_sub(WIDEST) / 2;
        self.size = Size { cols: size.cols.min(WIDEST), rows: size.rows.saturating_sub(1 + p.rows).max(2), ..size };
        let px = (self.size.cols * self.size.cell.0, p.tall() * self.size.cell.1);
        if p.now.size != px {
            // The wait for a picture of this size begins now, unless they were gone before.
            let since = if p.now.bad.is_empty() { Some(Instant::now()) } else { p.now.since };
            p.now = Shape { size: px, runs: p.now.runs.take(), since, bad: p.now.bad, ..Default::default() };
        }
        p.at = None;
        p.ids.clear();
        p.shown.clear();
    }

    /// The strip goes while a card is read, and comes back with the list. How many rows that gives or takes now.
    pub(super) fn pace_fit(&mut self) -> i64 {
        let was = self.pace.rows as i64;
        if let Some(pane) = self.pace.pane.filter(|_| (if self.entry || self.lands() { 0 } else { self.pace.high() }) as i64 != was) {
            self.fit_in(pane);
            self.last.clear();
        }
        was - self.pace.rows as i64
    }

    /// The key p: the large chart or the small one, which it remembers. It always says what it did, also where the picture takes a moment.
    pub(super) fn pace_key(&mut self) {
        let there = std::env::var_os("BOARD_METRICS").is_some_and(|m| !m.is_empty());
        if there && !self.pace.gone && self.pace.pane.is_some_and(|s| s.rows < 30) {
            self.says = "large needs 30 rows".into();
            return;
        }
        self.pace.on = !self.pace.on;
        let (size, other) = if self.pace.on { ("large", "small") } else { ("small", "large") };
        // Not by whether they have answered that they can run: in the first seconds they have not.
        self.says = match (there, self.pace.gone) {
            (false, _) => format!("{size}, without metrics"),
            (_, true) => format!("{size}, no metrics yet"),
            _ => format!("{size} chart, p for {other}"),
        };
        // After that sentence, so that a failure is never written over.
        self.remember(".pace", if self.pace.on { "on" } else { "off" });
        self.pace.now.began = None;
        RESIZED.store(true, Relaxed);
    }

    /// Asks for it when it is time, and takes it when it is there. True if there is something new to show.
    pub(super) fn pace_due(&mut self) -> bool {
        let p = &mut self.pace;
        // Also while a card is read, so that it is right when one goes back.
        if p.tall() == 0 {
            return false;
        }
        let was = p.now.bad;
        let (new, gone) = p.now.due(&self.tmp);
        if gone != p.gone && (gone || new) || gone && was != p.now.bad {
            p.gone = gone;
            RESIZED.store(true, Relaxed);
        }
        if gone {
            return false;
        }
        if new {
            // What draws it can also open them.
            self.metrics = self.metrics.take().or_else(metrics);
            if !std::mem::replace(&mut p.had, true) {
                let _ = std::fs::write(self.dir.join(".charts"), "");
            }
            p.ids.clear();
            return p.rows > 0;
        }
        if p.at.is_some_and(|a| a.1.elapsed() >= RESTS) {
            p.at = None;
            p.ids.clear();
            return true;
        }
        false
    }

    /// Whether it is waited for, so that its first picture comes at once.
    pub(super) fn pace_waits(&self) -> bool {
        self.pace.rows > 0 && !self.pace.gone && self.pace.now.read.is_none()
    }

    /// The pointer is here, in pixels of the strip, or not on it.
    pub(super) fn pace_at(&mut self, x: Option<f64>) {
        let was = self.pace.at.map(|a| a.0);
        self.pace.at = x.map(|x| (x, Instant::now()));
        if was != x {
            self.pace.ids.clear();
        }
    }

    fn pace_words(&self) -> Option<Found> {
        let (say, x) = (self.pace.now.say.as_ref()?, self.pace.at?.0);
        let num = |j: &J, k: &str| j.get(k).num().unwrap_or(-1.0);
        let words = |j: &J| j.get("words").arr().iter().map(|w| w.str().to_string()).collect::<Vec<_>>();
        let n = say.get("number");
        if x >= num(n, "left") && x < num(n, "right") {
            return Some((words(n), None));
        }
        if x < num(say, "left") || x > num(say, "right") {
            return None;
        }
        let far = |j: &J| (num(j, "x") - x).abs();
        let best = say.get("points").arr().iter().min_by(|a, b| far(a).total_cmp(&far(b)))?;
        Some((words(best), Some((num(best, "x"), num(best, "y")))))
    }

    /// The strip with the pointer on it. In the low one there is no room for a box: its words stand in one line.
    fn pace_picture(&self) -> Vec<u8> {
        let ((w, h), mut px) = (self.pace.now.size, self.pace.now.px.clone());
        let Some((words, point)) = self.pace_words().filter(|p| !p.0.is_empty()) else { return px };
        let (u, wide, high) = (self.size.unit(), w as f64, h as f64);
        let (mut mark, mut say) = (self.blank(), self.blank());
        if self.pace.rows < 7 {
            say.fill(Rect { x: 0.0, y: 0.0, w: wide, h: high }, BOX, 0.0);
            say.one(&words.join("   "), 11.0, WHITE, false, (8.0 * u, 0.0), wide - 16.0 * u, high, false);
            over(&mut px, &compose(w, h, &[(&say, 0.0, 0.0, high)]));
            return px;
        }
        let day = self.pace.now.say.as_ref().map_or((0.0, high), |s| (s.get("top").num().unwrap_or(0.0), s.get("bottom").num().unwrap_or(high)));
        if let Some((x, y)) = point {
            mark.fill(Rect { x: x - u / 4.0, y: day.0, w: u / 2.0, h: day.1 - day.0 }, DIM, 0.0);
            for (r, c) in [(4.5 * u, EDGE), (3.0 * u, WHITE)] {
                mark.fill(Rect { x: x - r, y: y - r, w: 2.0 * r, h: 2.0 * r }, c, r);
            }
        }
        let line = (15.0 * u).min((high - 10.0 * u) / words.len() as f64);
        let mut much = 0.0f64;
        // Drawn once to measure it, and then where there is room: beside the point, on its right if it fits.
        for place in [None, Some(())] {
            let from = point.map_or(self.pace.at.map_or(0.0, |a| a.0), |p| p.0) + 8.0 * u;
            let full = much + 16.0 * u;
            let x = if from + full <= wide - 2.0 * u { from } else { (from - 16.0 * u - full).max(2.0 * u) };
            say = self.blank();
            for (i, t) in words.iter().enumerate() {
                let ink = if i == 0 { WHITE } else { WORDS };
                much = much.max(say.one(t, 11.0, ink, i == 0, (x + 8.0 * u, 5.0 * u + i as f64 * line), wide, line, false));
            }
            if place.is_some() {
                say.ground(Rect { x, y: 2.0 * u, w: full, h: words.len() as f64 * line + 6.0 * u }, (BOX, 0.96), EDGE, 5.0 * u);
            }
        }
        over(&mut px, &compose(w, h, &[(&mark, 0.0, 0.0, high), (&say, 0.0, 0.0, high)]));
        px
    }

    /// The pictures of its rows, or none as long as it is not here.
    pub(super) fn pace_pics(&mut self) -> Vec<u32> {
        let row = self.size.cols * self.size.cell.0 * self.size.cell.1 * 4;
        if self.pace.ids.is_empty() && self.pace.now.px.len() == self.pace.high() * row {
            let px = self.pace_picture();
            for part in px.chunks_exact(row) {
                let mut h = std::collections::hash_map::DefaultHasher::new();
                ("pace", part).hash(&mut h);
                let key = h.finish();
                let id = match self.pics.get(&key) {
                    Some(p) => p.0,
                    None => self.store(key, part.to_vec()),
                };
                self.pace.ids.push(id);
            }
        }
        self.pace.ids.clone()
    }

    /// What has to be written so that it stands there.
    pub(super) fn pace_rows(&mut self) -> String {
        let mut f = String::new();
        if self.pace.rows == 0 {
            return f;
        }
        if self.pace.gone {
            if self.last.is_empty() {
                let m = std::env::var_os("BOARD_METRICS").map(PathBuf::from).and_then(|m| Some(m.file_name()?.to_string_lossy().into_owned()));
                let why = if self.pace.now.bad.is_empty() { "does not answer" } else { self.pace.now.bad };
                let words = m.map_or("No charts: the metrics are not installed".into(), |m| format!("No charts: {m} {why}. It is tried again"));
                let words: String = words.chars().take(self.size.cols).collect();
                f = format!("\x1b[1;1H\x1b[0m\x1b[K\x1b[1;{}H\x1b[38;2;255;110;199m{words}\x1b[0m", self.left + 1);
            }
            return f;
        }
        let ids = self.pace_pics();
        // The list has just come down to its place, and the picture is not here yet.
        if ids.is_empty() && self.last.is_empty() {
            f = (1..=self.pace.rows).map(|y| format!("\x1b[{y};1H\x1b[0m\x1b[K")).collect();
        }
        for (y, id) in ids.iter().enumerate().filter(|(y, id)| self.pace.shown.get(*y) != Some(id)) {
            f += &format!("\x1b[{};{}H{}", y + 1, self.left + 1, place(*id, 0, self.size.cols));
        }
        self.pace.shown = ids;
        f
    }

    /// The screen was cleared.
    pub(super) fn pace_anew(&mut self) {
        self.pace.shown.clear();
    }
    pub(super) fn pace_on(&self) -> bool {
        self.pace.at.is_some()
    }
    pub(super) fn pace_ids(&self) -> impl Iterator<Item = u32> + '_ {
        self.pace.shown.iter().copied()
    }
    /// For the checks: its rows, whether its picture is there, and whether words stand at the pointer.
    pub(super) fn pace_state(&self) -> String {
        format!("pace={} drawn={} words={}", self.pace.rows, !self.pace.now.px.is_empty() as u8, self.pace_words().map_or(String::new(), |w| w.0.join("|").replace(' ', "_")))
    }
}

/// One picture over another. The one above has its colours multiplied with their alpha, as Core Graphics makes it.
fn over(under: &mut [u8], above: &[u8]) {
    for (p, o) in under.chunks_exact_mut(4).zip(above.chunks_exact(4)).filter(|x| x.1[3] != 0) {
        let left = p[3] as u32 * (255 - o[3] as u32) / 255;
        let all = o[3] as u32 + left;
        for i in 0..3 {
            p[i] = ((o[i] as u32 * 255 + p[i] as u32 * left) / all).min(255) as u8;
        }
        p[3] = all as u8;
    }
}

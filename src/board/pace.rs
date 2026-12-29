//! The pace of the day, as a strip at the very top of every screen of ours. phactory-metrics counts and draws it, into two files: the
//! picture, and what the pointer finds in it. Here stand only its place, and the line, the dot and the box of the pointer.
use super::*;

/// So often it is asked for anew. One count takes about 5 seconds of a processor.
const EVERY: Duration = Duration::from_secs(300);
/// Leaving the pane says nothing, so the box of a pointer that rests goes by itself.
const RESTS: Duration = Duration::from_secs(10);
const BOX: Rgb = (27, 17, 48);
const EDGE: Rgb = (168, 112, 255);
const WORDS: Rgb = (187, 181, 204);

/// What the pointer finds: words, and the point of the day that they are of, if it is not the number.
type Found = (Vec<String>, Option<(f64, f64)>);

#[derive(Default)]
pub(super) struct Pace {
    pub on: bool,
    /// The rows that it takes of the pane now.
    pub rows: usize,
    /// It cannot be had here: the metrics are missing, or too old to know it.
    pub gone: bool,
    size: (usize, usize),
    px: Vec<u8>,
    say: Option<J>,
    /// The file that was read last, by when it was written.
    read: Option<std::time::SystemTime>,
    runs: Option<std::process::Child>,
    began: Option<Instant>,
    /// Where the pointer is on it, and since when.
    at: Option<(f64, Instant)>,
    /// The pictures of its rows, and those on the screen.
    ids: Vec<u32>,
    shown: Vec<u32>,
}

impl Pace {
    pub fn new(dir: &Path) -> Pace {
        let on = std::fs::read_to_string(dir.join(".pace")).map_or(true, |v| v.trim() != "off");
        Pace { on, gone: std::env::var_os("BOARD_METRICS").is_none_or(|m| m.is_empty()), ..Default::default() }
    }
}

impl App {
    /// The size that is left for all else, once the row of keys and the strip have their rows.
    pub(super) fn fit_in(&mut self, size: Size) {
        let p = &mut self.pace;
        p.rows = if !p.on || p.gone { 0 } else { match size.rows { 30.. => 7, 16.. => 2, _ => 0 } };
        self.left = size.cols.saturating_sub(WIDEST) / 2;
        self.size = Size { cols: size.cols.min(WIDEST), rows: size.rows.saturating_sub(1 + p.rows).max(2), ..size };
        let now = (self.size.cols * self.size.cell.0, p.rows * self.size.cell.1);
        if p.size != now {
            (p.size, p.px, p.say, p.read, p.began, p.at) = (now, Vec::new(), None, None, None, None);
        }
        p.ids.clear();
        p.shown.clear();
    }

    /// The key p, which it remembers.
    pub(super) fn pace_key(&mut self) {
        self.pace.on = !self.pace.on;
        let _ = std::fs::write(self.dir.join(".pace"), if self.pace.on { "on" } else { "off" });
        if self.pace.on && self.metrics.is_none() {
            self.says = "the strip needs phactory-metrics".into();
        }
        (self.pace.gone, self.pace.began) = (self.metrics.is_none(), None);
        RESIZED.store(true, Relaxed);
    }

    /// Asks for it when it is time, and takes it when it is there. True if there is something new to show.
    pub(super) fn pace_due(&mut self) -> bool {
        let p = &mut self.pace;
        if p.rows == 0 {
            return false;
        }
        let out = self.tmp.join(format!("pace-{}x{}", p.size.0, p.size.1));
        let file = |end: &str| PathBuf::from(format!("{}.{end}", out.display()));
        let ended = p.runs.as_mut().and_then(|c| c.try_wait().ok().flatten());
        if let Some(done) = ended {
            p.runs = None;
            if !done.success() && p.read.is_none() && p.began.is_some() {
                p.gone = true;
                RESIZED.store(true, Relaxed);
                return false;
            }
        }
        if p.runs.is_none() && p.began.is_none_or(|b| b.elapsed() >= EVERY) {
            let Some(m) = std::env::var_os("BOARD_METRICS") else { return false };
            let none = std::process::Stdio::null;
            let run = std::process::Command::new(m).args(["strip", &p.size.0.to_string(), &p.size.1.to_string()]).arg(&out).stdin(none()).stdout(none()).stderr(none()).spawn();
            p.gone = run.is_err();
            (p.runs, p.began) = (run.ok(), Some(Instant::now()));
        }
        // The words are written after the picture.
        let written = std::fs::metadata(file("json")).and_then(|m| m.modified()).ok();
        if written.is_some() && written != p.read {
            let (px, say) = (std::fs::read(file("rgba")).unwrap_or_default(), std::fs::read_to_string(file("json")).ok().and_then(|s| json::parse(&s)));
            if px.len() == p.size.0 * p.size.1 * 4 && say.is_some() {
                (p.px, p.say, p.read) = (px, say, written);
                p.ids.clear();
                return true;
            }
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
        self.pace.rows > 0 && self.pace.read.is_none()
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
        let (say, x) = (self.pace.say.as_ref()?, self.pace.at?.0);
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
        let ((w, h), mut px) = (self.pace.size, self.pace.px.clone());
        let Some((words, point)) = self.pace_words().filter(|p| !p.0.is_empty()) else { return px };
        let (u, wide, high) = (self.size.unit(), w as f64, h as f64);
        let (mut mark, mut say) = (self.blank(), self.blank());
        if self.pace.rows < 7 {
            say.fill(Rect { x: 0.0, y: 0.0, w: wide, h: high }, BOX, 0.0);
            say.one(&words.join("   "), 11.0, WHITE, false, (8.0 * u, 0.0), wide - 16.0 * u, high, false);
            over(&mut px, &compose(w, h, &[(&say, 0.0, 0.0, high)]));
            return px;
        }
        let day = self.pace.say.as_ref().map_or((0.0, high), |s| (s.get("top").num().unwrap_or(0.0), s.get("bottom").num().unwrap_or(high)));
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

    /// What has to be written so that it stands there.
    pub(super) fn pace_rows(&mut self) -> String {
        let (rows, row) = (self.pace.rows, self.size.cols * self.size.cell.0 * self.size.cell.1 * 4);
        if rows == 0 || self.pace.px.len() != rows * row {
            return String::new();
        }
        if self.pace.ids.is_empty() {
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
        let mut f = String::new();
        for (y, id) in self.pace.ids.iter().enumerate().filter(|(y, id)| self.pace.shown.get(*y) != Some(id)) {
            f += &format!("\x1b[{};{}H{}", y + 1, self.left + 1, place(*id, 0, self.size.cols));
        }
        self.pace.shown = self.pace.ids.clone();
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
        format!("pace={} drawn={} words={}", self.pace.rows, !self.pace.px.is_empty() as u8, self.pace_words().map_or(String::new(), |w| w.0.join("|").replace(' ', "_")))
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

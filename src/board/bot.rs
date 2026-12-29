//! The score of a card: how much work of agents a yes starts at once, our robot, and what may come after it. It has no unit on the screen.
use super::*;

/// The robot, on a square of 26: boxes with their place, width, height and how round they are. True is what is cut out again, the eyes. Another
/// robot is another list here.
const BOT: [(bool, [f64; 5]); 5] = [(false, [11.5, 1.0, 3.0, 6.0, 0.0]), (false, [10.0, 0.0, 6.0, 4.0, 2.0]), (false, [2.0, 6.0, 22.0, 18.0, 6.0]), (true, [7.0, 12.0, 4.0, 5.0, 2.0]), (true, [15.0, 12.0, 4.0, 5.0, 2.0])];

/// Both numbers, as the phantom gave them: what a yes starts at once, and what may come after it.
pub(super) type Score = (f64, f64);

/// One decimal below 10, and what is there is never 0.
fn number(n: f64) -> String {
    if n >= 9.95 { format!("{n:.0}") } else if n > 0.0 { format!("{:.1}", n.max(0.1)).trim_end_matches(".0").into() } else { "0".into() }
}

/// What may come after it counts from 1 up.
fn later(s: Score) -> Option<String> {
    (s.1 >= 1.0).then(|| number(s.1))
}

impl Entry {
    /// The same in words, for whoever cannot see the picture.
    pub(super) fn score_says(&self) -> Option<String> {
        self.score.map(|s| format!("score {}{}", number(s.0), later(s).map_or(String::new(), |l| format!(", later {l}"))))
    }
}

impl App {
    /// The score, which ends at `end`. How wide it is.
    pub(super) fn score(&self, m: &mut Sheet, e: &Entry, size: f64, end: (f64, f64), high: f64) -> f64 {
        let Some(s) = e.score else { return 0.0 };
        let (u, mut x) = (self.size.unit(), end.0);
        if let Some(l) = later(s) {
            x -= m.one(&l, size, DIM, false, (x, end.1), 60.0 * u, high, true) + 4.0 * u;
        }
        let one = size * 1.13 * u / 26.0;
        x -= 26.0 * one;
        for (cut, [left, top, w, h, round]) in BOT {
            let r = Rect { x: x + left * one, y: end.1 + (high - 26.0 * one) / 2.0 - 0.5 * u + top * one, w: w * one, h: h * one };
            if cut { m.cut(r, round * one) } else { m.fill(r, self.theme.lead[1], round * one) }
        }
        x -= 4.0 * u;
        end.0 - x + m.one(&number(s.0), size, WHITE, true, (x, end.1), 60.0 * u, high, true)
    }

    /// How old a card is, which ends at `end`, and its score at the left of that. How wide both are.
    pub(super) fn aged(&self, m: &mut Sheet, e: &Entry, size: f64, ink: Rgb, end: (f64, f64), high: f64) -> f64 {
        let u = self.size.unit();
        let long = m.one(&age(e.asked), size, ink, false, end, 80.0 * u, high, true);
        if e.score.is_none() { long } else { long + 13.0 * u + self.score(m, e, size, (end.0 - long - 13.0 * u, end.1), high) }
    }
}

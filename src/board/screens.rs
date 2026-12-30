//! The screen as text, in about 30 states: each word and each box with its place, colour and size, as the board draws it. All of them stand in
//! checks/screens.txt, and any difference makes the check red.
//!
//! `cargo test screens -- --test-threads=1` compares. It writes what it saw into tmp/screens.txt, so a change that is wanted is taken over by
//! `cp tmp/screens.txt checks/screens.txt`, and git shows what became different.
//!
//! The page of the reader is md-editor's: here it is said which rows it has, what its text and its comments are, and a number for how it is drawn.
//! If only that number is another one, the reader draws the page in another way, as after an update of md-editor. The widths of words are those of this
//! Mac's font, so another version of macOS can move them.
use super::ground::{Ground, card, fix, hide, private};
use super::*;
use std::collections::BTreeSet;

/// What the row of a picture shows: from the top of the row, from the left, and in words.
pub type Shown = Vec<(f64, f64, String)>;

/// The parts of a row that are in view, as `compose` draws them.
pub fn shown(parts: &[(Rc<Canvas>, f64, f64, f64)], tints: &[(Rect, Rgb)], title: Option<(f64, f64, f64)>, high: f64) -> Shown {
    let mut all = Shown::new();
    for (c, top, a, b) in parts {
        for (y, h, x, what) in &c.md.said {
            let y = y - top;
            if y < b.min(high) && y + h > a.max(0.0) {
                all.push((y, *x, what.clone()));
            }
        }
    }
    all.extend(tints.iter().map(|(r, c)| (r.y, r.x, format!("mark {:.0}x{:.0} {}", r.w, r.h, crate::draw::colour(*c)))));
    all.extend(title.map(|t| (t.1, t.0, format!("title, {:.2} large", t.2))));
    all
}

/// Times of day are other ones each time, and what stands beside them moves with them.
fn no_times(s: &str) -> (String, bool) {
    let mut c: Vec<char> = s.chars().collect();
    let mut found = false;
    for i in 0..c.len().saturating_sub(4) {
        let digits = [i, i + 1, i + 3, i + 4];
        if c[i + 2] == ':' && digits.iter().all(|n| c[*n].is_ascii_digit()) {
            digits.iter().for_each(|n| c[*n] = '0');
            found = true;
        }
    }
    (c.into_iter().collect(), found)
}

impl App {
    fn screen(&self) -> String {
        let high = self.size.cell.1 as f64;
        // What reaches over several rows is in each of them, and stands here once.
        let (mut all, mut pages) = (BTreeSet::new(), Vec::new());
        for (y, (id, next, from)) in self.last.iter().enumerate() {
            // In the move from one card to the next each row has a piece of both.
            let moves = *from > 0;
            if moves {
                all.insert(((y as f64 * high) as i64, 0, format!("the next picture has {from} columns")));
            }
            for id in std::iter::once(id).chain(moves.then_some(next)) {
                match self.seen.get(id) {
                    Some(s) => all.extend(s.iter().map(|(top, x, what)| {
                        let (what, time) = no_times(what);
                        ((y as f64 * high + top).round() as i64, if time { -1 } else { x.round() as i64 }, what)
                    })),
                    None if *id > 0 => pages.push(y),
                    None => {}
                }
            }
        }
        let mut out: String = all.iter().map(|(y, x, what)| format!("{y:5} {x:5}  {what}\n")).collect();
        if let (Some(a), Some(b)) = (pages.first(), pages.last()) {
            out += &format!("the page in rows {a} to {b}, {} of them\n", pages.len());
        }
        if let Some(o) = self.open.as_ref().filter(|_| self.entry) {
            out += &format!("at line {} of the page\nits foot: {}\n", o.r.line(), o.foot());
            out += &o.text.lines().map(|l| format!("  | {l}\n")).collect::<String>();
            // The words of each comment, also of one that is still typed.
            let e = &self.entries[o.e];
            for n in e.notes.iter().chain(&e.whole) {
                let at = if n.part.is_empty() { "on the whole".into() } else { format!("on line {} of {}", n.line, n.part) };
                out += &format!("a comment {at}, {}: {:?}\n", if n.sent.is_some() { "sent" } else { "not sent" }, n.text);
            }
            // Only the reader knows how it draws the page and its comments. It gives a number for each row, which another word or place changes.
            let mut h = std::hash::DefaultHasher::new();
            o.signs().hash(&mut h);
            out += &format!("the page as the reader draws it: {:016x}\n", h.finish());
        }
        if self.helping {
            out += &self.help_page();
        }
        out += &format!("the row of keys: {}\n", self.row_was);
        // The first line has the number of the process.
        out += &self.in_words().lines().skip(1).map(|l| format!("  > {l}\n")).collect::<String>();
        no_times(&hide(&out)).0.replace('\x1b', "^")
    }
}

/// The states, one after the other.
struct Screens(String);

impl Screens {
    fn put(&mut self, name: &str, g: &Ground) {
        self.0 += &format!("==== {name}\n{}\n", g.a.screen());
    }
    /// The same board after each of these: its name, and keys with a space between them.
    fn keys(&mut self, of: &str, g: &mut Ground, all: &[(&str, &str)]) {
        for (name, keys) in all {
            keys.split(' ').for_each(|k| g.key(k));
            g.rest(700);
            self.put(&format!("{of}: {name}"), g);
        }
    }
}

const PAGE: &str = "The lamps in the shop are old, and 2 of them are out.\n\n- The red one stands at the door\n- The blue one is in the window\n\nWe buy new ones on Friday, and the old ones go to the cellar.\n";

/// 13 cards of all kinds, and more than 5 of them in the section that is open. Their signs and ages are made up too, so they are the same each time.
fn all_kinds() {
    card("lamp", &["--title", "May the lamps in the shop be changed?", "--guess", "180", "--later", "720"], PAGE);
    card("door", &["--title", "Which door gets the new sign, the one at the front or the one that leads to the yard?", "--ways", "2"], "");
    card("two", &["--title", "Which of the lamps go?", "--ask", "The red one", "--ask", "The blue one"], PAGE);
    card("review", &["--kind", "review", "--step", "Verification", "--checked", "2 of 4", "--title", "Is the window done?"], "");
    (0..8).for_each(|i| card(&format!("more{i}"), &["--title", &format!("Is the shop open on day {i}?"), "--guess", "12"], ""));
    card("stop", &["--blocks", "--title", "May the key be copied?"], "");
    for (i, id) in ["lamp", "door", "two", "review", "more0", "more1", "more2", "more3", "more4", "more5", "more6", "more7", "stop"].iter().enumerate() {
        fix(id, &format!("a{i:x}b"), 20.5 * (i + 1) as f64);
    }
}

/// To a card of the list and into it, by the keys that a person has for it.
fn into(g: &mut Ground, id: &str) {
    g.key("g");
    for _ in 0..g.a.entries.len() {
        if g.state("id") != id {
            g.key("j");
        }
    }
    assert_eq!((g.state("screen"), g.state("id")), ("overview".into(), id.into()));
    g.key("\r");
}

#[test]
fn every_screen_is_as_it_was() {
    let mut s = Screens(String::new());
    s.put("nothing waits", &Ground::new(100, 55, || ()));

    let mut g = Ground::new(100, 55, all_kinds);
    s.put("the list", &g);
    s.keys("the list", &mut g, &[("3 down", "j j j"), ("the last", "G"), ("its section opened", "\t"), ("as lines", "g v"), ("as cards again", "v"), ("help", "?"), ("the work", "? w")]);
    // From the work it is f that leads back.
    g.key("f");
    assert_eq!((g.state("screen"), g.state("id")), ("overview".into(), "lamp".into()));
    for (cols, rows) in [(60, 30), (160, 70), (100, 55)] {
        g.resize(cols, rows);
        g.rest(700);
        s.put(&format!("the list on {cols} x {rows}"), &g);
    }

    // Into a card, and the picture in the middle of it.
    g.press("\r", 80);
    s.put("a card opens", &g);
    g.rest(700);
    s.put("a card", &g);
    s.keys("a card", &mut g, &[("yes chosen", "\t"), ("no chosen", "\t"), ("back to the last thing", "\x1b[Z \x1b[Z \x1b[Z"), ("a comment is typed", "C w h y"), ("the comment is there", "\r"), ("the end of the page", "G"), ("the letters are lit", "\x01")]);
    g.resize(60, 30);
    g.rest(700);
    s.put("a card on 60 x 30", &g);
    g.resize(100, 55);
    // The letters are still lit, and a second C-a would only end that. So Escape comes first.
    s.keys("a card", &mut g, &[("answered, with the comment", "\x1b \x01 y")]);
    assert_eq!((g.state("screen"), g.card("lamp").get("state").str()), ("overview".into(), "progress"));

    for id in ["door", "two", "review", "stop"] {
        into(&mut g, id);
        g.rest(1500);
        s.put(&format!("the card {id}"), &g);
        if id == "two" {
            s.keys("the card two", &mut g, &[("1 of 2 marked", "\t \t \t \r")]);
        }
        g.key("\x7f");
        g.rest(700);
    }
    drop(g);

    // How old it is counts from when it was asked, so it was asked just now. That second is in its ID.
    let since = (now() as i64).to_string();
    let ask = |more: &str| format!(r#"[{{"code":"a1","pane":"shop","name":"the shop","folder":"/x/shop","asks":"go on?","about":"New lamps","since":{since},{more}}}]"#);
    for (name, more) in [
        ("a command that ph holds", r#""text":"tool: Bash\nfolder: /x/shop\ncommand: gh repo edit me/lamps --visibility public""#),
        ("a command that is cut", r#""kind":"dialog","no":"Escape","cut":true,"text":" Bash command\n\n   git push --force origin main\n   Say it\n\n Do you want to proceed?\n""#),
        ("a question with answers", r#""kind":"dialog","same":"resume","text":"Go on?","options":[{"n":1,"words":"From a summary","recommended":true},{"n":2,"words":"With all of it"}]"#),
    ] {
        let mut g = Ground::new(100, 55, || ());
        g.asks(&ask(more));
        g.rest(700);
        s.put(&format!("{name}, in the list"), &g);
        s.keys(name, &mut g, &[("open", "\r")]);
    }

    let root = Path::new(env!("CARGO_MANIFEST_DIR"));
    let out = s.0.replace(&since, "SINCE");
    assert_eq!(private(&out), None, "this line has a home folder or the number of the process in it, so nothing was written");
    std::fs::write(root.join("tmp/screens.txt"), out).unwrap();
    let diff = std::process::Command::new("diff").current_dir(root).args(["-u", "-F", "^====", "checks/screens.txt", "tmp/screens.txt"]).output().unwrap();
    assert!(diff.status.success(), "{}{}", String::from_utf8_lossy(&diff.stdout), String::from_utf8_lossy(&diff.stderr));
}

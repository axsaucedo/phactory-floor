//! The screen as text, in about 30 states: each word and each box with its place, colour and size, as the board draws it. All of them stand in
//! checks/screens.txt, and any difference makes the check red.
//!
//! `cargo test screens -- --test-threads=1` makes them twice and compares. It writes what it saw into tmp/screens.txt, so a change that is wanted is taken over by
//! `cp tmp/screens.txt checks/screens.txt`, and git shows what became different.
//!
//! The page of the reader is md-editor's: here it is said which rows it has, what its text and its comments are, and a number for how it is drawn.
//! The same number is there for all that the board draws itself: a shadow, a clip or a height that is wrong is in no word.
//! If only the number of the page is another one, the reader draws the page in another way, as after an update of md-editor. The widths of words are those of this
//! Mac's font, so another version of macOS can move them. On such a Mac FLOOR_OTHER_MAC=1 leaves these numbers out, and nothing else (ground.rs).
use super::ground::{Ground, OWN, SUM, as_it_was, card, fix, fix_ask, hide, work};
use super::*;
use std::collections::BTreeSet;

/// Whether the rows are painted too. Only this check wants their number, and for the others it would be work for nothing.
pub static PAINTS: AtomicBool = AtomicBool::new(false);
/// FNV-1a over a picture, by 2 points at once.
pub fn sum(px: &[u8]) -> u64 {
    px.chunks_exact(8).fold(0xcbf2_9ce4_8422_2325_u64, |h, p| (h ^ u64::from_le_bytes(p.try_into().unwrap())).wrapping_mul(0x100_0000_01b3))
}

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
        let (mut all, mut pages, mut own) = (BTreeSet::new(), Vec::new(), 0_u64);
        for (y, (id, next, from)) in self.last.iter().enumerate() {
            // In the move from one card to the next each row has a piece of both.
            let moves = *from > 0;
            if moves {
                all.insert(((y as f64 * high) as i64, 0, format!("the next picture has {from} columns")));
            }
            for id in std::iter::once(id).chain(moves.then_some(next)) {
                match self.seen.get(id) {
                    Some((s, drawn)) => {
                        // A row with a time of day looks different each time.
                        if !s.iter().any(|s| no_times(&s.2).1) {
                            own = own.rotate_left(1) ^ drawn;
                        }
                        all.extend(s.iter().map(|(top, x, what)| {
                            let (what, time) = no_times(what);
                            ((y as f64 * high + top).round() as i64, if time { -1 } else { x.round() as i64 }, what)
                        }));
                    }
                    None if *id > 0 => pages.push(y),
                    None => {}
                }
            }
        }
        let mut out: String = all.iter().map(|(y, x, what)| format!("{y:5} {x:5}  {what}\n")).collect();
        out += &format!("{OWN}{own:016x}\n");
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
            // Only the reader knows how it draws the page and its comments, so this is a sum over the picture. Its own numbers for its rows are not used:
            // they come from a part of Rust that may count in another way in another version. This one is FNV-1a, by the point.
            let px = o.r.picture(0, o.r.rows());
            let sum = px.chunks_exact(4).fold(0xcbf2_9ce4_8422_2325_u64, |h, p| (h ^ u64::from(u32::from_le_bytes([p[0], p[1], p[2], p[3]]))).wrapping_mul(0x100_0000_01b3));
            out += &format!("{SUM}{sum:016x}\n");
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

/// 13 cards of all kinds, and more than 5 of them in the section that is open. Their signs and ages are made up too, so they are the same each time:
/// each age is in the middle of an hour, so that a slow Mac doesn't bring it to the next one.
fn all_kinds() {
    card("lamp", &["--title", "May the lamps in the shop be changed?", "--guess", "180", "--later", "720"], PAGE);
    card("door", &["--title", "Which door gets the new sign, the one at the front or the one that leads to the yard?", "--ways", "2"], "");
    card("two", &["--title", "Which of the lamps go?", "--ask", "The red one", "--ask", "The blue one"], PAGE);
    card("review", &["--kind", "review", "--step", "Verification", "--checked", "2 of 4", "--title", "Is the window done?"], "");
    (0..8).for_each(|i| card(&format!("more{i}"), &["--title", &format!("Is the shop open on day {i}?"), "--guess", "12"], ""));
    card("stop", &["--blocks", "--title", "May the key be copied?"], "");
    for (i, id) in ["lamp", "door", "two", "review", "more0", "more1", "more2", "more3", "more4", "more5", "more6", "more7", "stop"].iter().enumerate() {
        fix(id, &format!("a{i:x}b"), 60.0 * i as f64 + 90.0);
    }
}

/// The pieces of the work of each kind in their groups, and then in the one order of all work.
fn the_work(s: &mut Screens) {
    let mut g = Ground::new(100, 55, || {
        work(&[
            ("w1a", "The sign over the door, the one that is seen from the road and from the yard", r#""is": "waits for the host user", "by": "card a2b", "says": "You, card a2b", "step": "ADRs", "card": "a2b", "session": "smith", "took": 59"#),
            ("w2b", "The gate", r#""is": "to be ended", "by": "smith", "says": "Ready", "step": "Verification", "checked": "2 of 2", "session": "smith", "took": 60"#),
            ("w3c", "The lamp", r#""is": "waits for a merge", "by": "branch lamp", "says": "Ready, branch lamp", "step": "Verification", "checked": "1 of 2", "session": "the one with a long name for a session", "took": 61, "ready": true"#),
            ("w4d", "The bell", r#""is": "stands still", "by": "cook", "says": "Stopped, cook is closed", "step": "Research", "session": "cook", "took": 125"#),
            ("w5e", "The rope", r#""is": "at work", "by": "baker", "says": "Running baker", "step": "Verification", "checked": "1 of 2", "session": "baker", "at": true, "last": "two hooks are in", "took": 7"#),
            ("w6f", "The oil", r#""is": "next", "says": "Waits for w5e", "step": "Research", "after": "w5e""#),
            ("w7g", "The nail", r#""is": "needs a card", "says": "Waits for a card", "step": "ADRs""#),
            ("w8h", "The key", r#""is": "done", "says": "Done", "step": "Verification", "session": "smith", "took": 180, "proof": "file key", "seen by": "phantom""#),
        ]);
        card("lamp", &["--title", "May the lamps in the shop be changed?"], "");
        fix("lamp", "a0b", 90.0);
    });
    s.keys("the work", &mut g, &[("in groups", "w"), ("2 down", "j j"), ("a piece", "\r"), ("back", "\x1b")]);
    g.resize(60, 30);
    g.rest(700);
    s.put("the work in a narrow window", &g);
    drop(g); // 1 board at a time
    let mut g = Ground::new(100, 55, || {
        work(&[
            ("o1a", "The sign over the door, the one that is seen from the road and from the yard", r#""is": "at work", "says": "Running baker", "step": "Research", "session": "baker", "place": 1, "tag": "shop""#),
            ("o2b", "The gate", r#""is": "waits for the host user", "says": "You, card a2b", "step": "ADRs", "place": 30, "tag": "yard""#),
            ("o3c", "The lamp", r#""is": "waits for a merge", "says": "Ready, branch lamp", "step": "Verification", "place": 31, "tag": "shop""#),
            ("o4d", "The bell", r#""is": "next", "says": "Waits for o3c", "step": "Research", "place": 61, "tag": "" "#),
        ]);
        card("lamp", &["--title", "May the lamps in the shop be changed?"], "");
        fix("lamp", "a0b", 90.0);
    });
    s.keys("the order", &mut g, &[("of all", "w"), ("1 workstream", "\t"), ("the next", "\t"), ("the last one there", "G")]);
    g.resize(60, 30);
    g.rest(700);
    s.put("the order in a narrow window", &g);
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
    PAINTS.store(true, Relaxed);
    as_it_was("screens", "######## ", all_screens);
}

/// In pieces that need nothing of each other, so that several programs can share them.
fn all_screens(wanted: &dyn Fn(usize) -> bool) -> String {
    let all: [(&str, &dyn Fn(&mut Screens)); 7] = [("the list", &the_list), ("a card", &a_card), ("other cards", &other_cards), ("asks 1", &|s| a_question(s, 0)), ("asks 2", &|s| a_question(s, 1)), ("asks 3", &|s| a_question(s, 2)), ("the work", &the_work)];
    let mut s = Screens(String::new());
    for (_, (name, make)) in all.iter().enumerate().filter(|(i, _)| wanted(*i)) {
        s.0 += &format!("######## {name}\n\n");
        make(&mut s);
    }
    s.0
}

fn the_list(s: &mut Screens) {
    s.put("nothing waits", &Ground::new(100, 55, || ()));

    let mut g = Ground::new(100, 55, all_kinds);
    s.put("the list", &g);
    s.keys("the list", &mut g, &[("3 down", "j j j"), ("the last", "G"), ("its section opened", "\t"), ("as lines", "g v"), ("as cards again", "v"), ("help", "?"), ("the work", "? w"), ("enter on the empty work", "\r")]);
    assert_eq!(g.state("screen"), "work");
    // From the work it is f that leads back.
    g.key("f");
    assert_eq!((g.state("screen"), g.state("id")), ("overview".into(), "lamp".into()));
    for (cols, rows) in [(60, 30), (160, 70), (100, 55)] {
        g.resize(cols, rows);
        g.rest(700);
        s.put(&format!("the list on {cols} x {rows}"), &g);
    }
}

/// Into a card, and the picture in the middle of it.
fn a_card(s: &mut Screens) {
    let mut g = Ground::new(100, 55, all_kinds);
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
}

fn other_cards(s: &mut Screens) {
    let mut g = Ground::new(100, 55, all_kinds);
    for id in ["door", "two", "review", "stop"] {
        into(&mut g, id);
        g.rest(1500);
        s.put(&format!("the card {id}"), &g);
        if id == "two" {
            s.keys("the card two", &mut g, &[("1 of 2 marked", "\t \t \t \r")]);
            // At 75 columns its head says more than below, and on another screen each size is another one.
            g.resize(75, 40);
            g.rest(700);
            s.put("the card two on 75 x 40", &g);
            g.cell(8, 17);
            g.rest(700);
            s.put("the card two where a cell has 8 x 17 points", &g);
            g.key("\x7f");
            g.rest(700);
            s.put("the list where a cell has 8 x 17 points", &g);
            g.cell(16, 33);
            g.resize(100, 55);
            into(&mut g, id);
        }
        g.key("\x7f");
        g.rest(700);
    }
    // A comment on the heading of the 2nd part, and where it stands when the card is opened again.
    into(&mut g, "two");
    let at = |g: &Ground| g.a.open.as_ref().map(|o| (o.r.line(), o.starts[1] - 2)).unwrap();
    for _ in 0..40 {
        if at(&g).0 != at(&g).1 {
            g.key("j");
        }
    }
    assert_eq!(at(&g).0, at(&g).1, "the check itself: j does not come to the heading");
    s.keys("the card two", &mut g, &[("a comment on the heading of its 2nd part", "\r h i g h \r")]);
    g.key("\x7f");
    g.rest(700);
    into(&mut g, "two");
    g.rest(1500);
    s.put("the card two: opened again with that comment", &g);
}

fn a_question(s: &mut Screens, i: usize) {
    let (name, more) = [
        ("a command that ph holds", r#""text":"tool: Bash\nfolder: /x/shop\ncommand: gh repo edit me/lamps --visibility public""#),
        ("a command that is cut", r#""kind":"dialog","no":"Escape","cut":true,"text":" Bash command\n\n   git push --force origin main\n   Say it\n\n Do you want to proceed?\n""#),
        ("a question with answers", r#""kind":"dialog","same":"resume","text":"Go on?","options":[{"n":1,"words":"From a summary","recommended":true},{"n":2,"words":"With all of it"}]"#),
    ][i];
    let mut g = Ground::new(100, 55, || ());
    // How old it is counts from when it was asked, so it was asked just now. That second is in its ID.
    let since = (now() as i64).to_string();
    let question = format!("ask-a1-{since}");
    fix_ask(&question, if more.contains("resume") { "asks-resume-2" } else { &question }, &format!("b{}b", i + 2));
    g.asks(&format!(r#"[{{"code":"a1","pane":"shop","name":"the shop","folder":"/x/shop","asks":"go on?","about":"New lamps","since":{since},{more}}}]"#));
    g.rest(700);
    s.put(&format!("{name}, in the list"), &g);
    s.keys(name, &mut g, &[("open", "\r")]);
    s.0 = s.0.replace(&since, "SINCE");
}

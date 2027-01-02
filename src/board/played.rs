//! What a person did and what came of it, played again. checks/played.txt has both: the lines at the left edge are what comes in, taken from the
//! checks play, answers and gives, and the lines set in behind each are all that came of it: the state, what is on the disk, what went to the
//! phantom, to ph and to a session. Any difference makes the check red.
//!
//! `cargo test played -- --test-threads=1` plays all of it twice. It writes what it saw into tmp/played.txt, so a change that is wanted is taken over by
//! `cp tmp/played.txt checks/played.txt`, and git shows what became different. A new recording is new lines at the left edge.
use super::ground::{Ground, How, as_it_was, card, ended, fix, hide, python, sessions, store, store_py, tells};
use super::*;

/// A word of a line, and whether it stood in quotes.
type Word = (String, bool);

/// What stands in quotes is one word. Between single ones it stays to the letter, as JSON.
fn words(line: &str) -> Vec<Word> {
    let (mut all, mut rest) = (Vec::new(), line.trim());
    while let Some(c) = rest.chars().next() {
        let quoted = c == '"' || c == '\'';
        let (word, more) = if quoted { rest[1..].split_once(c).expect("a quote has its end") } else { rest.split_once(' ').unwrap_or((rest, "")) };
        all.push((if c == '"' { word.replace("\\n", "\n") } else { word.into() }, quoted));
        rest = more.trim_start();
    }
    all
}

fn key(name: &str) -> &str {
    match name {
        "enter" => "\r",
        "new-line" => "\x1b\r",
        "back" => "\x7f",
        "esc" => "\x1b",
        "tab" => "\t",
        "shift-tab" => "\x1b[Z",
        "C-a" => "\x01",
        "up" => "\x1b[A",
        "down" => "\x1b[B",
        "right" => "\x1b[C",
        "left" => "\x1b[D",
        one if one.chars().count() == 1 => one,
        _ => panic!("there is no key {name}"),
    }
}

/// Times of day are other ones each time, and the day on which a card was asked is another one tomorrow.
fn no_times(s: &str) -> String {
    let asked = " of the card, asked ";
    let s = s.split(asked).enumerate().map(|(i, t)| if i == 0 { t.into() } else { format!("DAY{}", t.get(10..).unwrap_or_default()) }).collect::<Vec<_>>().join(asked);
    let mut c: Vec<char> = s.chars().collect();
    for i in 0..c.len().saturating_sub(4) {
        let digits = [i, i + 1, i + 3, i + 4];
        if c[i + 2] == ':' && digits.iter().all(|n| c[*n].is_ascii_digit()) {
            digits.iter().for_each(|n| c[*n] = '0');
        }
    }
    c.into_iter().collect()
}

/// What the phantom does: a card, which sessions there are, and all that store.py has. The three signs of a card are made up here, else they are drawn by lot.
fn phantom(w: &[Word], signs: usize) {
    let mut args: Vec<&str> = w.iter().map(|w| w.0.as_str()).collect();
    let page = args.iter().position(|a| *a == "--page").map_or("", |i| args.drain(i..i + 2).next_back().unwrap());
    match args[0] {
        "card" => {
            card(args[1], &args[2..], page);
            fix(args[1], &format!("a{signs}b"), 10.0);
        }
        "sessions" => sessions(&args[1..]),
        _ => drop(store(&args, page)),
    }
}

/// The accepted work as `ph work ls` has it: a piece's state, its step and where it stands are in no file, they are looked up.
fn work(g: &Ground) -> String {
    let py = store_py().with_file_name("work.py");
    let out = python(&py, &["ls", "--json"], &[("WORK_BOARD", &g.a.dir.to_string_lossy())], "").unwrap_or_else(|e| panic!("work.py: {}", hide(&e)));
    let all = json::parse(&out).expect("work.py gave no JSON");
    let piece = |w: &J| ["title", "state", "step", "is", "by", "session", "ends", "yes", "source"].iter().map(|k| (k, w.get(k).str())).filter(|x| !x.1.is_empty()).map(|(k, v)| format!("{k}: {v}")).collect::<Vec<_>>().join("\n");
    all.arr().iter().map(piece).collect::<Vec<_>>().join("\n--\n")
}

/// All that came of it so far, each thing by its name.
fn came(g: &Ground, ids: &[String]) -> Vec<(String, String)> {
    let state = said_there(g.a.state_file.as_ref().unwrap());
    // How many pictures there are is nobody's business.
    let mut all = vec![("state".into(), state.split_whitespace().filter(|w| !w.starts_with("pics=")).collect::<Vec<_>>().join(" "))];
    // Which cards the board has, in their order, also while one of them is open.
    all.push(("the list".into(), g.a.entries.iter().map(|e| e.id.as_str()).collect::<Vec<_>>().join(" ")));
    let cards = json::parse(&store(&["cards"], "")).unwrap();
    for id in ids {
        let c = cards.arr().iter().find(|c| c.get("id").str() == id).unwrap_or(&J::Null);
        let a = c.get("answer");
        let out = |j: &J| if j.get("sent").num().is_some() { "sent" } else { "not sent" };
        let said = |j: &J| if j.yes() { format!("{} {}", j.get("is").str(), out(j)) } else { "-".into() };
        let mut now = format!("{}, yes: {}", if !c.yes() { "gone" } else if c.get("over").yes() { "settled" } else { c.get("state").str() }, said(a.get("yes")));
        now += &a.get("each").arr().iter().map(|e| format!(", {}", said(e))).collect::<String>();
        for n in a.get("comments").arr() {
            now += &format!("\n{}, line {} of {}, on {:?}: {:?}", out(n), n.get("line").num().unwrap_or(0.0), n.get("part").str(), n.get("quote").str(), n.get("text").str());
        }
        now += &a.get("whole").arr().iter().map(|n| format!("\n{}, on the whole: {:?}", out(n), n.get("text").str())).collect::<String>();
        all.push((format!("card {id}"), now));
    }
    // The ID of an answer is another one each time, so it is a number here: the same number is the same answer once more.
    let told: Vec<J> = g.told().iter().filter_map(|t| json::parse(t)).filter(|t| t.get("text").str() != "ready").collect();
    let mut named: Vec<&str> = Vec::new();
    let mut ph = Vec::new();
    for t in &told {
        let id = t.get("id").str();
        if !id.is_empty() && !named.contains(&id) {
            named.push(id);
        }
        let number = named.iter().position(|n| *n == id).map_or("without an ID".into(), |i| format!("answer {}", i + 1));
        ph.push(format!("{number} | {}", ["op", "pane", "name", "title", "text", "data"].map(|k| t.get(k).str()).join(" | ")));
    }
    all.extend([("to the phantom".into(), g.sent()), ("to ph".into(), ph.join("\n")), ("to a session".into(), tells())]);
    let pages: Vec<PathBuf> = std::fs::read_dir(g.a.dir.with_file_name("work")).into_iter().flatten().flatten().map(|f| f.path()).filter(|f| f.extension().is_some_and(|e| e == "md")).collect();
    all.push(("the work".into(), if pages.is_empty() { String::new() } else { work(g) }));
    // A piece of work has three signs too, which work.py draws by lot.
    let signs: Vec<&str> = pages.iter().filter_map(|f| f.file_stem()?.to_str()).filter(|s| s.len() == 3).collect();
    all.iter_mut().for_each(|a| a.1 = signs.iter().fold(no_times(&hide(&a.1)), |t, s| t.replace(s, "???")));
    all
}

#[test]
fn what_was_done_comes_to_the_same() {
    as_it_was("played", "== ", played);
}

fn played(wanted: &dyn Fn(usize) -> bool) -> String {
    let was = Path::new(env!("CARGO_MANIFEST_DIR")).join("checks/played.txt");
    let (mut out, mut before, mut g) = (String::new(), Vec::<Vec<Word>>::new(), None::<Ground>);
    let (mut ids, mut seen, mut signs) = (Vec::<String>::new(), Vec::<(String, String)>::new(), 0);
    // Which recording it is, and those that nobody wants now are left out.
    let mut at = None;
    for line in std::fs::read_to_string(&was).unwrap().lines().filter(|l| !l.starts_with("    ")) {
        if line.starts_with("== ") {
            at = Some(at.map_or(0, |n: usize| n + 1));
        }
        if at.is_some_and(|n| !wanted(n)) {
            continue;
        }
        out += &format!("{line}\n");
        let w = words(line);
        let text = |i: usize| w.get(i).map_or("", |w| w.0.as_str());
        let number = |i: usize| text(i).parse::<usize>().unwrap();
        if text(0) == "card" && !ids.iter().any(|i| i == text(1)) {
            ids.push(text(1).into());
        }
        match text(0) {
            "" | "#" => continue,
            // A new recording: the last board goes, and what stands before "start" is there when the next one begins.
            "==" => {
                g = None;
                (before, ids, seen, signs) = Default::default();
                continue;
            }
            "start" => {
                g = Some(Ground::new(number(1), number(2), || before.iter().enumerate().for_each(|(i, w)| phantom(w, i))));
                signs = before.len();
            }
            _ if g.is_none() => {
                before.push(w);
                continue;
            }
            _ => {}
        }
        let g = g.as_mut().unwrap();
        match text(0) {
            "start" => {}
            "keys" => w[1..].iter().for_each(|(k, quoted)| if *quoted { g.types(k) } else { g.key(key(k)) }),
            "size" => g.resize(number(1), number(2)),
            "wait" => g.rest(number(1) as u64),
            "ph" => match text(1) {
                "goes-on" => g.ph_goes_on(),
                "becomes" => g.becomes(text(2), text(3)),
                "refuses" => g.ph(How::Refuses(text(2).into()), usize::MAX),
                how => g.ph(match how { "takes" => How::Takes, "silent" => How::Silent, "lost" => How::Lost, "late" => How::Late, "no-proof" => How::NoProof, _ => panic!("ph does no {how}") }, usize::MAX),
            },
            "asks" => g.asks(text(1)),
            "file" => std::fs::write(g.a.dir.join(text(1)), text(2)).unwrap(),
            "look" => out += &g.words().lines().skip(1).map(|l| format!("    > {}\n", no_times(l))).collect::<String>(),
            _ => {
                signs += 1;
                g.after(|| phantom(&w, signs));
            }
        }
        g.rest(700);
        // An answer can make a piece of work, by a program of its own.
        if w.iter().any(|w| w.0 == "C-a") {
            ended();
            g.rest(1300);
        }
        let now = came(g, &ids);
        for (what, is) in &now {
            let old = seen.iter().find(|s| s.0 == *what).map_or("", |s| &s.1);
            if is != old {
                // Of what only grows the new end is enough.
                let new = is.strip_prefix(old).filter(|_| what.starts_with("to ")).unwrap_or(is);
                out += &format!("    {what}: {}\n", new.trim().replace('\n', "\n      "));
            }
        }
        seen = now;
    }
    drop(g);
    out
}

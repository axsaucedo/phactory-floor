//! What the board decides, asked directly: the order, what goes first, what is sent, on which line a comment stands and what a command is said to
//! do. No key and no picture, only tables of cases. Each case is something that they would lose or be told wrongly. What needs the board itself
//! takes it from ground.rs, and then calls the function that decides.
//!
//! `cargo test decides -- --test-threads=1`, since ground.rs sets the environment.
use super::acts::{acts, commands, short, steps};
use super::ground::{Ground, card, hide, keep, part, python, store_py};
use super::*;

fn dir(name: &str) -> PathBuf {
    let d = Path::new(env!("CARGO_MANIFEST_DIR")).join("tmp/decides").join(format!("{}-{name}", std::process::id()));
    std::fs::create_dir_all(&d).unwrap();
    d
}
fn entry(json: &str) -> Entry {
    Entry::read(&json::parse(json).unwrap())
}

#[test]
fn the_order_of_all_that_waits() {
    let d = dir("order");
    let e = |id: &str, more: &str| format!("{{\"id\":\"{id}\",\"state\":\"open\",\"asked\":100{more}}}");
    let seven = |last: &str| "abcdefg".chars().map(|c| e(&c.to_string(), if c == 'g' { last } else { "" })).collect::<Vec<_>>();
    let sent = |id: &str, t: u32| e(id, &format!(",\"answer\":{{\"yes\":{{\"is\":\"yes\",\"sent\":{t}}}}}")).replace("open", "progress");
    // The cards, .order, and what comes out as "group:ID".
    let table = [
        ("the file has the order, not the list", vec![e("a", ""), e("b", ""), e("c", "")], "c\na\nb\n", "0:c 0:a 0:b"),
        ("what has no place stands behind the first 5", seven(""), "a\nb\nc\nd\ne\nf\n", "0:a 0:b 0:c 0:d 0:e 2:g 2:f"),
        ("behind the first 5 what holds up work is first", seven(",\"holds\":\"p\""), "a\nb\nc\nd\ne\nf\ng\n", "0:a 0:b 0:c 0:d 0:e 1:g 2:f"),
        ("what has its answer takes no place, and the last answer is first", vec![sent("x", 200), e("a", ""), sent("y", 300)], "x\ny\na\n", "0:a 3:y 3:x"),
        ("what asks nothing any more and is only here for its words stands behind all", vec![e("x", ",\"over\":true"), e("a", "")], "x\na\n", "0:a 2:x"),
    ];
    for (why, cards, order, want) in table {
        std::fs::write(d.join(ORDER), order).unwrap();
        let got = in_order(&json::parse(&format!("[{}]", cards.join(","))).unwrap(), &d);
        assert_eq!(got.iter().map(|e| format!("{}:{}", e.group(), e.id)).collect::<Vec<_>>().join(" "), want, "{why}");
    }
}

#[test]
fn what_is_written_first() {
    // d is a draft, s goes out, a is taken back, t is told, l reads the list.
    let job = |s: &str| {
        let id = s[1..].to_string();
        match &s[..1] {
            "d" => Job::Save(id, "".into()),
            "s" => Job::Send(id, "".into()),
            "a" => Job::Again(id, String::new(), String::new()),
            "t" => Job::Tell("".into(), "".into(), id),
            _ => Job::List(0, None),
        }
    };
    for (all, want) in [("d1 d2", "d1"), ("l d1", "d1"), ("l", "l"), ("d1 s2", "s2"), ("d1 d2 s2", "d2"), ("d1 d2 a2", "d2"), ("l t1", "t1"), ("s1 d1", "s1"), ("d2 s1 s2", "s1")] {
        let all: Vec<&str> = all.split(' ').collect();
        assert_eq!(all[next(&all.iter().map(|s| job(s)).collect())], want, "{all:?}");
    }
}

#[test]
fn what_goes_out_of_a_card() {
    let say = |is: &str, sent: &str| format!("{{\"is\":\"{is}\",\"sent\":{sent}}}");
    // What the file says: the card's own yes and those of 2 things. Then whether it still asks, and what was only picked in the file.
    let table = [
        ("nothing", "null".into(), vec![], true, None),
        ("a yes that is out", say("yes", "200"), vec![], false, None),
        ("a no that is out", say("no", "200"), vec![], false, None),
        ("a yes that somebody put into the file is no answer", say("yes", "null"), vec![], true, Some(true)),
        ("1 of 2 things has its answer", "null".into(), vec![say("yes", "200"), "null".into()], true, None),
        ("both have it", "null".into(), vec![say("yes", "200"), say("no", "200")], false, None),
    ];
    for (why, yes, each, asks, early) in table {
        let names = each.iter().map(|_| "\"x\"").collect::<Vec<_>>().join(",");
        let e = entry(&format!("{{\"id\":\"a\",\"asked_as\":\"n\",\"yes\":\"Go.\",\"asks\":[{names}],\"answer\":{{\"yes\":{yes},\"each\":[{}]}}}}", each.join(",")));
        assert_eq!((e.asks(), e.early(), e.drafts()), (asks, early, 0), "{why}");
        // Nothing was pressed, so no answer may be in what store.py send takes.
        let nulls = vec!["null"; each.len()].join(",");
        assert_eq!(e.keys(), format!("{{\"asked_as\":\"n\",\"yes\":null,\"each\":[{nulls}]}}"), "{why}");
    }
    // A yes to another text than the card has now says so, and one that is pressed names the text.
    let mut e = entry(r#"{"id":"a","asked_as":"0123456789abcdef","asked":86400,"asked_of":["T","Go."],"yes":"Go.","older":"Your yes of 1 Jan 09:36 was to an older text of this card","answer":{"yes":{"is":"yes","sent":200}}}"#);
    assert_eq!(e.answered(), Some(("Your yes of 1 Jan 09:36 was to an older text of this card".into(), false)));
    assert!(!e.message().contains("To version"));
    e.said = Some((true, None));
    assert!(e.message().ends_with("Yes: Go.\n    To version 0123 of the card, asked 1970-01-02 00:00 UTC"), "{}", e.message());
    let tell = format!("r1{}", e.allows());
    let record = json::parse(&e.record("i", &tell, "m", &e.message(), 300.0, "", false)).unwrap();
    let mut later = e.clone();
    (later.asked, later.asked_as) = (99999.0, "f".repeat(16));
    assert!(e.made(&record) && later.made(&record), "its own message is known again, also after the card has changed");
    // One in doubt from the program before, whose record has no such time and its text no such line. Else its yes would go out twice.
    let before = json::parse(&e.record("i", &tell, "m", &e.message_with(false), 300.0, "", false).replace("\"asked\":86400,", "")).unwrap();
    assert!(before.get("asked").num().is_none() && !before.get("text").str().contains("To version") && e.made(&before) && later.made(&before), "a message from before is known");
    let mut e = entry(r#"{"id":"a","asked_as":"n","yes":"Go.","asks":["x","y"],"answer":{"comments":[
        {"part":"p","line":3,"quote":"q","text":"old","at":1,"sent":2},{"part":"p","line":7,"quote":"say \"q\"","text":"two\nrows","at":5}]}}"#);
    assert_eq!((e.unsent(), e.going().as_str()), (1, "1 comment"));
    e.each[1].said = Some((false, None));
    assert_eq!(e.going(), "1 of 2 answers, with 1 comment");
    assert_eq!(e.keys(), r#"{"asked_as":"n","yes":null,"each":[null,"no"]}"#);
    // Of the comments only what is new, with its line and its words.
    let a = json::parse(&e.answer(None)).unwrap();
    let c = a.get("comments").arr();
    assert_eq!((c.len(), c[0].get("line").num(), c[0].get("text").str(), c[0].get("quote").str()), (1, Some(7.0), "two\nrows", "say \"q\""));
    for (text, dots) in [(".", true), (" ..", true), ("no", false), ("?", false)] {
        assert_eq!(entry(&format!("{{\"answer\":{{\"whole\":[{{\"text\":\"{text}\"}}]}}}}")).only_dots(), dots, "{text:?}");
    }
}

#[test]
fn what_was_pressed_stays_on_the_same_question_only() {
    let file = r#"{"id":"a","yes":"Go.","asked_as":"n","answer":{"yes":{"is":"yes"}}}"#;
    let mut old = entry(file);
    old.said = Some((true, None));
    for (file, said) in [(file.to_string(), Some((true, None))), (file.replace("\"n\"", "\"m\""), None), (file.replace(":\"yes\"", ":\"no\""), None)] {
        let mut new = entry(&file);
        new.keep(&old);
        assert_eq!(new.said, said, "{file}");
    }
}

/// Every line of every part: the page says the line in the part, and a comment that is there already comes back on its own.
#[test]
fn a_comment_has_the_line_of_its_part() {
    let d = dir("lines");
    let same = "the same words\n\nthe same words\n\nother words\n\nthe same words\n";
    std::fs::write(d.join("one.md"), same).unwrap();
    std::fs::write(d.join("two.md"), format!("# Its own head\n\n{same}")).unwrap();
    std::fs::write(d.join("q.md"), "May it go?\n").unwrap();
    let size = Size { cols: 100, rows: 55, cell: (16, 33) };
    let (one, two, q) = (("Text", "one.md"), ("More", "two.md"), ("The question", "q.md"));
    for (yes, parts) in [("", vec![one]), ("Go.", vec![one]), ("Go.", vec![two, one]), ("Go.", vec![one, q, two])] {
        let names: Vec<String> = parts.iter().map(|p| format!("{{\"name\":\"{}\",\"file\":\"{}\"}}", p.0, p.1)).collect();
        let card = |answer: &str| entry(&format!("{{\"id\":\"a\",\"title\":\"A card\",\"state\":\"open\",\"yes\":\"{yes}\",\"parts\":[{}],\"answer\":{{{answer}}}}}", names.join(",")));
        let e = card("");
        let o = Open::new(0, &e, &d, size, None).unwrap();
        let mut there = Vec::new();
        for (l, text) in o.text.lines().enumerate().filter(|l| l.1.ends_with("words") || l.1 == "# Its own head") {
            let (p, line) = o.place(l + 1).unwrap();
            let file = parts[p].1;
            there.push((file, line));
            let part = std::fs::read_to_string(d.join(file)).unwrap();
            assert_eq!(part.lines().nth(line - 1), Some(text), "line {} of the page is line {line} of {file}, with {parts:?}", l + 1);
            // Written on this line, the card opened again, and another comment written: the first one is still on this line.
            let mut e = card(&format!("\"comments\":[{{\"part\":\"{file}\",\"line\":{line},\"quote\":\"{text}\",\"text\":\"why\",\"at\":1}}]"));
            let mut o = Open::new(0, &e, &d, size, None).unwrap();
            let notes = d.join(".pages/a.notes.txt");
            let old = std::fs::read_to_string(&notes).unwrap();
            std::fs::write(&notes, format!("{old}a.md:{}: go on.\n    > \n", o.whole)).unwrap();
            assert!(o.hear(&mut e, true) && e.whole.len() == 1 && e.whole[0].text == "go on.", "with {parts:?}");
            assert_eq!(e.notes.iter().map(|n| (n.part.as_str(), n.line, n.text.as_str())).collect::<Vec<_>>(), [(file, line, "why")], "opened again, {parts:?}");
        }
        // The same words stand on several lines, so only the numbers in their order say that none is missing and none is told for another.
        let all: Vec<(&str, usize)> = parts.iter().flat_map(|p| match p.1 { "one.md" => vec![1, 3, 5, 7], "two.md" => vec![1, 3, 5, 7, 9], _ => vec![] }.into_iter().map(|l| (p.1, l))).collect();
        assert_eq!(there, all, "with {parts:?}");
        assert_eq!(o.place(o.whole), None);
    }
}

/// Another Floor has sent a comment, and the page that is open here has it still. The same words written again are a new one, also when that Floor makes the file anew
/// with the new one alone. If they delete it here, it is the new one that goes.
#[test]
fn the_same_words_again_stay_when_another_floor_writes_the_file() {
    let d = dir("again");
    std::fs::write(d.join("one.md"), "One lamp.\n").unwrap();
    let size = Size { cols: 100, rows: 55, cell: (16, 33) };
    let notes = d.join(".pages/a.notes.txt");
    for (here, left) in [(false, 1), (true, 0)] {
        let mut e = entry(r#"{"id":"a","title":"A card","state":"open","yes":"Go.","parts":[{"name":"Text","file":"one.md"}],"answer":{"whole":[{"text":"a green one","at":1}]}}"#);
        let mut o = Open::new(0, &e, &d, size, None).unwrap();
        let old = std::fs::read_to_string(&notes).unwrap();
        assert!(old.contains("a green one"), "{old}");
        e.whole.clear();
        o.gone.push((String::new(), "a green one".into()));
        std::fs::write(&notes, old.repeat(2)).unwrap();
        assert!(o.hear(&mut e, true) && e.whole.len() == 1 && o.gone.len() == 1, "written again: {:?}", e.whole.len());
        std::fs::write(&notes, &old).unwrap();
        assert!(o.hear(&mut e, here));
        assert_eq!((e.whole.len(), o.gone.len()), (left, 1 - left), "the file has 1 of them, written here: {here}");
    }
}

#[test]
fn what_a_command_is_said_to_do() {
    // The command, what is the title, and words that its steps must have.
    for (c, title, step) in [
        ("git push origin main", "push to origin", "no sign of force"),
        ("git push https://github.com/me/lamp.git main", "push lamp to GitHub", "[me/lamp](https://github.com/me/lamp)"),
        ("git push --weird origin main", "push to origin, perhaps with force", "cannot tell"),
        ("cd /x && git -C /y push --force origin main", "force push to origin", "overwritten"),
        ("git push origin +main", "force push to origin", "overwritten"),
        ("git push origin :old", "push to origin, with deletions", "Deletes `old`"),
        ("rm -rf old; gh repo delete me/lamp --yes", "delete the repository me/lamp", "cannot be taken back"),
        ("gh repo edit me/lamp --visibility public", "make me/lamp public", "can be copied"),
        ("gh repo create me/lamp --public", "create the public repository me/lamp", "public"),
        ("bash -c 'rm -r notes'", "delete notes", "Deletes"),
        ("X=1 sudo rm notes", "delete notes", "Deletes"),
        ("sudo -u me rm notes", "delete notes", "Deletes"),
        ("gh pr merge 7 -R me/lamp", "merge pull request 7 in me/lamp", "Merges pull request 7"),
        ("gh api -X DELETE repos/me/lamp", "change something on GitHub", "Changes something"),
        ("gh api repos/me/lamp", "", "Runs `gh api`"),
        ("cargo publish", "publish on crates.io", "cannot be taken back"),
        ("ls | xargs echo > list.txt", "", "Writes `list.txt`"),
        ("echo $(date)", "", "cannot be seen here"),
        ("cat a 2>&1 | head", "", "Only reads"),
        // What is only said, or given to a command as a text, is not done.
        ("cat a; echo 'rm notes'", "", "Only reads"),
        ("cat <<'E'\nrm notes\nE", "", "Only reads"),
    ] {
        let all = commands(c);
        assert_eq!(acts(&all).first().map_or("", |a| &a.short), title, "{c}");
        assert!(steps(&all).join(" ").contains(step), "{c}: {:?}", steps(&all));
    }
    // What is left out of the short form can only read, and what can't be taken back is marked.
    for (c, has) in [("cat a; rm b", "rm b   # deletes"), ("git push -f origin x", "# overwrites"), ("cat a; ls; touch b", "and 2 more steps that only read"), ("cat a | sh", "cat a")] {
        assert!(short(&commands(c)).contains(has), "{c}: {}", short(&commands(c)));
    }
}

#[test]
fn where_tab_and_the_arrows_lead() {
    use At::*;
    let two = ["--ask", "The red one", "--ask", "The blue one"];
    let none: [&str; 0] = [];
    for (more, answers) in [(&none[..], vec![Yes, No]), (&two[..], vec![Yes, No, Each(0, true), Each(0, false), Each(1, true), Each(1, false)])] {
        let mut g = Ground::new(100, 55, || card("lamp", more, "The old lamp goes into the cellar.\n"));
        g.key("\r");
        let round = |g: &mut Ground, on: bool| {
            let mut all = Vec::new();
            for _ in 0..30 {
                g.a.tab(g.a.at, on);
                if g.a.at == Page {
                    break;
                }
                all.push(g.a.at);
            }
            all
        };
        let mut there = round(&mut g, true);
        assert_eq!(there[..answers.len()], answers);
        assert_eq!(there.last(), Some(&Whole));
        let back = round(&mut g, false);
        there.reverse();
        assert_eq!(back, there, "Shift Tab goes the same way back");
        // With words that are not sent there is one stop more, and with an answer that is sent none for yes and no.
        g.a.entries[0].whole.push(Note { part: String::new(), line: 0, quote: String::new(), text: "why".into(), at: 1.0, sent: None });
        assert_eq!(round(&mut g, true).last(), Some(&Send));
        let e = &mut g.a.entries[0];
        e.said = Some((true, Some(1.0)));
        e.each.iter_mut().for_each(|q| q.said = Some((true, Some(1.0))));
        let there = round(&mut g, true);
        assert!(!there.iter().any(|a| answers.contains(a)) && there.last() == Some(&Send), "{there:?}");
    }
    let mut g = Ground::new(100, 55, || card("lamp", &two, ""));
    let (up, down, right, left) = ("\x1b[A", "\x1b[B", "\x1b[C", "\x1b[D");
    for (from, k, to) in [
        (Yes, right, No), (No, left, Yes), (Page, left, Yes), (No, down, Each(0, true)), (Each(0, false), down, Each(1, false)), (Each(1, true), down, Page),
        (Each(1, false), up, Each(0, false)), (Each(0, true), up, No), (Yes, up, Page), (Each(1, true), right, Each(1, false)), (Each(1, false), left, Each(1, true)),
    ] {
        assert_eq!(g.a.arrow(0, from, k), to, "{from:?} {k:?}");
    }
}

#[test]
fn an_answer_goes_to_its_own_card_and_the_mark_to_the_next() {
    // Which of 3 cards gets which answer, and where the mark stands then.
    for (n, yes, next) in [(0, true, "c1"), (1, false, "c2"), (2, true, "c1")] {
        let mut g = Ground::new(100, 55, || (0..3).for_each(|i| card(&format!("c{i}"), &["--title", &format!("Is it {i}?"), "--place", &(i + 1).to_string()], "")));
        assert_eq!(g.a.entries.iter().map(|e| e.id.as_str()).collect::<Vec<_>>(), ["c0", "c1", "c2"]);
        g.a.decide(n, yes);
        g.rest(1500);
        assert_eq!(g.state("id"), next);
        let sent = g.sent();
        assert!((0..3).all(|i| sent.contains(&format!("Is it {i}?")) == (i == n)) && sent.contains(if yes { "It moves to the window." } else { "It stays." }), "{sent}");
        // What is sent can't be answered again.
        let i = g.a.entries.iter().position(|e| e.id == format!("c{n}")).unwrap();
        g.a.decide(i, !yes);
        g.rest(1500);
        assert_eq!(g.sent(), sent);
    }
}

/// The list goes on to the last row above the keys, and a click on the Yes or No of a card answers it only where all of the card is on the screen. Each place
/// of the list is played, by the wheel, with each such button of a card that is cut, also where only a part of the button is in view, and with 1 whole card.
#[test]
fn a_click_answers_only_a_card_that_is_whole() {
    let cards = || (0..10).for_each(|i| card(&format!("c{i}"), &["--title", &format!("Is it {i}?{}", " The shop opens again in a week.".repeat(i % 3)), "--place", &(i + 1).to_string()], ""));
    let click = |g: &mut Ground, at: (f64, f64)| {
        g.comes(In::Mouse(0, at.0, at.1, true));
        g.comes(In::Mouse(0, at.0, at.1, false));
    };
    // Each button in view: its card, the sign, the middle of what one sees of it, whether all of the card is in view, and whether it is cut at the top.
    let buttons = |g: &Ground| -> Vec<(String, &'static str, (f64, f64), bool, bool)> {
        let ch = g.a.size.cell.1 as f64;
        let (from, to) = (g.a.otop_to as f64 * ch, (g.a.otop_to + g.a.size.rows as i64 - 1) as f64 * ch);
        let seen = |r: &Rect| (r.y.max(from), (r.y + r.h).min(to));
        let there = g.a.over_hits.iter().filter(|h| matches!(h.2, "y" | "n") && seen(&h.0).1 - seen(&h.0).0 > 2.0);
        there.map(|h| {
            let l = g.a.over.as_ref().unwrap().1.iter().find(|l| l.e == h.1).unwrap();
            let at = (h.0.x + h.0.w / 2.0 + (g.a.left * g.a.size.cell.0) as f64, (seen(&h.0).0 + seen(&h.0).1) / 2.0 - from + g.a.pace.rows as f64 * ch);
            (g.a.entries[h.1].id.clone(), h.2, at, l.y >= from && l.y + l.high <= to, l.y < from)
        }).collect()
    };
    let (mut above, mut below) = (0, 0);
    // At the end of the list G moves nothing any more, so the last place is one before it.
    let made = Cell::new(None);
    let mut g = Ground::new(60, 30, || {
        cards();
        made.set(Some(keep()));
    });
    let made = made.take().unwrap();
    g.key("G");
    g.rest(1500);
    let end = g.a.otop_to.min(13);
    assert!(end > 9, "the check itself: the list has only {end} places");
    drop(g);
    let (k, n) = part().unwrap_or((0, 1));
    for down in (0..end).skip(k).step_by(n) {
        let mut g = Ground::new(60, 30, || made.back());
        let there = |g: &mut Ground| {
            g.key("g");
            // g shows the first card, and what stands above it can still be out of view.
            for _ in 0..4 {
                g.comes(In::Mouse(64, 300.0, 700.0, true));
            }
            for _ in 0..down {
                g.comes(In::Mouse(65, 300.0, 700.0, true));
            }
            g.rest(1500);
            assert_eq!(g.a.otop_to, down, "the check itself: the list is too short");
        };
        there(&mut g);
        let all = buttons(&g);
        for (id, k, at, _, top) in all.iter().filter(|b| !b.3) {
            click(&mut g, *at);
            g.rest(1500);
            assert_eq!((g.sent().as_str(), g.state("screen").as_str(), &g.state("id")), ("", "entry", id), "{down} rows down, {k} of {id}, which is cut");
            *if *top { &mut above } else { &mut below } += 1;
            g.key("\x7f");
            there(&mut g);
        }
        // Right behind a key that moves the list no click answers, whatever has come under the pointer.
        let (id, _, at, ..) = if down % 2 == 0 { all.iter().find(|b| b.3 && b.1 == "y") } else { all.iter().rfind(|b| b.3 && b.1 == "y") }.unwrap();
        g.a.tty.keys.extend([In::Key("G".into()), In::Mouse(0, at.0, at.1, true), In::Mouse(0, at.0, at.1, false)]);
        g.rest(1500);
        assert_eq!(g.sent(), "", "{down} rows down, a click while the list moves");
        if g.state("screen") == "entry" {
            g.key("\x7f");
        }
        there(&mut g);
        click(&mut g, *at);
        g.rest(1500);
        assert!(g.sent().contains(&format!("Is it {}?", &id[1..])), "{down} rows down, Yes of {id}, which is whole: {}", g.sent());
    }
    // A part has only a few places of the list, so checks/fast.py adds up what all of them saw.
    println!("cut in view: {above} {below}");
    assert!(n > 1 || above > 3 && below > 3, "the check itself: {above} cut at the top, {below} at the bottom");
}

/// What a session asks: the title, what one can do, and which answer ph gets for a yes and a no.
#[test]
fn a_question_of_a_session_gets_its_own_answer() {
    let q = |code: &str, text: &str, more: &str| format!("{{\"code\":\"{code}\",\"pane\":\"shop\",\"name\":\"the shop\",\"folder\":\"/x/shop\",\"asks\":\"go on?\",\"since\":1000,\"text\":{}{more}}}", json::quote(text));
    let options = |first: bool| format!(",\"kind\":\"dialog\",\"same\":\"resume\",\"options\":[{{\"n\":1,\"words\":\"a\",\"recommended\":{first}}},{{\"n\":2,\"words\":\"b\",\"recommended\":{}}},{{\"n\":3,\"words\":\"never ask\",\"lasting\":true}}]", !first);
    let public = "tool: Bash\nfolder: /x/shop\ncommand: gh repo edit me/lamps --visibility public";
    let screen = " Bash command\n\n   git push --force origin main\n   Say it\n\n Do you want to proceed?\n";
    let keys = ",\"kind\":\"dialog\",\"yes\":\"Enter\",\"no\":\"Escape\"";
    // The answers are none where a yes can only be given in the tab.
    let table = [
        (q("a1", public, ""), "shop: make me/lamps public?", Some("yes"), Some("no")),
        (q("a2", screen, keys), "shop: force push to origin?", Some("yes"), Some("no")),
        (q("a3", screen, ",\"kind\":\"dialog\",\"no\":\"Escape\",\"cut\":true"), "shop: force push to origin?", None, Some("no")),
        (q("a4", "Go on?", &options(true)), "shop: go on from a summary?", Some("1"), Some("2")),
        (q("a5", "Go on?", &options(false)), "shop: go on from a summary?", Some("2"), Some("1")),
        (q("a6", "Log in", ",\"kind\":\"dialog\""), "shop: Log in?", None, None),
    ];
    for (json, title, for_yes, for_no) in &table {
        for (yes, want) in [(true, for_yes), (false, for_no)] {
            let mut g = Ground::new(100, 55, || ());
            g.asks(&format!("[{json}]"));
            assert_eq!(g.a.entries.len(), 1, "{title}");
            let q = json::parse(json).unwrap();
            assert_eq!(g.a.entries[0].title, *title);
            g.a.decide(0, yes);
            g.rest(1500);
            // An answer goes to the question alone: not to one of another name, nothing is entered in the session, and the phantom hears of none.
            let code = q.get("code").str();
            let other: Vec<J> = g.told().iter().filter_map(|t| json::parse(t)).filter(|t| matches!(t.get("op").str(), "answer" | "enter" | "floor") && t.get("text").str() != "ready" && (t.get("op").str(), t.get("name").str()) != ("answer", code)).collect();
            assert!(other.is_empty() && g.sent().is_empty(), "{title} {yes}: {:?} {}", g.told(), g.sent());
            let got: Vec<J> = g.told().iter().filter_map(|t| json::parse(t)).filter(|t| t.get("op").str() == "answer" && t.get("name").str() == q.get("code").str()).collect();
            match want {
                Some(w) => assert!(!got.is_empty() && got.iter().all(|t| t.get("text").str() == *w && t.get("data").str() == b64(q.get("text").str().as_bytes())), "{title} {yes}: {:?}", g.told()),
                None => assert!(got.is_empty(), "{title} {yes}: {:?}", g.told()),
            }
        }
    }
}

#[test]
fn ages_and_scores_in_words() {
    for (s, want) in [(30.0, "0 min"), (3590.0, "59 min"), (3610.0, "1 h"), (47.9 * 3600.0, "47 h"), (48.1 * 3600.0, "2 d")] {
        assert_eq!(age(now() - s), want);
    }
    let mut e = Entry::read(&J::Null);
    for (score, want) in [((0.02, 0.0), "score 0.1"), ((0.0, 0.0), "score 0"), ((2.5, 0.5), "score 2.5"), ((3.0, 1.0), "score 3, later 1"), ((12.4, 20.0), "score 12, later 20")] {
        e.score = Some(score);
        assert_eq!(e.score_says().unwrap(), want);
    }
}

/// In a narrow pane too no 2 texts of a card stand on each other, nothing of it leaves its frame, and what they still have to do isn't cut for
/// the name of a project.
#[test]
fn a_card_stays_in_its_frame_at_each_width() {
    let note = || Note { text: "only the red one".into(), ..Note::read(&J::Null) };
    let form = |kind: &str, more: &str| {
        let mut e = entry(&format!(r#"{{"id":"lamp","state":"open","asked":100,"kind":"{kind}","project":"the phantom","title":"May the lamps in the shop be changed, and the sign over the door with them?","yes":"They are.","no":"They stay."{more}}}"#));
        (e.short, e.score, e.asked) = ("3ty".into(), Some((18.0, 55.0)), now() - 2.0 * 86400.0);
        e
    };
    let settled = |mut e: Entry, was: Option<bool>| {
        (e.over, e.was) = (true, was);
        e.notes = vec![note()];
        e
    };
    let asks = |mut e: Entry| {
        (e.ask, e.holds, e.go, e.step) = (true, true, "shop".into(), "Claude Code".into());
        e
    };
    let study = r#","step":"Verification","checked":"2 of 4","work":"j5t""#;
    let forms = [
        ("a proposal", form("proposal", "")),
        ("one that is settled, with words on it", settled(form("decision", ""), Some(false))),
        ("a research", form("proposal", study)),
        ("a research that is settled", settled(form("proposal", study), Some(true))),
        ("a review", form("review", study)),
        ("what holds up work", Entry { holds: true, ..form("permission", "") }),
        ("the question of a session", asks(form("asks", ""))),
        ("one whose answer did not get in", Entry { failed_as: "the question has changed".into(), ..asks(form("asks", "")) }),
        ("one with things to answer", form("decision", r#","asks":["The red one","The blue one"]"#)),
        ("one with a pick and a comment", Entry { said: Some((true, None)), notes: vec![note()], ..form("decision", "") }),
    ];
    for cols in [34, 45, 55, 75, 110] {
        let g = Ground::new(cols, 40, || ());
        let (u, w, _) = g.a.dims();
        for (name, e) in &forms {
            let mut m = g.a.blank();
            let high = g.a.card(&mut m, e, ORANGE, 0.0, &mut |_, _| ());
            let at = format!("{name}, {cols} columns");
            for (r, _, what) in &m.spans {
                assert!(r.x >= 30.0 * u - 0.5 && r.x + r.w <= w - 30.0 * u + 0.5 && r.y >= 0.0 && r.y + r.h <= high + 0.5, "{at}: {what} leaves the frame, {r:?}");
            }
            let texts: Vec<_> = m.spans.iter().filter(|s| s.1).collect();
            for (i, (a, _, one)) in texts.iter().enumerate() {
                for (b, _, other) in &texts[i + 1..] {
                    let over = (a.x + a.w).min(b.x + b.w) - a.x.max(b.x);
                    assert!(over < 0.5 || (a.y + a.h).min(b.y + b.h) - a.y.max(b.y) < 0.5, "{at}: {one} and {other} stand on each other by {over:.1}");
                }
            }
            let all = texts.iter().map(|t| t.2.as_str()).collect::<String>();
            if cols >= 55 && name.contains("settled") {
                assert!(all.contains("1 comment to send") && all.contains("from before: answer it again"), "{at}: what they have to do is cut: {all}");
            }
            // At the narrowest both are cut, and neither is gone without a sign.
            if name.contains("settled") {
                assert!(all.contains("\"1 co") && all.contains(" from"), "{at}: what they have to do is gone: {all}");
            }
            if name.contains("did not get in") {
                assert!(all.contains("\"your"), "{at}: nothing says that the answer did not get in: {all}");
            }
            if name.contains("question of a session") {
                assert!(all.contains("\"Yes\"") && all.contains("\"No\""), "{at}: no Yes and No: {all}");
            }
        }
    }
    // What stands on the left of Yes and No is cut before it touches them, in narrow and in wide panes.
    let mut g = Ground::new(110, 40, || ());
    let e = Entry { project: "the phantom of the shop with all its lamps and signs".into(), ..asks(form("asks", "")) };
    for cols in (35..=110).step_by(3) {
        g.a.size.cols = cols;
        let (u, _, _) = g.a.dims();
        let mut m = g.a.blank();
        g.a.card(&mut m, &e, ORANGE, 0.0, &mut |_, _| ());
        let texts = || m.spans.iter().filter(|s| s.1);
        let no = texts().filter(|t| t.2.contains('\u{25cb}')).map(|t| t.0).min_by(|a, b| a.x.total_cmp(&b.x)).unwrap();
        for (r, _, what) in texts().filter(|t| (t.0.y - no.y).abs() < 1.0 && t.0.x < no.x) {
            assert!(no.x - (r.x + r.w) >= 17.5 * u, "{cols} columns: {what} comes as near as {:.1} to the buttons", (no.x - (r.x + r.w)) / u);
        }
    }
}

/// What one cannot see stands there by its number, in a command and in the words of a session: a letter without width, one that turns the direction,
/// one that is only a blank. They are those that Unicode calls so, and not those of the list in `plain`.
#[test]
fn what_cannot_be_seen_is_said() {
    let hidden = [0xad, 0x34f, 0x61c, 0x115f, 0x1160, 0x17b4, 0x17b5, 0x180b, 0x180e, 0x180f, 0x200b, 0x200d, 0x200e, 0x200f, 0x2028, 0x2029, 0x202a, 0x202e, 0x2060, 0x2064, 0x2066, 0x2069, 0x206f, 0x3164, 0xfe00, 0xfe0f, 0xfeff, 0xffa0, 0xfff0, 0xe0001, 0xe007f, 0xe01ef];
    let blank = [0xa0, 0x2000, 0x2003, 0x200a, 0x202f, 0x205f, 0x3000];
    for n in hidden.into_iter().chain(blank).chain([0x1b, 0x7f, 0x85]) {
        let c = char::from_u32(n).unwrap();
        assert_eq!(asks::plain(&format!("rm{c}x")), format!("rm<U+{n:04X}>x"), "{n:x}");
    }
    assert_eq!(asks::plain("caf\u{e9} \u{2014} \u{3165}\n\tx"), "caf\u{e9} \u{2014} \u{3165}\n    x", "what can be seen stays");
}

/// An answer is noted for the card that it was given to, and for no other one that waits beside it, also beside an older ph.
#[test]
fn an_answer_is_noted_at_its_own_card() {
    for old in [false, true] {
        let all = || ["lamp", "door", "sign"].iter().for_each(|c| card(c, &["--title", &format!("May the {c} go?")], ""));
        let mut g = if old { Ground::beside_an_old_ph(100, 55, all) } else { Ground::new(100, 55, all) };
        let e = g.a.entries.iter().position(|e| e.id == "door").unwrap();
        g.a.decide(e, true);
        g.rest(2500);
        let noted: Vec<String> = asks::wrote(&g.a.dir).into_keys().map(|k| k.split(' ').next().unwrap().to_string()).collect();
        assert_eq!(noted, ["door"], "beside an old ph: {old}");
    }
}

/// A key that leads somewhere does so at its first press, also on a card with words that are not sent. Only a word behind it holds it back.
#[test]
fn a_key_acts_beside_words_that_are_not_sent() {
    let mut g = Ground::new(100, 55, || card("lamp", &[], ""));
    ["\r", "C"].iter().for_each(|k| g.key(k));
    g.types("only on Sunday");
    ["\r", "\x7f"].iter().for_each(|k| g.key(k));
    assert_eq!((g.state("screen"), g.state("drafts"), g.a.entries[0].drafts()), ("overview".into(), String::new(), 1), "{}", g.words());
    g.key("w");
    assert_eq!(g.state("screen"), "work", "{}", g.words());
    g.key("f");
    g.types("words");
    assert_eq!(g.state("screen"), "overview", "a word is no key: {}", g.words());
}

/// a shows all of a long command at once, and the short form again.
#[test]
fn a_long_command_is_shown_whole_at_its_key() {
    let command = (0..60).map(|i| format!("echo {i}")).collect::<Vec<_>>().join("\n") + "\ntouch lamp";
    let mut g = Ground::new(100, 55, || ());
    g.asks(&format!(r#"[{{"code":"a1","pane":"shop","name":"the shop","folder":"/x/shop","asks":"go on?","since":1000,"text":{}}}]"#, json::quote(&format!("tool: Bash\nfolder: /x/shop\ncommand: {command}"))));
    g.rest(700);
    g.key("\r");
    assert_eq!(g.state("screen"), "entry", "{}", g.words());
    let whole = |g: &Ground| g.a.open.as_ref().unwrap().text.contains("echo 37");
    assert!(!whole(&g), "the check itself: it is shown whole from the start");
    for want in [true, false] {
        // The board takes it up at its next look, and it looks once a second.
        g.press("a", 1300);
        assert_eq!(whole(&g), want, "want {want}: {}", g.a.open.as_ref().unwrap().text);
    }
}

/// 1 broken file holds up no other card: the list comes, the broken card is found by its 3 signs, and a line of .shorts with a word too many ends nothing.
#[test]
fn a_broken_file_holds_up_no_other_card() {
    let g = Ground::new(100, 55, || ["lamp", "door"].iter().for_each(|c| card(c, &[], "")));
    std::fs::write(g.a.dir.join("torn.json"), "{\n \"id\": \"torn\",\n \"short\": \"t7n\",\n \"title\": \"May th").unwrap();
    let shorts = g.a.dir.join(".shorts");
    std::fs::write(&shorts, std::fs::read_to_string(&shorts).unwrap_or_default() + "q7q 0011 ask-a1-5 and more\n").unwrap();
    assert_eq!((g.card("lamp").get("state").str(), g.card("door").get("state").str()), ("open", "open"));
    card("sign", &[], "");
    let why = store_run(&store_py(), &g.a.dir, &["end", "t7n", "it is over"], "").unwrap_err();
    assert!(why.contains("torn") && !why.contains("Traceback"), "{}", hide(&why));
}

/// A decision whose overview has a numbered list says what a yes takes: with --ways, or with an --ask for each. 1 of them is enough, and with none it is refused.
#[test]
fn a_numbered_list_needs_its_way() {
    let g = Ground::new(100, 55, || ());
    let add = |id: &str, more: &[&str]| {
        let all = [&["add", id, "--project", "shop", "--title", "Which lamp is it?", "--kind", "decision", "--guess", "60", "--place", "99", "--summary", "One of these:\n\n1. the red one\n2. the blue one"][..], more].concat();
        store_run(&store_py(), &g.a.dir, &all, "")
    };
    let yes = ["--yes", "It is bought.", "--no", "Nothing is bought."];
    assert!(add("none", &yes).unwrap_err().contains("numbered list"));
    add("ways", &[&yes[..], &["--ways", "1"]].concat()).unwrap_or_else(|e| panic!("{}", hide(&e)));
    add("asks", &[&yes[..], &["--ask", "The red one", "--ask", "The blue one"]].concat()).unwrap_or_else(|e| panic!("{}", hide(&e)));
}

/// A piece of work has their yes once each question of its card is answered, and not before.
#[test]
fn a_piece_has_its_yes_only_when_all_is_answered() {
    let g = Ground::new(100, 55, || ());
    let work = g.a.dir.with_file_name("work");
    std::fs::create_dir_all(&work).unwrap();
    std::fs::write(work.join("b7b.md"), "id: b7b\ntitle: New lamps\nproject: shop\nsteps: R A V\nends: they shine\nyes: do it\nyes at: 2026-12-30 14:48\nsource: log 2026-12-30 14:48\nstarted: 2026-12-30 14:49\n\n## Reports\n\n- 2026-12-30 14:49 going: it begins\n").unwrap();
    card("lamp", &["--work", "b7b", "--step", "Research", "--ask", "The red one", "--ask", "The blue one"], "");
    let step = |each: &str| {
        std::fs::write(g.a.dir.join("lamp.answer.json"), format!("{{\"yes\": null, \"each\": [{each}], \"comments\": [], \"whole\": []}}")).unwrap();
        let out = python(&store_py().with_file_name("work.py"), &["ls", "--json"], &[("WORK_BOARD", &g.a.dir.to_string_lossy())], "").unwrap_or_else(|e| panic!("work.py: {}", hide(&e)));
        json::parse(&out).unwrap().arr()[0].get("step").str().to_string()
    };
    let (yes, no) = (r#"{"is": "yes", "sent": 1798800000}"#, r#"{"is": "no", "sent": 1798800000}"#);
    for (each, want) in [("null, null".to_string(), "Research"), (format!("{yes}, null"), "Research"), (format!("{no}, {no}"), "Research"), (format!("{yes}, {no}"), "ADRs")] {
        assert_eq!(step(&each), want, "{each}");
    }
}

/// What another program writes on the page that is open here is theirs too, without any key: it's on the card, and saved.
#[test]
fn a_comment_of_another_floor_is_heard_while_one_reads() {
    let mut g = Ground::new(100, 55, || card("lamp", &[], ""));
    ["\r", "C"].iter().for_each(|k| g.key(k));
    g.types("only on Sunday");
    g.key("\r");
    let notes = g.a.dir.join(".pages/lamp.notes.txt");
    let had = std::fs::read_to_string(&notes).unwrap();
    assert!(had.contains("only on Sunday"), "{had}");
    std::fs::write(&notes, had.clone() + &had.replace("Sunday", "Monday")).unwrap();
    g.rest(2500);
    let words: Vec<String> = g.card("lamp").get("answer").get("whole").arr().iter().map(|n| n.get("text").str().into()).collect();
    assert_eq!((g.state("screen"), words), ("entry".into(), vec!["only on Sunday".into(), "only on Monday".into()]), "{}", g.words());
}

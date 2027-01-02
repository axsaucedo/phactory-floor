// board add: a card for the host user, a new one or one that comes up again. What is wrong with it is refused in words, and nothing is written then.
use super::*;

const KINDS: [&str; 3] = ["review", "decision", "permission"];
const STEPS: [&str; 3] = ["Research", "ADRs", "Verification"];
/// As in src/entry.rs, beside().
const PICTURES: [&str; 6] = [".png", ".jpg", ".jpeg", ".gif", ".webp", ".heic"];

/// Whether a text has only signs that one can see, and blanks. Rust writes each of the others by its number when it quotes a text. These three it quotes too.
fn is_printable(s: &str) -> bool {
    s.chars().all(|c| matches!(c, '\'' | '"' | '\\') || format!("a{c}").escape_debug().nth(1) == Some(c))
}
#[test]
fn a_hidden_sign_is_found() {
    assert!(is_printable("yes, \"hang\" it\\'s gr\u{fc}n e\u{301} \u{1f4a1} \u{5b57}"));
    for c in "\n\t\u{7f}\u{a0}\u{ad}\u{61c}\u{600}\u{180e}\u{200b}\u{202e}\u{2028}\u{fff9}\u{e000}\u{e0001}\u{e0041}\u{f0000}\u{378}".chars() {
        assert!(!is_printable(&format!("yes{c}")), "{c:?}");
    }
}
/// A text without the addresses of its links: they are not read.
fn without_addresses(s: &str) -> String {
    let (mut out, mut rest) = (String::new(), s);
    while let Some((at, end)) = rest.find("](").and_then(|at| Some((at, at + rest[at..].find(')')?))) {
        out += &rest[..=at];
        rest = &rest[end + 1..];
    }
    out + rest
}
/// Whether this list has an item with that number.
fn has_item(s: &str, n: usize) -> bool {
    s.split('\n').any(|l| l.trim_start_matches(space).starts_with(&format!("{n}. ")))
}
fn is_file(p: &str) -> bool {
    p.starts_with('/') && Path::new(p).is_file()
}
/// Hours, as the picture of a card says them.
pub(super) fn scored(now: J, later: J) -> Out<J> {
    if [&now, &later].iter().any(|n| !n.num().is_some_and(|n| (0.0..1000.0).contains(&n))) {
        return Err("a guess and a score are from 0 up, and below 1,000 hours".into());
    }
    Ok(J::Arr(vec![now, later]))
}
pub(super) fn place(n: &str) -> Out<usize> {
    if digits(n) && !n.starts_with('0') { Ok(n.parse().unwrap_or(usize::MAX)) } else { Err("a place is a number, 1 or more".into()) }
}

impl Store {
    fn panes(&self, of: &str) -> Option<Vec<J>> {
        let r = ph(&[of, "--json"], 20).ok()?;
        if let Ok(J::Arr(all)) = json::whole(&r.out) { Some(all) } else { None }
    }
    /// Whether a session waits, by what ph says and not by what anybody thinks.
    fn stands_still(&self, pane: &str) -> Out<bool> {
        let all = self.panes("ls").ok_or("ph does not answer, so nobody can say whether that session stands still. Leave --holds out")?;
        let p = all.iter().find(|p| p.get("pane").str() == pane).ok_or_else(|| format!("there is no session {pane}"))?;
        // It may go on with something else meanwhile, and ph has it as holding up work.
        let holds = || self.panes("waiting").is_some_and(|all| all.iter().any(|w| w.get("pane").str() == pane && w.get("group").str() == "holds"));
        Ok(p.get("state").str() == "blocked" || p.get("needs").full() || holds())
    }

    pub(super) fn add(&self, v: &[String], given: &str) -> Out<String> {
        let one_word = ["--title", "--project", "--summary", "--kind", "--step", "--yes", "--ways", "--no", "--ask", "--holds", "--checked", "--work", "--from", "--gives", "--ends", "--before", "--after", "--new", "--file"];
        let mut known: Vec<Known> = one_word.iter().map(|k| (*k, 1, false)).collect();
        known.extend([("--blocks", 0, false), ("--guess", 1, true), ("--later", 1, true), ("--place", 1, true), ("--enter", 3, false)]);
        let a = args(v, &known, &["id"])?;
        let missing: Vec<&str> = ["--title", "--project"].into_iter().filter(|k| !a.has(k)).collect();
        if !missing.is_empty() {
            return Err(format!("the following arguments are required: {}", missing.join(", ")));
        }
        let id = a.all("").first().map_or("", String::as_str);
        let (f, all) = (self.file(id, "")?, given.trim_matches(space));
        let [title, project, yes, no, ways, kind, step] = ["--title", "--project", "--yes", "--no", "--ways", "--kind", "--step"].map(|k| a.one(k));
        let [new, gives, ends_at, checked, summary] = ["--new", "--gives", "--ends", "--checked", "--summary"].map(|k| a.one(k));
        let (asks, files, blocks) = (a.all("--ask"), a.all("--file"), a.has("--blocks"));
        let refuse = |why: &str| Err(why.to_string());
        let trim = |s: &str| s.trim_matches(space).to_string();
        let is_there = f.exists();
        if !is_there && is_short(id) && id.bytes().any(|b| b.is_ascii_digit()) {
            return Err(format!("there is no entry {id}. A new one gets its three signs by itself"));
        }
        if id.starts_with("tasks-") {
            return refuse("IDs that begin with tasks- are for the list of tasks");
        }
        if !new.is_empty() && (!is_there || !files.is_empty() || !summary.is_empty() || !all.is_empty()) {
            return refuse("--new is for a card that comes back, and its page is all there is: no --summary, no --file and no text");
        }
        if !new.is_empty() && !is_file(new) {
            return Err(format!("--new takes the whole path of a page that is there, and not {new}"));
        }
        if !all.is_empty() && all.chars().count() < 20 {
            return refuse("the text is what the title leaves out. Say it in a sentence, or leave it out: the title is the question");
        }
        if [project, yes, no].into_iter().chain(asks.iter().map(String::as_str)).any(|x| x.contains(ends)) {
            return refuse("--project, --yes, --no and each --ask are 1 line");
        }
        if !(8..=90).contains(&title.chars().count()) || title.contains('\n') {
            return refuse("a title is one line of 8 to 90 letters, and says what is asked");
        }
        if !KINDS.contains(&kind) {
            return Err(format!("--kind is one of {}", KINDS.join(", ")));
        }
        let enters: Vec<String> = a.all("--enter").iter().map(|x| trim(x)).collect();
        let [go, enter, enter_no] = [0, 1, 2].map(|n| enters.get(n).map_or("", String::as_str));
        if !(go.is_empty() || yes.is_empty() && no.is_empty() && asks.is_empty()) {
            return refuse("what a yes and a no enter is what they do: leave --yes, --no and --ask out");
        }
        let can_enter = |x: &str| (1..=300).contains(&x.chars().count()) && is_printable(x) && !x.starts_with(['/', '!', '#', '&']);
        if !(go.is_empty() || can_enter(enter) && can_enter(enter_no)) {
            return refuse("--enter takes the pane and two texts of one line, up to 300 letters and without / ! # or & at the start: what a yes enters there, and what a no does");
        }
        if (!a.one("--holds").is_empty() || blocks) && kind != "permission" {
            return refuse("only a permission that approved work needs is Blocking. A review or a proposal is Open: leave --holds and --blocks out, and name the session with --from");
        }
        let holds = if kind == "permission" && !blocks { or(a.one("--holds"), go) } else { a.one("--holds") };
        if go.is_empty() && (trim(yes).is_empty() || trim(no).is_empty()) {
            return refuse("--yes and --no are missing: each card is a question, and both say in one line what happens then");
        }
        if !ways.is_empty() && (!go.is_empty() || !asks.is_empty() || trim(ways).is_empty() || ways.chars().count() > 20 || !is_printable(ways)) {
            return refuse("--ways is what y takes, as \"2\", in up to 20 letters, on a card without --ask and --enter");
        }
        if kind == "decision" && ways.is_empty() && asks.is_empty() && new.is_empty() && has_item(summary, 1) && has_item(summary, 2) {
            return refuse("its overview has a numbered list. If they choose one, say with --ways \"N\" which one a yes takes. If they approve several, each is an --ask");
        }
        if asks.len() == 1 || asks.len() > 6 {
            return refuse("--ask is for 2 to 6 things that one card asks for");
        }
        if !STEPS.contains(&step) && (!step.is_empty() || kind == "review") {
            return refuse("--step is Research, ADRs or Verification, and a review needs one");
        }
        let was = if is_there { self.reread(&f)? } else { J::Obj(Vec::new()) };
        // One that comes up again is about the same work.
        let had = if a.one("--work").is_empty() && gives.is_empty() { or_nothing(was.get("work")) } else { String::new() };
        let had: Vec<&str> = split(&had).collect();
        let mut its: Vec<&str> = split(a.one("--work")).collect();
        if its.is_empty() && (had.len() == 1 || had.len() == asks.len()) {
            its = had;
        }
        let there = pages(&self.dir.with_file_name("work"));
        for i in &its {
            if !there.contains_key(*i) {
                return Err(format!("there is no work {i}. ph work lists it"));
            }
        }
        for i in &its {
            let page = there.get(*i).map_or(Ok(String::new()), |p| loose(p))?;
            if page.split("\n\n").next().unwrap_or("").split('\n').any(|l| l.strip_prefix("ended: ").is_some_and(|e| e.chars().next().is_some_and(|c| !space(c)))) {
                return Err(format!("{i} has ended, so an answer would change nothing there. ph work add makes a new piece"));
            }
        }
        if its.len() > 1 && its.len() != asks.len() {
            return Err(format!("--work names 1 piece, or 1 for each --ask in their order. There are {} for {} --ask", its.len(), asks.len()));
        }
        if its.is_empty() && gives.is_empty() && holds.is_empty() && !blocks && go.is_empty() && !self.places().is_empty() {
            return refuse("--work ID is missing: which piece of work it is about, or 1 for each --ask. A new thought gets its piece first: ph work add \"TITLE\" TAG");
        }
        if !(gives.is_empty() || go.is_empty() && a.one("--work").is_empty() && its.is_empty()) {
            return refuse("--gives makes a new piece of work out of the yes: a card that enters its answer in a session, or that has its --work, needs none");
        }
        // One that is settled comes up as another question, with its own minutes.
        let mine = if was.get("state").str() == "done" { &J::Null } else { &was };
        let (guess, later) = (a.int("--guess"), a.int("--later"));
        if !(mine.full() || guess.is_some()) {
            return refuse("--guess MINUTES is missing: how long agents work after a yes, or 0 if it starts no work");
        }
        let minutes = guess.map_or_else(|| mine.field("guess").cloned().unwrap_or(J::Int("0".into())), |g| J::Int(g.to_string()));
        if later.is_some_and(|l| l < 60 && l != 0) {
            return refuse("--later shows from 60 minutes up: give 60 or more, or 0 for none");
        }
        let hours = |m: i64| J::Num(m as f64 / 60.0);
        let mut score = mine.get("score").clone();
        if guess.is_some() || later.is_some() {
            let (at, then) = if let [at, then, ..] = score.arr() { (at.clone(), then.clone()) } else { (J::Num(number(&minutes) / 60.0), J::Int("0".into())) };
            score = scored(guess.map_or(at, hours), later.map_or(then, hours))?;
        }
        if gives.is_empty() != trim(ends_at).is_empty() || !gives.is_empty() && !minutes.full() {
            return refuse("--gives PANE and --ends \"WHERE IT ENDS\" go together, with a --guess above 0");
        }
        if !gives.is_empty() && !self.panes("ls").is_some_and(|all| all.iter().any(|p| p.get("pane").str() == gives)) {
            return Err(format!("there is no session {gives} to give it to"));
        }
        if !(checked.is_empty() || step == STEPS[2] && checked.split_once(" of ").is_some_and(|(n, of)| digits(n) && digits(of))) {
            return refuse("--checked is as \"2 of 4\", and only for a Verification");
        }
        let brief = trim(summary);
        let (rows, seen, long) = (lines(&brief).filter(|l| !trim(l).is_empty()).count(), without_addresses(&brief).chars().count(), brief.chars().count());
        if new.is_empty() && ((1..40).contains(&long) || brief.is_empty() && all.is_empty()) {
            return refuse("--summary is missing or too short: whoever reads only that can answer. A short card may have a text in its place");
        }
        if rows > 20 || seen > 1900 {
            return Err(format!("the summary has {rows} lines and {seen} letters. It has at most 20 and 1,900, so that whoever reads only that can answer"));
        }
        if !holds.is_empty() && !self.stands_still(holds)? {
            return Err(format!("{holds} does not wait: by ph it works or is done. Leave --holds out"));
        }
        let part = |name: &str, file: &str| object([("name", text(name)), ("file", text(file))]);
        let mut parts = Vec::new();
        if !brief.is_empty() {
            parts.push(part("Summary", &format!("{id}.summary.md")));
        }
        if !all.is_empty() {
            parts.push(part(if brief.is_empty() { "Summary" } else { "The question" }, &format!("{id}.md")));
        }
        for named in files {
            let (name, path) = named.split_once('=').unwrap_or((named, ""));
            if name.is_empty() || !is_file(path) {
                return Err(format!("--file takes NAME=/WHOLE/PATH of a file that is there, and not {named}"));
            }
            if !PICTURES.iter().any(|p| path.to_lowercase().ends_with(p)) && strict(Path::new(path)).is_err() {
                return Err(format!("--file {path} is no text and no picture that the floor shows ({}). Give a page of Markdown with a link to it", PICTURES.map(|p| &p[1..]).join(", ")));
            }
            parts.push(part(name, path));
        }
        if !new.is_empty() {
            parts = vec![part("What is new", new)];
        }
        let at = self.place_for(&a, id, &was)?;
        if is_there && self.file(id, ".answer")?.exists() {
            self.asked_anew(id, !new.is_empty())?;
        }
        if new.is_empty() {
            for (end, words) in [(".summary.md", brief.as_str()), (".md", all)] {
                if !words.is_empty() {
                    self.put(&self.dir.join(format!("{id}{end}")), &format!("{words}\n"))?;
                }
            }
        }
        let was_of = |k: &str| or_nothing(was.get(k));
        let pane = [holds, go, a.one("--from")].into_iter().find(|p| !p.is_empty()).map_or_else(|| was_of("pane"), String::from);
        self.dump(&f, &object([
            ("id", text(id)), ("short", text(was_of("short"))), ("project", text(project)), ("title", text(title)), ("asked", J::Num(now())),
            ("holds", J::Bool(!holds.is_empty() || blocks)), ("go", text(go)), ("stays", J::Bool(!go.is_empty() && holds.is_empty())), ("enter", text(enter)), ("enter_no", text(enter_no)),
            ("pane", text(pane)), ("state", text("open")), ("kind", text(kind)), ("step", text(step)), ("checked", text(checked)), ("score", score), ("work", text(its.join(" "))),
            ("gives", text(gives)), ("ways", text(trim(ways))), ("ends", text(trim(ends_at))), ("guess", minutes), ("parts", J::Arr(parts)), ("yes", text(yes)), ("no", text(no)),
            ("asks", J::Arr(asks.iter().map(text).collect())),
        ]))?;
        self.shorts()?;
        let n = match at {
            Some(n) => self.stand(id, n)?,
            None => self.order(None)?.iter().position(|i| i == id).map_or(0, |n| n + 1),
        };
        Ok(format!("{} {id} is on the Phactory Floor, at place {n}{}\n", say(self.reread(&f)?.get("short")), if is_there { ", opened again" } else { "" }))
    }
    /// A card that is asked anew wants its own yes. The comments that were sent stay, but not under a page that says only what is new.
    fn asked_anew(&self, id: &str, only_new: bool) -> Out<()> {
        let mut old = self.load(id)?.0.get("answer").clone();
        let past: Vec<J> = answers(&old).into_iter().filter(|x| is_sent(x)).cloned().collect();
        if is_sent(old.get("yes")) {
            old.set("yes", J::Null);
        }
        add_to(&mut old, "past", past);
        old.set("each", J::Arr(Vec::new()));
        for k in if only_new { &["comments", "whole"][..] } else { &[] } {
            let (sent, left): (Vec<J>, Vec<J>) = list(&old, k).into_iter().partition(is_sent);
            add_to(&mut old, "before", sent);
            old.set(k, J::Arr(left));
        }
        self.dump(&self.file(id, ".answer")?, &old)
    }
    /// The place that a card is to have, or none if it keeps its own. A new one has to say it: nothing stands somewhere by its age.
    fn place_for(&self, a: &Args, id: &str, was: &J) -> Out<Option<usize>> {
        let here: Vec<String> = self.order(None)?.into_iter().filter(|i| i != id).collect();
        let (before, after, n) = (a.one("--before"), a.one("--after"), a.int("--place").unwrap_or(0));
        match usize::from(!before.is_empty()) + usize::from(!after.is_empty()) + usize::from(n != 0) {
            0 if was.get("state").str() == "open" => return Ok(None),
            0 if here.is_empty() => return Ok(Some(1)),
            1 => {}
            _ => return Err("one of the arguments --before --after --place is required".into()),
        }
        if n != 0 {
            return usize::try_from(n).map(Some).map_err(|_| "a place is 1 or more".into());
        }
        let by = self.whole(or(before, after))?;
        let at = here.iter().position(|i| *i == by).ok_or_else(|| format!("{by} is not open"))?;
        Ok(Some(at + if before.is_empty() { 2 } else { 1 }))
    }
    /// At this place in the one order, and the others close up. Behind the last one if there are not so many. A card with a piece goes to the place of that.
    pub(super) fn stand(&self, id: &str, n: usize) -> Out<usize> {
        let mut here: Vec<String> = self.order(None)?.into_iter().filter(|i| i != id).collect();
        here.insert((n - 1).min(here.len()), id.into());
        self.put(&self.dir.join(".order"), &here.iter().map(|i| format!("{i}\n")).collect::<String>())?;
        Ok(self.order(None)?.iter().position(|i| i == id).map_or(0, |n| n + 1))
    }
}

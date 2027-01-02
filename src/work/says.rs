// What sessions, the phantom and the Floor say to a piece of work, and the pages that ph work shows of it.
use super::*;

/// Stands on the page of a piece whose yes ph cannot confirm.
const UNSURE: &str = "ph does not confirm this yes";

/// A piece that is to be made.
#[derive(Default)]
struct New {
    title: String,
    project: String,
    yes: String,
    source: String,
    ends: String,
    begins: String,
    /// What other lines of the same file call it.
    name: String,
    guess: i64,
    steps: String,
    pieces: Vec<String>,
    after: String,
    found_in: String,
}
impl New {
    fn parse(v: &[String]) -> Out<New> {
        let known = [
            ("--title", 1, false), ("--project", 1, false), ("--yes", 1, false), ("--source", 1, false), ("--ends", 1, false), ("--begins", 1, false), ("--as", 1, false), ("--guess", 1, true),
            ("--steps", 1, false), ("--piece", 1, false), ("--after", 1, false), ("--found-in", 1, false),
        ];
        let a = args(v, &known, &[]).map_err(|why| format!("{why}. Words with a blank in them go in quotes, as --source \"card dd5\""))?;
        let one = |k: &str| a.one(k).to_string();
        Ok(New {
            title: one("--title"),
            project: one("--project"),
            yes: one("--yes"),
            source: one("--source"),
            ends: one("--ends"),
            begins: one("--begins"),
            name: one("--as"),
            guess: a.int("--guess").unwrap_or(0),
            steps: if a.has("--steps") { one("--steps") } else { "RAV".into() },
            pieces: a.all("--piece").to_vec(),
            after: one("--after"),
            found_in: one("--found-in"),
        })
    }
}

/// What was said to the questions of 1 piece: each, and whether it is a no. Nothing where a card says it to all.
type Own = Option<Vec<(String, bool)>>;

/// An answer on a card that they typed: when it went out, its ID and its text.
struct Typed {
    at: f64,
    id: String,
    text: String,
}

/// The words of a line as a shell takes them, or why it cannot.
fn shell_words(l: &str) -> Out<Vec<String>> {
    let (mut out, mut word, mut all) = (Vec::new(), None::<String>, l.chars());
    let no_sign = || "No escaped character".to_string();
    while let Some(c) = all.next() {
        match c {
            ' ' | '\t' | '\r' | '\n' => out.extend(word.take()),
            '\'' | '"' => {
                let w = word.get_or_insert_default();
                loop {
                    match all.next().ok_or("No closing quotation")? {
                        q if q == c => break,
                        '\\' if c == '"' => {
                            let next = all.next().ok_or_else(no_sign)?;
                            if !matches!(next, '"' | '\\') {
                                w.push('\\');
                            }
                            w.push(next);
                        }
                        x => w.push(x),
                    }
                }
            }
            '\\' => word.get_or_insert_default().push(all.next().ok_or_else(no_sign)?),
            c => word.get_or_insert_default().push(c),
        }
    }
    out.extend(word);
    Ok(out)
}
/// An ok in their own words.
fn is_ok(s: &str) -> bool {
    let s = s.to_lowercase();
    ["yes", "yep", "yp", "yeah", "ok", "okay", "approve", "approved", "agree", "agreed", "lgtm", "do it", "go ahead", "look good", "looks good", "sounds good", "let's do", "lets do", "let's go", "lets go"].iter().any(|w| stands(&s, w))
}
/// Whether a Yes begins a line, also where the line breaks were written as \n.
fn has_yes(s: &str) -> bool {
    let begins = |at: usize| s[at..].trim_start_matches(space).strip_prefix("Yes").is_some_and(is_over);
    ["\\n", "\n"].iter().any(|n| s.match_indices(n).any(|(i, _)| begins(i + n.len())))
}
/// The sources that a report names in brackets.
fn sources_in(r: &str) -> Vec<&str> {
    let one = |(i, _): (usize, &str)| {
        let s = r[i + 1..].split_once(')')?.0;
        ["ledger ", "card ", "log ", "note "].iter().any(|k| s.starts_with(k)).then_some(s)
    };
    r.match_indices('(').filter_map(one).collect()
}
/// What the card asks: each of its questions, or nothing if it asks 1 thing.
fn asks(c: &J) -> Vec<String> {
    c.get("asks").arr().iter().map(say).collect()
}
/// The answers that count: 1 for each question, or the one to all of it.
fn given<'a>(c: &J, a: &'a J) -> Vec<&'a J> {
    let n = c.get("asks").arr().len();
    if n == 0 { vec![a.get("yes")] } else { a.get("each").arr().iter().take(n).collect() }
}

impl Work {
    /// Gives whether all is well, which only check says no to.
    pub fn command(&self, words: &[String]) -> Out<bool> {
        let v: Vec<&str> = words.iter().map(String::as_str).collect();
        let wrong = || Err(format!("that is not how it goes. ph work help tells: {}", cut(&words.iter().map(|w| quoted(w)).collect::<Vec<_>>().join(" "), 80)));
        match v[..] {
            [] | ["ls", ..] => self.show(v.contains(&"--json")),
            ["help" | "--help" | "-h", ..] => line(include_str!("work.txt")),
            ["check", ..] => return self.check(v.contains(&"--all")),
            // The Floor calls it, and all it does is written on the card and in its answer.
            ["card", short] => {
                self.alone()?;
                self.by_card(short)?;
            }
            ["add" | "first" | "give" | "approved" | "end" | "drop" | "skip" | "import" | "yes", ..] => {
                if self.me != "phantom" {
                    return Err("only the phantom adds, orders, hands out and ends work. Report with: ph work ID going \"COMMENT\"".into());
                }
                self.alone()?;
                match v[..] {
                    ["add", ..] => self.add(&words[1..])?,
                    ["first", id] => {
                        let mut w = self.load(id)?;
                        w.set("order", (self.all_work().iter().map(Piece::order).min().unwrap_or(0) - 1).to_string());
                        self.save(&w)?;
                    }
                    ["give", id, pane] => self.give(id, pane, "")?,
                    ["give", id, pane, comment] => self.give(id, pane, comment)?,
                    ["approved", id, step, ref more @ ..] => self.approved(id, step, more)?,
                    ["end", id, ref more @ ..] if more.len() < 3 => self.end(id, more.first().unwrap_or(&""), more.get(1).unwrap_or(&""))?,
                    ["drop", id] => self.drop_it(id, "")?,
                    ["drop", id, why] => self.drop_it(id, why)?,
                    ["skip", src] => self.skip(src, "")?,
                    ["skip", src, why] => self.skip(src, why)?,
                    ["import", file] => self.bring(file)?,
                    ["yes", id, ref more @ ..] => self.reword(id, more)?,
                    _ => return wrong(),
                }
            }
            [id] => self.show_page(id)?,
            [id, word, ref more @ ..] => {
                self.alone()?;
                self.hear(id, word, more)?;
            }
        }
        Ok(true)
    }
    fn report(&self, w: &mut Piece, word: &str, text: &str) {
        w.reports.push(format!("{} {word}: {}", self.stamp(), one_line(text)));
    }
    /// Says so on the page if ph cannot confirm this yes.
    fn note_unsure(&self, w: &mut Piece, src: &str) {
        if self.unsure(src) {
            self.report(w, "note", &format!("{UNSURE} ({src})"));
        }
    }

    // ---- to make one

    /// A new piece, looked at and not written yet. BEFORE are those that will be written with it, and NAMES what their lines call them.
    fn made(&self, a: &New, before: &[Piece], names: &HashMap<String, String>) -> Out<Piece> {
        let needs = [
            ("yes", &a.yes, "the words of the host user, without which nothing is accepted"), ("source", &a.source, "where these words can be looked up"), ("title", &a.title, "what it is"),
            ("project", &a.project, "which project"), ("ends", &a.ends, "where it ends"),
        ];
        if let Some((k, _, what)) = needs.iter().find(|n| n.1.is_empty()) {
            return Err(format!("--{k} is missing: {what}"));
        }
        if let Some(why) = self.unfounded(&a.yes, &a.source)? {
            return Err(why);
        }
        let (source, said) = (self.dated(&a.source)?, a.steps.to_uppercase());
        let steps: Vec<&str> = STEPS.iter().map(|s| s.0).filter(|s| said.contains(s)).collect();
        if !steps.contains(&"V") {
            return Err("--steps is RAV, or fewer of them, and V is always there".into());
        }
        let named = |id: &String| names.get(id).unwrap_or(id).clone();
        let (after, found_in) = (named(&a.after), named(&a.found_in));
        let old = self.all_work();
        for id in [&after, &found_in] {
            if !id.is_empty() && !before.iter().any(|w| w.id() == id) {
                self.load(id)?;
            }
        }
        for w in old.iter().chain(before) {
            if flat(w.get("title")) == flat(&a.title) && self.dated(w.get("source"))? == source {
                return Err(format!("{} has this title and this source already", w.id()));
            }
        }
        let begins = a.begins.chars().next().map_or(steps[0].to_string(), |c| c.to_uppercase().collect());
        let at = steps.iter().position(|s| *s == begins).ok_or_else(|| format!("--begins is one of its steps, {}", steps.join(" ")))?;
        let mut taken = Store::at(&self.board).taken();
        taken.extend(before.iter().map(|w| w.id().to_string()));
        let id = store::a_new_one(&mut taken);
        if id.is_empty() {
            return Err("no ID is left".into());
        }
        let mut w = Piece { state: "next", pieces: a.pieces.iter().map(|p| (false, one_line(p), String::new())).collect(), ..Piece::default() };
        for (k, v) in [("title", &a.title), ("project", &a.project), ("ends", &a.ends), ("yes", &a.yes), ("source", &source), ("after", &after), ("found in", &found_in), ("id", &id)] {
            w.set(k, v.as_str());
        }
        w.set("steps", steps.join(" "));
        w.set("yes at", self.said_at(&source)?);
        w.set("guess", if a.guess == 0 { String::new() } else { a.guess.to_string() });
        w.set("order", (old.iter().chain(before).map(Piece::order).max().unwrap_or(0) + 1).to_string());
        for s in &steps[..at] {
            self.report(&mut w, &format!("{} approved", step(s).unwrap_or("")), &format!("{} ({source})", a.yes));
        }
        self.note_unsure(&mut w, &source);
        Ok(w)
    }
    fn add(&self, v: &[String]) -> Out<()> {
        if v.iter().any(|w| w == "-h" || w == "--help") {
            line(include_str!("work.txt"));
            return Ok(());
        }
        let w = self.made(&New::parse(v)?, &[], &HashMap::new())?;
        self.save(&w)?;
        line(format!("{} is accepted: {}", w.id(), w.get("title")));
        Ok(())
    }
    /// Many at once. Every line is looked at first, and then all are written or none.
    fn bring(&self, file: &str) -> Out<()> {
        let all = strict(&home(file)).map_err(|e| format!("{file}: {e}"))?;
        let (mut new, mut bad): (Vec<Piece>, Vec<String>) = (Vec::new(), Vec::new());
        let (mut names, mut skips): (HashMap<String, String>, Vec<(String, String)>) = (HashMap::new(), Vec::new());
        for (n, l) in (1..).zip(all.split('\n')).filter(|l| !matches!(l.1.trim_matches(space).chars().next(), None | Some('#'))) {
            let v = match shell_words(l) {
                Ok(v) => v,
                Err(e) => {
                    bad.push(format!("line {n}: {e}, so a quote is missing"));
                    continue;
                }
            };
            let mut take = || match &v[..] {
                [add, more @ ..] if add == "add" => {
                    let a = New::parse(more)?;
                    let mut w = self.made(&a, &new, &names)?;
                    if names.contains_key(&a.name) {
                        return Err(format!("--as {} is there twice", a.name));
                    }
                    if !a.name.is_empty() {
                        names.insert(a.name, w.id().into());
                    }
                    // When it began was not seen, so its time says nothing.
                    w.set("imported", "yes");
                    new.push(w);
                    Ok(())
                }
                [skip, src, why] if skip == "skip" => {
                    skips.push((self.dated(src)?, why.clone()));
                    self.source(src)?.map_or(Ok(()), Err)
                }
                _ => Err("a line is: add ..., or skip \"SOURCE\" \"WHY\"".into()),
            };
            if let Err(e) = take() {
                bad.push(format!("line {n}: {e}"));
            }
        }
        if !bad.is_empty() {
            line(bad.join("\n"));
            return Err(format!("{} of {} lines are not right, so nothing is written", bad.len(), new.len() + bad.len() + skips.len()));
        }
        let write = || new.iter().try_for_each(|w| self.save(w)).and_then(|()| skips.iter().try_for_each(|(src, why)| self.skip(src, why)));
        if let Err(e) = write() {
            // Their IDs are new, so no page of before is among them.
            new.iter().for_each(|w| drop(fs::remove_file(self.page_of(w.id()))));
            return Err(format!("{e}, so nothing is written"));
        }
        line(new.iter().map(|w| format!("{} {}", w.id(), w.get("title"))).collect::<Vec<_>>().join("\n"));
        line(format!("{} pieces and {} yeses that need none are written", new.len(), skips.len()));
        Ok(())
    }
    /// MORE is the words and then their source.
    fn reword(&self, id: &str, more: &[&str]) -> Out<()> {
        let mut w = self.load(id)?;
        let (words, src) = more.split_first().map_or(("", String::new()), |(w, s)| (*w, s.join(" ")));
        if words.is_empty() || src.is_empty() {
            return Err("it needs THE WORDS and their SOURCE".into());
        }
        if let Some(why) = self.unfounded(words, &src)? {
            return Err(why);
        }
        let src = self.dated(&src)?;
        let was = format!("now {words} ({src}), and was {} ({})", w.get("yes"), w.get("source"));
        self.report(&mut w, "the yes is", &was);
        w.set("yes", words);
        w.set("source", src.as_str());
        w.set("yes at", self.said_at(&src)?);
        self.note_unsure(&mut w, &src);
        self.save(&w)?;
        line(format!("{id}: {words} ({src})"));
        Ok(())
    }
    fn skip(&self, src: &str, why: &str) -> Out<()> {
        if let Some(bad) = self.source(src)? {
            return Err(bad);
        }
        if why.is_empty() {
            return Err("WHY does that yes need no piece?".into());
        }
        let p = self.work.join("skipped.txt");
        let l = format!("{}: {}\n", self.dated(src)?, one_line(why));
        fs::OpenOptions::new().append(true).create(true).open(&p).and_then(|mut f| f.write_all(l.as_bytes())).map_err(disk(&p))
    }

    // ---- to hand it out

    fn give(&self, id: &str, pane: &str, comment: &str) -> Out<()> {
        let mut w = self.load(id)?;
        if self.sessions().is_none() {
            return Err("ph does not say which sessions there are".into());
        }
        if !w.is_open() {
            return Err(format!("{id} is {}", w.state));
        }
        if self.session(pane).is_none() {
            return Err(format!("there is no session {pane}"));
        }
        w.set("session", pane);
        w.state = "going";
        if w.get("started").is_empty() {
            w.set("started", self.stamp());
        }
        self.report(&mut w, "given", &format!("to {pane}"));
        self.save(&w)?;
        let (title, src) = (w.get("title"), w.get("source"));
        let unsafe_yes = if w.reports.iter().any(|l| l.ends_with(&format!("{UNSURE} ({src})"))) { format!(" {UNSURE} ({src}), so ask the phantom before you do what can't be undone.").replacen("ph", "Ph", 1) } else { String::new() };
        let stop = if title.ends_with(['.', '?', '!']) { "" } else { "." };
        self.tell(&["tell", pane, &format!("From the phantom, a piece of work for you, {id}: {title}{stop}{comment}{unsafe_yes} It ends when: {}. Its page: {} , and ph work {id} prints it with its cards and their answers. Once you have a branch, say it once, in its folder: ph work {id} branch. Report with: ph work {id} going, review, question, stuck or done, and your words behind it; ph work {id} piece \"WHAT: ITS CHECK\" for what you build, and ph work {id} checked N \"PROOF\" once a piece has passed its check against the real thing.", w.get("ends"), self.page_of(id).display())], false)?;
        line(format!("{id} is with {pane}"));
        Ok(())
    }
    /// The messages of this card that the host user typed. ph says it, at this moment and out of its memory: the answer file is only what it is asked for.
    fn typed(a: &J) -> Vec<Typed> {
        let its = a.get("told").arr().iter().filter(|t| is_sent(t) && t.get("id").full());
        its.map(|t| Typed { at: number(t.get("sent")), id: say(t.get("id")), text: or_nothing(t.get("text")) }).filter(|t| store::whose(&t.id, &t.text) == "typed").collect()
    }
    /// Whether they typed each of these answers to the card as it stands now. The end of the ID says to what it was (allows in src/board.rs).
    fn allowed(&self, c: &J, its: &[&J], typed: &[Typed]) -> bool {
        let (id, asked) = (say(c.get("id")), format!("{}", (number(c.get("asked")) * 1000.0) as i64));
        let Ok(now) = Store::at(&self.board).asked_as(&id) else { return false };
        its.iter().enumerate().all(|(n, x)| {
            let Some(t) = typed.iter().rfind(|t| is_sent(x) && t.at == number(x.get("sent"))) else { return false };
            // 2 cards that say the same have the same fingerprint.
            let of_it = t.text.split('\n').next().is_some_and(|l| l.ends_with(&format!(", entry {id}), the owner says:")));
            let [pane, sign, at, keys] = t.id.split('.').collect::<Vec<_>>()[..] else { return false };
            let is_shaped = !pane.is_empty() && sign.len() == 16 && is_hex(sign) && digits(at) && keys.bytes().all(|b| matches!(b, b'y' | b'n' | b'-'));
            let key = if is_no(x) { b'n' } else { b'y' };
            of_it && is_shaped && sign == now && at.parse::<i64>().is_ok_and(|at| at.to_string() == asked) && keys.len() == c.get("asks").arr().len().max(1) && keys.as_bytes().get(n) == Some(&key)
        })
    }
    /// Whether ph can't confirm a yes that is taken from a card. The page says so then.
    fn unsure(&self, src: &str) -> bool {
        let Some(c) = self.cards().into_iter().find(|c| src == format!("card {}", say(c.get("short")))) else { return false };
        let a = self.answer(&c).unwrap_or(J::Null);
        let its = given(&c, &a);
        !(its.iter().any(|x| x.full() && !is_no(x)) && self.allowed(&c, &its, &Self::typed(&a)))
    }
    /// The yes that was sent on a card: a new piece for the session that the card names, or the next step of the piece it is about.
    pub fn by_card(&self, short: &str) -> Out<()> {
        let c = self.card(short).ok_or_else(|| format!("there is no card {short}"))?;
        let Some(a) = self.answer(&c) else {
            return Err(format!("the answer on card {short} cannot be read, so no piece is made and nobody has the yes. Put {} right by hand, and then: ph work card {short}", self.answer_file(&c).display()));
        };
        let (asks, each, title) = (asks(&c), given(&c, &a), or_nothing(c.get("title")));
        // It goes on once each has its answer, and no answer is no no.
        if each.len() < asks.len().max(1) || !each.iter().all(|x| is_sent(x)) {
            return Ok(());
        }
        let yes0: Vec<String> = if asks.is_empty() {
            let words = or_nothing(c.get(if c.get("yes").full() { "yes" } else { "enter" }));
            if is_no(each[0]) { Vec::new() } else { vec![words] }
        } else {
            asks.iter().zip(&each).filter(|(_, x)| !is_no(x)).map(|p| p.0.clone()).collect()
        };
        let work = or_nothing(c.get("work"));
        let its: Vec<&str> = split(&work).collect();
        if yes0.is_empty() && its.is_empty() {
            return Ok(());
        }
        // With a piece for each question, each hears only what was said to its own. OWN is then the questions, and whether it is a no.
        let mut alone: Vec<(&str, Own)> = Vec::new();
        for id in &its {
            if !alone.iter().any(|o| o.0 == *id) {
                let own = || its.iter().zip(asks.iter().zip(&each)).filter(|p| p.0 == id).map(|(_, (n, x))| (n.clone(), is_no(x))).collect();
                alone.push((id, (its.len() > 1 && its.len() == asks.len()).then(own)));
            }
        }
        if yes0.is_empty() && alone.iter().all(|o| o.1.is_none()) {
            let no = or_nothing(c.get("no"));
            alone = vec![(its[0], Some(vec![(or(&no, &title).into(), true)]))];
        }
        let again = format!("board back {short} puts it up again, and they press once more");
        if store::older(&a, &Store::at(&self.board).asked_as(&say(c.get("id")))?).is_some() {
            line(format!("nothing began by the answer on card {short}: it was to an older text of it. {again}"));
            return Ok(());
        }
        let typed = Self::typed(&a);
        if !self.allowed(&c, &each, &typed) {
            line(format!("nothing began by the answer on card {short}: ph does not confirm that the host user gave it to the card as it is now. {again}"));
            return Ok(());
        }
        let one_blank = |s: &str| split(s).collect::<Vec<_>>().join(" ");
        let beside: Vec<&J> = ["comments", "whole"].iter().flat_map(|k| a.get(k).arr()).filter(|x| is_sent(x) && number(x.get("sent")) >= number(c.get("asked"))).collect();
        let is_theirs = |x: &&J| {
            let text = typed.iter().rfind(|t| t.at == number(x.get("sent"))).map_or("", |t| &t.text);
            one_blank(text).contains(&one_blank(x.get("text").str()))
        };
        let sure = beside.iter().all(is_theirs);
        let said: Vec<String> = beside.iter().map(|x| x.get("text").str().to_string()).collect();
        let (written, src) = (one_line(&said.join(" / ")), format!("card {short}"));
        let comment = if said.is_empty() { String::new() } else { format!(" The host user wrote beside the yes: \"{written}\". If the comment changes what is to be done, ask the phantom before you begin.") };
        // Words that ph does not confirm go to nobody before the phantom has looked.
        let waits = !said.is_empty() && (c.get("kind").str() == "permission" || !sure);
        // What git keeps on this machine stays there, and the page of the piece may go further.
        let quiet = store::kept_here(std::slice::from_ref(&c), &self.board, Some(&self.work)).contains(&say(c.get("id")));
        let held = |id: &str, pane: &str| line(format!("it waits for you, since a comment stands beside the yes: \"{written}\". Then: ph work give {id} {}", or(pane, "PANE")));
        let nobody = |pane: &str| line(format!("no session has it: {} is not there", or(pane, "none")));
        let mut tell: Vec<(String, String)> = Vec::new();
        for (id, own) in alone {
            let mut w = match self.read(id, &self.page_of(id)) {
                Ok(w) => w,
                Err(e) => {
                    line(format!("the page of {id} cannot be read: {e}. The yes stands on card {short} and nobody else was told of it: put {} right by hand, and tell its session", self.page_of(id).display()));
                    continue;
                }
            };
            if !w.is_open() {
                line(format!("{id} is {}, and the yes changes nothing there", w.state));
                continue;
            }
            let of = |no: bool| own.iter().flatten().filter(|o| o.1 == no).map(|o| o.0.clone()).collect::<Vec<_>>();
            let (yes, off) = (if own.is_some() { of(false) } else { yes0.clone() }, of(true));
            let (all, no) = ([&yes[..], &said].concat().join(" ... "), [&off[..], &said].concat().join(" ... "));
            if yes.is_empty() {
                self.report(&mut w, "answered", &if quiet { format!("no ({src})") } else { format!("no: {no} ({src})") });
                self.save(&w)?;
                line(format!("{id} has a no{}", if w.get("session").is_empty() { format!(". If it's off: ph work end {id} \"no: {src}\" phantom") } else { String::new() }));
                continue;
            }
            let words = match (quiet, off.is_empty()) {
                (true, true) => "yes".into(),
                (true, false) => "yes and no".into(),
                (false, true) => all.clone(),
                (false, false) => format!("{} ... no: {no}", yes.join(" ... ")),
            };
            self.report(&mut w, "answered", &format!("{words} ({src})"));
            if w.get("yes").is_empty() {
                // The head of the page has only what they said yes to.
                w.set("yes", if quiet { "yes".into() } else { all });
                w.set("source", src.as_str());
                w.set("yes at", self.said_at(&src)?);
            }
            self.save(&w)?;
            line(format!("{id} has the answer"));
            let pane = w.get("session");
            if waits {
                held(id, pane);
                continue;
            }
            if self.session(pane).is_none() {
                nobody(pane);
                continue;
            }
            let stop = if yes.last().is_some_and(|y| y.ends_with('.')) { "" } else { "." };
            let off = if off.is_empty() { String::new() } else { format!(" They said no to: {}", one_line(&off.join(" "))) };
            let others = if !comment.is_empty() && its.len() > 1 { " The card asked about other pieces too, and the comment may be about those." } else { "" };
            tell.push((pane.into(), format!("From the phantom, the host user said yes on card {short} to your piece {id}, {}: {}{stop}{off}{comment}{others} It stands at {} now, and ph work {id} prints its page and its cards.", w.get("title"), yes.join(" and "), self.step_of(&w, &self.cards()))));
        }
        // After all writing, since the first word to ph lets others write.
        for (pane, text) in &tell {
            self.tell(&["tell", pane, text], false)?;
            line(format!("{pane} was told"));
        }
        if !its.is_empty() {
            return Ok(());
        }
        let pane = or_nothing(c.get("gives"));
        if quiet && self.has_order() {
            line(format!("no piece is made, since git keeps the card on this machine and a new page would not stay here. Make it with ph work add \"TITLE\" TAG --here, and then: ph work give ID {pane}"));
            return Ok(());
        }
        let (begins, steps) = match c.get("step").str() {
            "Research" => ("A", "RAV"),
            "ADRs" => ("V", "RAV"),
            _ => ("V", "V"),
        };
        let new = New { title, project: or_nothing(c.get("project")), yes: [yes0, said].concat().join(" ... "), source: src, ends: or_nothing(c.get("ends")), begins: begins.into(), steps: steps.into(), ..New::default() };
        let w = self.made(&new, &[], &HashMap::new())?;
        self.save(&w)?;
        order::takes_its_line(&self.work);
        line(format!("{} is made", w.id()));
        if waits {
            held(w.id(), &pane);
        } else if self.session(&pane).is_none() {
            nobody(&pane);
        } else {
            self.give(w.id(), &pane, &comment)?;
        }
        Ok(())
    }
    /// A yes to a step that was not on a card. MORE is its words and then their source.
    fn approved(&self, id: &str, name: &str, more: &[&str]) -> Out<()> {
        let mut w = self.load(id)?;
        let full = name.chars().next().and_then(|c| step(&c.to_uppercase().to_string())).filter(|f| w.steps().contains(f)).ok_or_else(|| format!("{id} has the steps {}", w.get("steps")))?;
        let (words, src) = more.split_first().map_or(("", String::new()), |(w, s)| (*w, s.join(" ")));
        if words.is_empty() || src.is_empty() {
            return Err("a yes to a step needs its words and their source".into());
        }
        if let Some(why) = self.unfounded(words, &src)? {
            return Err(why);
        }
        self.report(&mut w, &format!("{full} approved"), &format!("{words} ({})", self.dated(&src)?));
        self.note_unsure(&mut w, &src);
        self.save(&w)?;
        line(format!("{id}: {}", self.step_of(&w, &self.cards())));
        Ok(())
    }

    // ---- to end it

    /// The cards of a piece that has ended go from in progress by themselves, so what stands there is what goes on.
    fn leave(&self, w: &Piece, why: &str) {
        let is_of = |c: &J, x: &Piece| is_named(c, x) || x.get("source") == format!("card {}", say(c.get("short")));
        for c in self.cards().iter().filter(|c| c.get("state").str() == "progress" && is_of(c, w)) {
            if self.all_work().iter().any(|x| x.id() != w.id() && x.is_open() && is_of(c, x)) {
                continue;
            }
            let (short, id, work) = (say(c.get("short")), say(c.get("id")), or_nothing(c.get("work")));
            let unread: Vec<String> = self.unread.borrow().keys().cloned().collect();
            let may_need = unread.iter().find(|i| split(&work).any(|x| x == *i) || self.says_unread(i, &[if c.get("short").full() { &short } else { &id }]));
            let a = self.answer(c);
            let is_open = |a: &J| answers(a).into_iter().chain(["comments", "whole"].iter().flat_map(|k| a.get(k).arr())).any(|x| x.full() && !is_sent(x));
            line(format!("card {short} {}", match a {
                _ if may_need.is_some() => format!("stays: {} may need it, and its page cannot be read", may_need.map_or("", String::as_str)),
                None => "stays: its answer cannot be read".into(),
                Some(a) if is_open(&a) => "stays: something is written or picked on it and not sent".into(),
                Some(_) => store::end(&self.board, &short, &one_line(why)).map_or_else(|e| format!("stays: floor: refused, {e}"), |_| "has gone too".into()),
            }));
        }
    }
    fn end(&self, id: &str, what: &str, who: &str) -> Out<()> {
        let mut w = self.load(id)?;
        let (n, all) = (w.passed(), w.pieces.len());
        let passed = format!("{n} of {all} pieces have passed their check");
        // Where its parts were with several sessions and all passed, nobody has it as a whole.
        if !w.is_open() || w.state == "next" && (all == 0 || n < all) && self.built(&w).0 != "merged" {
            return Err(format!("{id} is {}{}", w.state, if all > 0 { format!(", and {passed}") } else { String::new() }));
        }
        if what.is_empty() || who.is_empty() {
            return Err("an end needs its PROOF, and WHO has looked at it".into());
        }
        let bad = match proof(what)? {
            None => self.not_in_use(what)?,
            bad => bad,
        };
        if let Some(bad) = bad {
            return Err(bad);
        }
        if who == w.get("session") {
            return Err(format!("{who} did it, so somebody else has to look at the proof"));
        }
        if n < all {
            return Err(passed);
        }
        let mut times = String::new();
        if w.get("imported").is_empty() && !w.get("started").is_empty() {
            let (work, rest) = self.took(&w);
            times = format!(": {work} min of work, {rest} min of rest");
            w.set("took", work.to_string());
            w.set("rest", rest.to_string());
        } else {
            w.set("took", "");
            w.set("rest", "");
        }
        w.set("ended", self.stamp());
        w.set("proof", what);
        w.set("seen by", who);
        self.report(&mut w, "ended", what);
        self.save(&w)?;
        line(format!("{id} is done{times}"));
        self.leave(&w, &format!("over: {what}"));
        Ok(())
    }
    fn drop_it(&self, id: &str, why: &str) -> Out<()> {
        let mut w = self.load(id)?;
        if why.is_empty() {
            return Err("dropping needs a REASON: the SOURCE of a later no, or the ID that replaces it".into());
        }
        if is_short(why) {
            self.load(why)?;
        } else if let Some(bad) = self.source(why)? {
            return Err(bad);
        }
        w.set("ended", self.stamp());
        w.set("replaced by", why);
        self.report(&mut w, "dropped", why);
        self.save(&w)?;
        self.leave(&w, &format!("dropped: {why}"));
        Ok(())
    }

    // ---- what its session reports

    fn hear(&self, id: &str, word: &str, a: &[&str]) -> Out<()> {
        let mut w = self.load(id)?;
        if word == "given" || word != "branch" && word != "cards" && !WORDS.contains(&word) {
            return Err(format!("{word} is no report: branch, going, review, question, stuck, waits, done, piece, checked or failed"));
        }
        if self.me != "phantom" && self.me != w.get("session") {
            return Err(format!("{} has it, and only that session reports on it", or(w.get("session"), "nobody")));
        }
        let mut last = a.last().map_or("", |a| a).to_string();
        match word {
            "branch" => return self.on_branch(w, a),
            "cards" => {
                let there = self.cards();
                if let Some(gone) = a.iter().find(|s| !there.iter().any(|c| c.get("short").str() == **s)) {
                    return Err(format!("there is no card {gone}"));
                }
                if a.is_empty() {
                    return Err("which cards? Their three signs".into());
                }
                let mut its: Vec<String> = Vec::new();
                for s in split(w.get("cards")).chain(a.iter().copied()) {
                    if !its.iter().any(|i| i == s) {
                        its.push(s.into());
                    }
                }
                w.set("cards", its.join(" "));
                self.report(&mut w, "cards", &a.join(" "));
                return self.save(&w);
            }
            "checked" | "failed" => {
                let n = a.first().filter(|n| digits(n)).and_then(|n| n.parse::<usize>().ok()).unwrap_or(0);
                if n < 1 || n > w.pieces.len() {
                    return Err(format!("which piece? {id} has {}", w.pieces.len()));
                }
                let proof = a.get(1).ok_or("a check needs its PROOF, or WHY it fails")?;
                let passed = word == "checked";
                let p = &mut w.pieces[n - 1];
                (p.0, p.2) = (passed, if passed { one_line(proof) } else { String::new() });
                self.report(&mut w, &format!("{word} {n}"), proof);
            }
            _ => {
                if word == "waits" {
                    last = match a {
                        ["run", which] if !which.trim_matches(space).is_empty() => format!("run {}", one_line(which)),
                        [other] if *other != id && self.all_work().iter().any(|x| x.id() == *other && x.is_open()) => other.to_string(),
                        _ => return Err("for what? run \"WHICH\", or the ID of another open piece".into()),
                    };
                }
                let comment = if word == "waits" { &last } else { a.first().copied().unwrap_or("") };
                if comment.trim_matches(space).is_empty() {
                    return Err("a report needs its COMMENT".into());
                }
                if word == "piece" {
                    w.pieces.push((false, one_line(comment), String::new()));
                }
                self.report(&mut w, word, comment);
            }
        }
        self.save(&w)?;
        if self.me == "phantom" {
            return Ok(());
        }
        let says = format!("{id} {}: {}", w.get("title"), one_line(&last));
        if matches!(word, "question" | "stuck") { self.tell(&["needs", &says], false)? } else { self.tell(&["needs", "--done"], true)? }
        // A review and an end are told to the phantom. ph wakes it at once for words such as "ready" and "done", and gives it all others up to 15 minutes later.
        if matches!(word, "review" | "done") {
            self.tell(&["tell", "phantom", &format!("ph work, {}: {says}", if word == "review" { "ready for review" } else { word })], false)?;
        }
        if word == "done" {
            self.tell(&["done", &says], false)?;
        }
        Ok(())
    }
    /// The repository is written down and not the worktree, which goes with the merge.
    fn on_branch(&self, mut w: Piece, a: &[&str]) -> Out<()> {
        let ask = |repo: &str, words: &[&str]| git(&home(repo), words, "").map(|r| r.out.trim_matches(space).to_string());
        let (this, mut out) = (ask(".", &["branch", "--show-current"])?, Vec::new());
        let a = if a.is_empty() { &[".", &this][..] } else { a };
        if !a.len().is_multiple_of(2) || a.iter().any(|x| x.is_empty()) {
            return Err("it is REPO BRANCH, for each of its branches, or nothing in a folder that is on it".into());
        }
        for pair in a.chunks(2) {
            let (repo, name) = (pair[0], pair[1]);
            let top = ask(repo, &["rev-parse", "--path-format=absolute", "--git-common-dir"])?;
            if top.is_empty() {
                return Err(format!("{repo} is no repository"));
            }
            let repo = top.strip_suffix("/.git").unwrap_or(&top);
            let there = self.branches(repo).ok_or_else(|| format!("{repo} has no main"))?;
            if !there.branches.contains_key(name) {
                return Err(format!("there is no branch {name} in {repo}"));
            }
            if matches!(name, "main" | "master") {
                return Err(format!("{name} is what it is merged into, and no branch of its own"));
            }
            out.push(format!("{repo} {name}"));
        }
        let its = out.join(" | ");
        w.set("branch", its.as_str());
        self.report(&mut w, "branch", &its);
        self.save(&w)?;
        line(format!("{} is on {its}", w.id()));
        Ok(())
    }

    // ---- what it shows

    /// What is not known, since these files cannot be read.
    fn broken_lines(&self) -> Vec<String> {
        let what = |n: &str| if n.ends_with(".answer.json") { "what was answered there" } else { "whether a piece waits on it" };
        self.broken.borrow().iter().map(|n| format!("card {n} cannot be read, so {} is unknown", what(n))).collect()
    }
    pub fn show(&self, as_json: bool) {
        let mut rows = self.rows(None, &self.all_work());
        if as_json {
            rows.extend(self.unread_rows());
            if self.has_order() {
                // With the one order of all work the Floor shows that, and the folder of a piece is its tag.
                let list = if_there(&self.work.join("priority.md")).unwrap_or_default();
                let (at, there) = (placed(&list), pages(&self.work));
                let is_over = |r: &J| matches!(r.get("is").str(), "done" | "dropped");
                let mut sorted: Vec<(bool, usize, J)> = Vec::new();
                for mut r in rows {
                    let id = r.get("id").str();
                    let place = at.iter().rposition(|p| p.1 == id).map_or(at.len() + 1, |n| n + 1);
                    let folder = there.get(id).filter(|_| !is_over(&r)).and_then(|p| p.parent()?.file_name()).map(|d| d.to_string_lossy().into_owned());
                    let tag = folder.unwrap_or_else(|| r.get("workstream").str().into());
                    r.set("place", J::Int(place.to_string()));
                    r.set("tag", text(tag));
                    sorted.push((is_over(&r), place, r));
                }
                sorted.sort_by_key(|r| (r.0, r.1));
                rows = sorted.into_iter().map(|r| r.2).collect();
            }
            line(J::Arr(rows).page());
            return;
        }
        let unread: Vec<String> = self.unread.borrow().keys().cloned().collect();
        if !unread.is_empty() {
            line(format!("missing here, since {} cannot be read: {}. ph work check says why", if unread.len() == 1 { "its page" } else { "their pages" }, unread.join(", ")));
        }
        self.broken_lines().iter().for_each(line);
        let count = |p: &str| rows.iter().filter(|r| r.get("is").str() == p).count();
        let lost = rows.iter().filter(|r| r.get("lost").yes()).count();
        let mut counts: Vec<String> = PLACES[..PLACES.len() - 2].iter().filter(|p| count(p) > 0).map(|p| format!("{} {p}", count(p))).collect();
        if lost > 0 {
            counts.push(format!("{lost} that nobody has"));
        }
        line(or(&counts.join(", "), "no work is open"));
        let (mut was, today) = ("", cut(&self.stamp(), 10));
        for r in &rows {
            let of = |k: &str| r.get(k).str();
            if of("is") == "dropped" || of("is") == "done" && !of("ended").starts_with(&today) {
                continue;
            }
            if of("is") != was {
                was = of("is");
                line(format!("\n{was}"));
            }
            let mut steps = split(of("steps")).map(|s| if step(s) == Some(of("step")) { s.into() } else { s.to_lowercase() }).collect::<Vec<_>>().join(" ");
            if of("step") == "unknown" {
                steps += ", step unknown";
            }
            let checked = if of("checked").is_empty() { String::new() } else { format!(", {} checked", of("checked")) };
            let by = if of("by").is_empty() { String::new() } else { format!(" ({})", of("by")) };
            line(format!("  {}  {steps:<6}{checked}  {}: {}{by}  {}", of("id"), of("project"), of("title"), cut(of("last"), 93)));
            if !of("end").is_empty() {
                line(format!("       {}", of("end")));
            }
        }
    }
    /// The file as it is, and then what is looked up: where it stands, and its cards with all that was answered on them.
    fn show_page(&self, id: &str) -> Out<()> {
        let w = self.load(id)?;
        line(strict(&self.page_of(id))?.trim_end_matches(space));
        let (floor, rows) = (self.cards(), self.rows(Some(&[id.to_string()]), &self.all_work()));
        let r = rows.first().ok_or_else(|| format!("there is no work {id}. ph work lists it"))?;
        line(format!("\n## Looked up now\n\n- {}\n- step: {}", r.get("says").str(), r.get("step").str()));
        if r.get("end").full() {
            line(format!("- to end it: {}", r.get("end").str()));
        }
        self.broken_lines().iter().for_each(|l| line(format!("- {l}")));
        let mine = cards_of(&w, &floor);
        line(if mine.is_empty() { "\nIt has no cards." } else { "\n## Its cards\n" });
        for c in mine {
            let (a, asks) = (self.answer(c), asks(c));
            let kind = ["step", "kind"].iter().map(|k| c.get(k)).find(|k| k.full()).map_or("card".into(), say);
            let state = match c.get("state").str() {
                "progress" => "in progress",
                "done" => "over",
                s => s,
            };
            let unknown = if a.is_none() { ": its answer cannot be read" } else { "" };
            line(one_line(&format!("- {} {} ({kind}, {state}, asked {}){unknown}", say(c.get("short")), say(c.get("title")), stamp(number(c.get("asked"))))));
            let a = a.unwrap_or(J::Null);
            let words = ["comments", "whole", "before", "past"].iter().flat_map(|k| a.get(k).arr()).filter(|x| x.get("text").full()).map(|x| (x, say(x.get("text"))));
            let picks = std::iter::once((None, a.get("yes"))).chain(a.get("each").arr().iter().enumerate().map(|(n, x)| (Some(n), x))).chain(a.get("past").arr().iter().map(|x| (None, x)));
            let picks = picks.filter(|p| p.1.get("is").full()).map(|(n, x)| {
                let about = n.and_then(|n| asks.get(n)).map_or(String::new(), |q| format!(": {q}"));
                (x, format!("{}{about}", if is_no(x) { "no" } else { "yes" }))
            });
            let mut said: Vec<(f64, String)> = words.chain(picks).filter(|s| is_sent(s.0)).map(|(x, t)| (number(x.get("sent")), t)).collect();
            said.sort_by(|a, b| a.0.total_cmp(&b.0));
            said.iter().for_each(|(t, s)| line(format!("  - {} {}", stamp(*t), one_line(s))));
        }
        Ok(())
    }

    /// Whether each source has its words and each proof is there, and whatever else is not as it should be. ALL also lists the sentences that are only perhaps a yes.
    fn check(&self, all: bool) -> Out<bool> {
        let (work, mut bad) = (self.all_work(), Vec::new());
        let skipped = if_there(&self.work.join("skipped.txt"))?;
        let mut known: HashSet<String> = HashSet::new();
        for w in &work {
            for s in std::iter::once(w.get("source")).chain(w.reports.iter().flat_map(|r| sources_in(r))) {
                known.insert(self.dated(s)?);
            }
        }
        let unread = self.unread.borrow().clone();
        bad.extend(unread.iter().map(|(id, why)| format!("{id}: its page cannot be read: {why}. Put {} right by hand", self.page_of(id).display())));
        for w in &work {
            if !w.get("yes").is_empty() && let Some(why) = self.unfounded(w.get("yes"), w.get("source"))? {
                bad.push(format!("{}: {why}", w.id()));
            }
            let is_no = w.get("proof").strip_prefix("no: ").is_some_and(|r| !r.trim_matches(space).is_empty());
            if w.state == "done" && !is_no && let Some(why) = proof(w.get("proof"))? {
                bad.push(format!("{}: {why}", w.id()));
            }
        }
        let first_day = cut(work.iter().map(|w| w.get("yes at")).filter(|t| !t.is_empty()).min().unwrap_or(&self.stamp()), 10);
        let is_answer = |l: &str| l.get(2..21).is_some_and(|t| shaped(t, "0000-00-00 00:00:00")) && l[21..].starts_with(" UTC: the host user answered ");
        for e in entries(&self.ledger()?, is_answer) {
            let (at, words) = (&e[2..21], &e[21..]);
            if at[..10] < *first_day || !has_yes(words) {
                continue;
            }
            // The second name stands in all that was written down before 2 January 2027.
            let (src, card) = (format!("ledger {at}"), ["Phantom", "Phactory"].iter().find_map(|n| signs_in(words, &format!("{n} Floor, "), |c| c == Some(' ')).first().cloned()).map(|c| format!("card {c}")));
            let names: Vec<&str> = std::iter::once(src.as_str()).chain(card.as_deref()).collect();
            if !names.iter().any(|n| known.contains(*n)) && !skipped.contains(&src) && !unread.keys().any(|i| self.says_unread(i, &names)) {
                bad.push(format!("{src}: a yes{} without a piece of work, and no line why not", card.map_or(String::new(), |c| format!(" on {c}"))));
            }
        }
        // An ok in their own words, on a card, on a page or in the chat. Which of them are a yes only somebody who reads them can say.
        let mut perhaps: Vec<String> = Vec::new();
        let mut mark = |s: String, words: &str| {
            let l = format!("{s}: perhaps a yes, \"{}\"", cut(&one_line(words), 90));
            if !known.contains(&s) && !skipped.contains(&s) && !perhaps.contains(&l) {
                perhaps.push(l);
            }
        };
        for l in self.chat(|_| true)?.split('\n') {
            let Some((at, rest)) = l.strip_prefix("- ").and_then(|l| l.split_at_checked(16)).filter(|p| shaped(p.0, "0000-00-00 00:00")) else { continue };
            let Some(words) = rest.strip_prefix(" UTC, ").and_then(|r| r.strip_prefix("the host user").or(r.strip_prefix("he"))).and_then(|r| r.strip_prefix(" said: ")) else { continue };
            // An answer on the Floor is looked at on its card.
            let is_answer = ["On \"", "On the Phantom Floor", "On the Phantom floor", "On the Phactory Floor", "On the Phactory floor", "On the Floor", "On the floor"].iter().any(|b| words.starts_with(b));
            if at[..10] >= *first_day && is_ok(words) && !is_answer && !skipped.contains(&format!("log {}:", &at[8..])) {
                mark(format!("log {at}"), words);
            }
        }
        let notes = self.ph.join("notes");
        for name in names_in(&notes).into_iter().filter(|n| n.ends_with(".txt")) {
            let f = notes.join(&name);
            if cut(&stamp(written(&f)?), 10) < first_day {
                continue;
            }
            for (n, l) in (1..).zip(loose(&f)?.split('\n')) {
                let is_note = |at: &str| at.rsplit_once(':').is_some_and(|(f, n)| !f.is_empty() && !f.contains(space) && digits(n));
                if let Some((_, words)) = l.split_once(": ").filter(|p| is_note(p.0) && is_ok(p.1)) {
                    mark(format!("note {name}:{n}"), words);
                }
            }
        }
        for c in self.cards().iter().filter(|c| c.get("short").full()) {
            let a = self.answer(c).unwrap_or(J::Null);
            let hit = ["comments", "whole", "before"].iter().flat_map(|k| a.get(k).arr()).find(|x| is_sent(x) && cut(&stamp(number(x.get("sent"))), 10) >= first_day && is_ok(x.get("text").str()));
            if let Some(x) = hit {
                mark(format!("card {}", say(c.get("short"))), x.get("text").str());
            }
        }
        let rows = self.rows(None, &work);
        for r in rows.iter().filter(|r| matches!(r.get("is").str(), "to be ended" | "not in use" | "stands still" | "unknown") || r.get("lost").yes()) {
            let end = if r.get("end").full() { format!(". {}", r.get("end").str()) } else { String::new() };
            bad.push(format!("{}: {}, {}{end}", r.get("id").str(), r.get("says").str(), r.get("title").str()));
        }
        bad.extend(self.broken_lines());
        // Each piece waits for 1 other, so a ring is found by walking on.
        let to: Vec<(&str, &str)> = rows.iter().filter(|r| r.get("is").str() == "waits for another piece").map(|r| (r.get("id").str(), r.get("by").str())).collect();
        let next = |i: &str| to.iter().find(|t| t.0 == i).map(|t| t.1);
        for (i, _) in &to {
            let mut ring = vec![*i];
            let mut n = next(i);
            while let Some(x) = n.filter(|x| !ring.contains(x)) {
                ring.push(x);
                n = next(x);
            }
            if n == Some(*i) && ring.iter().min() == Some(i) {
                bad.push(format!("{}: they wait for each other, so none of them begins", ring.join(" and ")));
            }
        }
        for w in work.iter().filter(|w| w.state == "next") {
            let at_it = |p: &&(String, J)| p.1.get("state").str() == "working" && stands(&or_nothing(p.1.get("about")), w.id());
            if let Some((n, _)) = self.sessions().iter().flatten().find(at_it) {
                bad.push(format!("{}: stands under next, and {n} is at it: ph work give {} {n}", w.id(), w.id()));
            }
        }
        line(if bad.is_empty() { format!("{} pieces: each source and each proof is there, and each yes in the ledger has its piece", work.len()) } else { bad.join("\n") });
        if !perhaps.is_empty() {
            line(if all { format!("\n{}", perhaps.join("\n")) } else { format!("\n{} sentences are perhaps a yes: ph work check --all lists them", perhaps.len()) });
        }
        Ok(bad.is_empty())
    }
}

// The list that the Floor shows: the cards, the questions of sessions and the accepted work, in the one order of all that waits for the host user.
use super::*;
use crate::board::clock;

/// So many signs of questions stay taken. There are 17,624, and each menu takes some.
const KEPT: usize = 10_000;
/// Whatever has no place yet begins right behind so many.
const TOP: usize = 5;

/// The project first, once.
fn named(project: &str, title: &str) -> String {
    if project.is_empty() || title.to_lowercase().starts_with(&format!("{}:", project.to_lowercase())) { title.into() } else { format!("{project}: {title}") }
}
fn rows_in(s: Out<String>) -> Vec<J> {
    s.ok().and_then(|s| json::whole(&s).ok()).map_or(Vec::new(), |j| j.arr().to_vec())
}
/// A page without the headings that have nothing under them.
fn without_empty(s: &str) -> String {
    let (mut out, mut rest) = (String::new(), s);
    loop {
        let heads = ["## Pieces, each with its check\n", "## Reports\n"];
        let Some((at, head)) = heads.iter().filter_map(|h| rest.find(h).map(|at| (at, h))).min() else { return out + rest };
        let behind = rest[at + head.len()..].trim_start_matches(space);
        let is_empty = behind.is_empty() || behind.starts_with("##");
        out += &rest[..if is_empty { at } else { at + head.len() }];
        rest = if is_empty { behind } else { &rest[at + head.len()..] };
    }
}

/// The question of a session as it stands in the list, before it has its three signs.
struct Waits {
    row: J,
    /// What is asked, as numbers, and the same by its pane: before ph had named the session it was known by that.
    keys: Vec<String>,
    early: Vec<String>,
    menu_since: f64,
}

/// The three signs of questions while a list is made.
struct Signs<'a> {
    store: &'a Store,
    /// How many lines .shorts has.
    had: usize,
    /// What is asked: where its last line stands, its signs and its entry.
    at: HashMap<String, (usize, String, String)>,
    /// The last signs of each entry, and what they were for.
    last: HashMap<String, (String, String)>,
    used: HashSet<String>,
    taken: Option<HashSet<String>>,
    new: Vec<String>,
    /// Whether the questions that ph itself has given to the Floor are known. Else the entry of a row is not written down.
    sure: bool,
}
impl Signs<'_> {
    fn sign(&mut self, id: &str, keys: &[String], early: &[String]) -> String {
        let mut known: Vec<&(usize, String, String)> = keys.iter().filter_map(|k| self.at.get(k)).filter(|k| !self.used.contains(&k.1)).collect();
        known.sort_by_key(|k| std::cmp::Reverse(k.0));
        // Only the very last line of this entry can be from before ph had named the session.
        let before = || self.last.get(id).filter(|l| early.contains(&l.1) && !self.used.contains(&l.0)).map(|l| l.0.clone());
        let s = known.first().map(|k| k.1.clone()).or_else(before).unwrap_or_else(|| a_new_one(self.taken.get_or_insert_with(|| self.store.taken())));
        if s.is_empty() {
            return s;
        }
        self.used.insert(s.clone());
        let had = self.new.len();
        for k in keys {
            if self.at.get(k).is_none_or(|a| a.1 != s || self.sure && a.2 != id) {
                self.at.insert(k.clone(), (self.had + self.new.len(), s.clone(), id.into()));
                self.new.push(format!("{s} {k} {id}\n"));
            }
        }
        // An earlier question that comes again is the last one of its entry once more.
        if self.sure && self.last.get(id).is_none_or(|l| l.0 != s) && self.new.len() == had && let Some(k) = keys.first() {
            self.new.push(format!("{s} {k} {id}\n"));
        }
        s
    }
}

impl Store {
    /// An entry with what the host user wrote on it, and whether that can be read. A piece of work comes from ph work and has no file here.
    pub(super) fn load(&self, id: &str) -> Out<(J, bool)> {
        let (f, a) = (self.file(id, "")?, self.file(id, ".answer")?);
        let mut e = if f.exists() { self.read(&f, &CARD) } else { self.works().iter().find(|x| x.get("id").str() == id).cloned() }.ok_or_else(|| format!("there is no {id}"))?;
        let wrote = if a.exists() { self.read(&a, &[]) } else { Some(J::Obj(Vec::new())) };
        let unread = wrote.is_none();
        let mut w = over(none_yet(), &wrote.unwrap_or(J::Null));
        // Comments that an older version put aside when an entry was asked anew stand with the others again.
        let (words, past): (Vec<J>, Vec<J>) = list(&w, "past").into_iter().partition(|c| c.field("text").is_some());
        if !words.is_empty() {
            w.set("past", J::Arr(past));
            for c in words {
                add_to(&mut w, if c.get("part").full() { "comments" } else { "whole" }, [c]);
            }
        }
        e.set("answer", w);
        Ok((e, unread))
    }
    /// An answer that ph did not take yet, or a comment that was not sent, stays until the host user sends it or takes it back.
    fn unsent(&self, id: &str) -> Out<bool> {
        let (e, unread) = self.load(id)?;
        let a = e.get("answer");
        Ok(unread || answers(a).into_iter().chain(a.get("comments").arr()).chain(a.get("whole").arr()).any(|c| c.full() && !is_sent(c)))
    }
    /// Words on a card that are not sent. One that is ended stays in the list with them: only the host user sends them or takes them away.
    fn wrote(&self, id: &str) -> Out<bool> {
        let (e, unread) = self.load(id)?;
        Ok(unread || ["comments", "whole"].iter().flat_map(|k| e.get("answer").get(k).arr()).any(|c| !is_sent(c)))
    }
    /// As the Floor gets it. One whose answer cannot be read says so, and a mark stays: the Floor takes it for one without words (save, send). It asks nothing
    /// meanwhile: a yes could not be written down, and the Floor would enter it in its session all the same, and once more after the file is put right.
    fn shown(&self, e: &J) -> Out<J> {
        let id = e.get("id").str();
        let (l, unread) = self.load(id)?;
        let answer = l.get("answer").clone();
        let mut out = over(l, e);
        if unread {
            self.put(&self.dir.join(".unread").join(id), "")?;
            out.set("unread", J::Bool(true));
        }
        out.set("answer", answer);
        if unread {
            for k in ["go", "enter", "enter_no", "yes", "no", "ways"] {
                out.set(k, text(""));
            }
            out.set("asks", J::Arr(Vec::new()));
            out.set("asked_as", text("unread"));
            out.set("title", text(format!("Your marks and comments here cannot be read now: {}", e.get("title").str())));
        }
        Ok(out)
    }

    /// The accepted work as ph work has it (the Floor writes it down), each piece as a page to read and comment on. It stands on a screen of its own.
    fn works(&self) -> &[J] {
        self.works.get_or_init(|| self.make_works().unwrap_or_default())
    }
    fn make_works(&self) -> Out<Vec<J>> {
        let rows = rows_in(self.strict(&self.dir.join(".work")));
        if rows.is_empty() {
            return Ok(Vec::new());
        }
        let (mut out, there, mut cards) = (Vec::new(), pages(&self.dir.with_file_name("work")), self.all_of_them());
        let by_page = rows.iter().any(|w| w.get("cards").full());
        let its: Vec<J> = cards.iter().filter(|c| by_page || c.get("work").full()).cloned().collect();
        let here = if cards.is_empty() { HashSet::new() } else { kept_here(&its, &self.dir, None) };
        for c in cards.iter_mut().filter(|c| here.contains(c.get("id").str())) {
            c.set("title", text("It stays on this Mac."));
        }
        let today = cut(&stamp(now()), 10);
        for (n, mut w) in rows.into_iter().enumerate() {
            let is = w.get("is").str();
            if is == "dropped" || is == "done" && (w.get("place").full() || cut(w.get("ended").str(), 10) != today) {
                continue;
            }
            let Some(page) = there.get(w.get("id").str()) else { continue };
            // The list can be of an older ph work, which had no words for it.
            if w.field("says").is_none() {
                w.set("says", text(is));
            }
            let of = |k: &str| or_nothing(w.get(k));
            let with = |has: &str, all: String| if has.is_empty() { String::new() } else { all };
            let (yes, checked, at, seen, started) = (of("yes"), of("checked"), of("page"), of("seen by"), of("started"));
            let facts = [
                ("Your words", with(&yes, format!("\"{yes}\", {}, {}", of("yes at"), of("source")))),
                ("It ends when", of("ends")),
                ("Now", of("says")),
                ("Step", of("step") + &with(&checked, format!(", {checked} checked"))),
                ("Its branch", of("branch")),
                ("Its page", if at.starts_with('/') || at.starts_with("http") { format!("[{at}]({at})") } else { at }),
                ("With", of("session")),
                ("Work", if started.is_empty() || w.get("imported").full() { String::new() } else { format!("{} min, and {} min of rest", say(w.get("took")), say(w.get("rest"))) }),
                ("After", of("after")),
                ("Found in", of("found in")),
                ("Proof", with(&of("proof"), format!("{}, seen by {seen}", of("proof")))),
                ("Why it took so long, or so short", of("why")),
            ];
            let (short, title, project) = (of("id"), of("title"), of("project"));
            let id = format!("work-{short}");
            let facts: Vec<String> = facts.iter().filter(|f| !f.1.is_empty()).map(|(k, v)| format!("- **{k}:** {v}")).collect();
            let its: Vec<String> = self.its_cards(&short, &of("cards"), &cards).into_iter().map(|(c, t, says)| format!("- `{c}` {t} **{says}**")).collect();
            let its = if its.is_empty() { String::new() } else { format!("## Its cards\n\n{}\n\n", its.join("\n")) };
            let all = self.words(page);
            let rest = without_empty(all.split_once("\n\n").map_or("", |p| p.1));
            self.put(&self.dir.join(format!(".tasks/{id}.md")), &format!("# {title}\n\n`{short}` \u{b7} {project}\n\n{}\n\n{its}{rest}", facts.join("\n")))?;
            out.push(object([
                ("id", text(id.as_str())),
                ("short", text(short)),
                ("project", text(project.as_str())),
                ("title", text(if w.get("place").full() { title } else { named(&project, &title) })),
                ("asked", J::Int(n.to_string())),
                ("holds", J::Bool(false)),
                ("state", text("work")),
                ("work", w),
                ("parts", J::Arr(vec![object([("name", text("The piece")), ("file", text(format!(".tasks/{id}.md")))])])),
                ("yes", text("")),
            ]));
        }
        Ok(out)
    }

    /// The project of the piece that a session is at.
    fn project_of(&self, pane: &str) -> String {
        let rows = rows_in(self.strict(&self.dir.join(".work")));
        rows.iter().find(|w| w.get("session").str() == pane && w.get("at").full()).map_or(String::new(), |w| or_nothing(w.get("project")))
    }
    /// The sessions that stand still until the host user comes, from what ph says (the Floor writes it down). None of one that goes on or is closed, no page that is
    /// open for reading, and none twice: what a session needs stands on its card if it has one. A menu in its tab is another thing, unless the card is about just
    /// that, and is one entry with what is asked beside it.
    fn waits(&self, es: &[J]) -> Vec<Waits> {
        #[derive(Default)]
        struct Got {
            words: Option<J>,
            menu: Option<J>,
            still: Option<J>,
        }
        let mut rows = rows_in(self.strict(&self.dir.join(".waiting")));
        rows.sort_by(|a, b| number(a.get("n")).total_cmp(&number(b.get("n"))));
        let mut got: Vec<(String, Got)> = Vec::new();
        for w in rows {
            let (p, kind, state) = (w.get("pane").str().to_string(), w.get("kind").str(), w.get("state").str());
            let asks = matches!(kind, "phantom" | "needs");
            let has_card = |held: bool| es.iter().any(|e| e.get("pane").str() == p && (!held || e.get("holds").full()));
            if p.is_empty() || kind == "page" || matches!(state, "working" | "gone") || has_card(true) || asks && has_card(false) {
                continue;
            }
            let holds = w.get("group").str() == "holds";
            if !(holds || kind == "permission" && state == "blocked") {
                continue;
            }
            if !got.iter().any(|g| g.0 == p) {
                got.push((p.clone(), Got::default()));
            }
            let Some((_, g)) = got.iter_mut().find(|g| g.0 == p) else { continue };
            // ph names a session once, so with words its menu is only under still.
            let to = if !holds { &mut g.still } else if asks { &mut g.words } else { &mut g.menu };
            *to = Some(w);
        }
        let one = |(p, g): (String, Got)| {
            let words = g.words;
            let menu = g.menu.or(g.still.filter(|_| words.is_some()));
            let w = words.as_ref().or(menu.as_ref())?;
            let who = or(w.get("session").str(), &p).to_string();
            let said = split(w.get("message").str()).collect::<Vec<_>>().join(" ");
            let said = or(&said, "It waits for you");
            let said = if said.chars().count() <= 180 { said.to_string() } else { format!("{}...", cut(said, 177)) };
            let keys = |who: &str| {
                let menu = menu.iter().map(|m| vec![text(who), text("menu"), m.get("waiting_since").clone()]);
                menu.chain(words.iter().map(|w| vec![text(who), w.get("message").clone()])).map(sign_of).collect::<Vec<_>>()
            };
            let since = menu.as_ref().map_or(J::Int("0".into()), |m| m.get("waiting_since").clone());
            let mut row = object([
                ("id", text(format!("wait-{p}"))),
                ("project", w.get("who").clone()),
                ("title", text(named(&self.project_of(&p), &said))),
                ("asked", w.get("waiting_since").clone()),
                ("holds", J::Bool(menu.is_some())),
                ("state", text("open")),
                ("kind", text("waits")),
                ("go", text(p.as_str())),
                ("parts", J::Arr(Vec::new())),
                ("yes", text("")),
            ]);
            for k in ["about", "message", "does", "does_no"] {
                row.set(k, w.field(k).cloned().unwrap_or(text("")));
            }
            row.set("by", words.as_ref().map_or(text(""), |w| w.get("kind").clone()));
            row.set("menu_since", since.clone());
            // A menu takes a key and no words.
            if menu.is_none() {
                row.set("enter", text("yes"));
                row.set("enter_no", text("no"));
            }
            row.set("answer", none_yet());
            Some(Waits { keys: keys(&who), early: keys(&p), menu_since: number(&since), row })
        };
        got.into_iter().filter_map(one).collect()
    }
    /// Three signs for each question of a session. An entry keeps those that it has while words come to its menu, and when the menu goes and the words stay.
    /// ASKS are the questions that the Floor has from ph itself: the ID of the entry, its panes, and the questions in it. A row beside one of them is shown there.
    fn signed(&self, rows: Vec<Waits>, asks: &[J], sure: bool) -> Out<Vec<J>> {
        let (mut at, mut last, old) = (HashMap::new(), HashMap::new(), self.known());
        for (n, k) in old.iter().enumerate() {
            at.insert(k.key.clone(), (n, k.s.clone(), k.id.clone()));
            last.insert(k.id.clone(), (k.s.clone(), k.key.clone()));
        }
        let mut signs = Signs { store: self, had: old.len(), at, last, used: HashSet::new(), taken: None, new: Vec::new(), sure };
        let mut among: HashMap<String, String> = HashMap::new();
        for a in asks {
            let strings = |j: Option<&J>| j.map_or(Vec::new(), |j| j.arr().iter().map(say).collect::<Vec<String>>());
            let (panes, mut keys) = (strings(a.arr().get(1)), strings(a.arr().get(2)));
            let since: f64 = keys.first().and_then(|k| k.rsplit('-').next()?.parse().ok()).unwrap_or(0.0);
            // What ph has waiting comes some seconds later. Only with a menu that is not older than this question it is about the same.
            keys.extend(panes.iter().filter_map(|p| rows.iter().find(|r| r.row.get("go").str() == p)).filter(|r| r.menu_since > since - 5.0).flat_map(|r| r.keys.clone()));
            let s = signs.sign(a.arr().first().map_or("", J::str), &keys, &[]);
            among.extend(panes.into_iter().map(|p| (p, s.clone())));
        }
        let mut out = Vec::new();
        for mut r in rows {
            let s = among.get(r.row.get("go").str()).filter(|s| !s.is_empty()).cloned().unwrap_or_else(|| signs.sign(r.row.get("id").str(), &r.keys, &r.early));
            r.row.set("short", text(s));
            out.push(r.row);
        }
        let Signs { new, mut used, last, .. } = signs;
        if !new.is_empty() {
            use std::io::Write;
            let f = self.dir.join(".shorts");
            fs::OpenOptions::new().append(true).create(true).open(&f).and_then(|mut o| o.write_all(new.concat().as_bytes())).map_err(disk(&f))?;
        }
        let order = self.words(&self.dir.join(".order"));
        used.extend(split(&order).filter_map(|i| last.get(i)).map(|l| l.0.clone()));
        self.free(&used)?;
        Ok(out)
    }
    /// The signs of the questions of sessions stay taken until KEPT newer ones have come, or as long as they wait.
    fn free(&self, waits: &HashSet<String>) -> Out<()> {
        let (old, mut signs) = (self.known(), HashSet::new());
        let newest: Vec<&str> = old.iter().rev().map(|k| k.s.as_str()).filter(|s| signs.insert(*s)).collect();
        if newest.len() <= KEPT {
            return Ok(());
        }
        let stay: HashSet<&str> = newest[..KEPT / 10 * 9].iter().copied().chain(waits.iter().map(String::as_str)).collect();
        self.put(&self.dir.join(".shorts"), &old.iter().filter(|k| stay.contains(k.s.as_str())).map(|k| format!("{} {} {}\n", k.s, k.key, k.id)).collect::<String>())
    }

    /// A card that is answered in a session is over when its session waits no more, by what the Floor wrote down after the card came.
    fn go_on(&self, es: Vec<J>) -> Out<Vec<J>> {
        let Some(J::Arr(rows)) = self.strict(&self.dir.join(".waiting")).ok().and_then(|s| json::whole(&s).ok()) else { return Ok(es) };
        let still: HashSet<&str> = rows.iter().filter(|w| w.get("state").str() != "gone").map(|w| w.get("pane").str()).collect();
        let mut ended = false;
        for e in &es {
            let (id, go) = (e.get("id").str(), e.get("go").str());
            let is_over = !go.is_empty() && !e.get("stays").full() && e.get("state").str() != "done" && !still.contains(go) && now() - number(e.get("asked")) > 15.0;
            if is_over && !self.unsent(id)? {
                self.end(id, "the session goes on")?;
                ended = true;
            }
        }
        Ok(if ended { self.all_of_them() } else { es })
    }
    /// The place of each piece in the one order of all work, or nothing where there is none.
    pub(super) fn places(&self) -> HashMap<String, usize> {
        let list = if_there(&self.dir.with_file_name("work").join("priority.md")).unwrap_or_default();
        list.split('\n').filter_map(|l| placed(l).first().map(|p| (p.1.to_string(), p.0))).collect()
    }
    /// The one order of all that waits for the host user, an ID in each line of .order: the open cards, and the questions of sessions, which the Floor names (ROWS).
    /// What waits no more is not in it, so what comes after it has moved up. The Floor makes its sections out of it (sorted in src/board.rs).
    pub(super) fn order(&self, rows: Option<&[String]>) -> Out<Vec<String>> {
        let mut open: Vec<J> = self.all_of_them().into_iter().filter(|e| e.get("state").str() == "open").collect();
        open.sort_by(|a, b| number(a.get("asked")).total_cmp(&number(b.get("asked"))));
        let cards: HashMap<&str, &J> = open.iter().map(|e| (e.get("id").str(), e)).collect();
        let f = self.dir.join(".order");
        let stays = |i: &str| {
            let card = format!("{i}.json");
            cards.contains_key(i) || self.bad.borrow().contains_key(&card) || rows.map_or_else(|| !self.dir.join(&card).exists(), |r| r.iter().any(|x| x == i))
        };
        let mut here: Vec<String> = split(&self.words(&f)).filter(|i| stays(i)).map(String::from).collect();
        if !f.exists() {
            // The first time, by the places that the cards had, in the order in which they stood on the screen.
            let mut had: Vec<&J> = open.iter().filter(|e| e.get("top").full()).collect();
            let part = |e: &J| if number(e.get("top")) <= TOP as f64 { 0 } else if e.get("holds").full() { 1 } else { 2 };
            had.sort_by(|a, b| part(a).cmp(&part(b)).then(number(a.get("top")).total_cmp(&number(b.get("top")))));
            here = had.iter().map(|e| or_nothing(e.get("id"))).collect();
        }
        let new: Vec<String> = open.iter().map(|e| e.get("id").str()).chain(rows.unwrap_or(&[]).iter().map(String::as_str)).filter(|i| !here.iter().any(|h| h == i)).map(String::from).collect();
        let at = TOP.min(here.len());
        here.splice(at..at, new);
        // The cards stand among themselves as their pieces do. What holds up a session, and what names no piece, keeps the place that it has.
        let places = self.places();
        let place = |i: &String| cards.get(i.as_str()).filter(|c| !c.get("holds").full()).and_then(|c| split(&or_nothing(c.get("work"))).filter_map(|w| places.get(w)).min().copied());
        let slots: Vec<usize> = (0..here.len()).filter(|n| place(&here[*n]).is_some()).collect();
        let mut those: Vec<String> = slots.iter().map(|n| here[*n].clone()).collect();
        those.sort_by_key(|i| place(i));
        for (n, i) in slots.into_iter().zip(those) {
            here[n] = i;
        }
        self.put(&f, &here.iter().map(|i| format!("{i}\n")).collect::<String>())?;
        Ok(here)
    }
    /// ROWS are the questions of sessions that the Floor has in its list. One that it has from ph itself is a list in JSON: its ID, its panes and its questions.
    pub(super) fn listed(&self, rows: Option<&[&str]>) -> Out<Vec<J>> {
        let asks: Vec<J> = rows.unwrap_or(&[]).iter().filter(|r| r.starts_with('[')).filter_map(|r| json::parse(r)).collect();
        let name = |r: &&str| if r.starts_with('[') { json::parse(r).map_or(String::new(), |j| j.arr().first().map_or(String::new(), say)) } else { r.to_string() };
        let ids: Option<Vec<String>> = rows.map(|r| r.iter().map(name).collect());
        let here = self.order(ids.as_deref())?;
        let mut es = Vec::new();
        for mut e in self.go_on(self.all_of_them())? {
            let is_done = e.get("state").str() == "done";
            if is_done && !self.wrote(e.get("id").str())? {
                continue;
            }
            if is_done {
                for (k, v) in [("state", text("open")), ("holds", J::Bool(false)), ("over", J::Bool(true))] {
                    e.set(k, v);
                }
            }
            es.push((e.get("state").str() != "open", here.iter().position(|i| i == e.get("id").str()).unwrap_or(0), e));
        }
        es.sort_by(|a, b| (a.0, a.1).cmp(&(b.0, b.1)).then(number(a.2.get("asked")).total_cmp(&number(b.2.get("asked")))));
        let (mut out, mut asked) = (Vec::new(), Vec::new());
        for (_, _, e) in es {
            // Made of the very card that is shown, and not of its file once more.
            let (of, one) = (self.asked_of(e.get("id").str(), &e), self.shown(&e)?);
            let sign = sign_of(of.clone());
            let was = older(one.get("answer"), &sign).unwrap_or_default();
            out.push(over(object([("asked_as", text(sign)), ("asked_of", J::Arr(of)), ("older", text(was))]), &one));
            if !e.get("over").full() {
                asked.push(e);
            }
        }
        out.extend(self.signed(self.waits(&asked), &asks, rows.is_some())?);
        for w in self.works() {
            out.push(self.shown(w)?);
        }
        Ok(out)
    }

    /// The list for the phantom. What the host user has written and not sent is not shown.
    pub(super) fn show(&self, open_only: bool) -> Out<String> {
        let (here, es, mut out) = (self.order(None)?, self.all_of_them(), String::new());
        let score = |e: &J| {
            let n = |x: f64| {
                let few = format!("{:.1}", x.max(0.1));
                if x >= 9.95 { format!("{x:.0}") } else if x > 0.0 { few.strip_suffix(".0").unwrap_or(&few).into() } else { "0".into() }
            };
            match e.get("score").arr() {
                [now, later, ..] => format!(" (score {}{})", n(number(now)), if number(later) >= 1.0 { format!(", later {}", n(number(later))) } else { String::new() }),
                _ => String::new(),
            }
        };
        let of = |e: &J, k: &str| or_nothing(e.get(k));
        let signs: HashMap<String, String> = self.known().into_iter().map(|k| (k.id, k.s)).collect();
        for (n, i) in (1..).zip(&here) {
            out += &if self.bad.borrow().contains_key(&format!("{i}.json")) {
                format!("{n}     {i:20} cannot be read, and keeps its place\n")
            } else if let Some(e) = es.iter().find(|e| e.get("id").str() == i) {
                format!("{n} {} {i:20} {:14} {}: {}{}\n", of(e, "short"), if e.get("holds").full() { "holds up work" } else { "open" }, of(e, "project"), of(e, "title"), score(e))
            } else {
                format!("{n} {:3} {i:20} a question of a session\n", signs.get(i).map_or("", String::as_str))
            };
        }
        for e in es.iter().filter(|e| !open_only && !matches!(e.get("state").str(), "open" | "done")) {
            let id = e.get("id").str();
            let was = older(self.load(id)?.0.get("answer"), &sign_of(self.asked_of(id, e))).map_or(String::new(), |s| format!("  ({s})"));
            out += &format!("  {} {id:20} {:14} {}: {}{}{was}\n", of(e, "short"), of(e, "state"), of(e, "project"), of(e, "title"), score(e));
        }
        for n in names_in(&self.dir).iter().filter(|n| n.ends_with(".answer.json")) {
            self.read(&self.dir.join(n), &[]);
        }
        out.extend(self.bad.borrow().iter().map(|(n, why)| format!("  {n} cannot be read: {why}. Put it right by hand, no command changes it\n")));
        out.extend(names_in(&self.dir).iter().filter(|n| n.contains(".answer.before-")).map(|n| format!("  {n} has older words that were not sent. Nothing of that card goes out until somebody has looked there and moved it away\n")));
        Ok(out)
    }
}

/// That a yes or a no was to another text than the card has NOW, or nothing. An answer from before they had a version (as) says nothing of it.
pub fn older(a: &J, now: &str) -> Option<String> {
    let x = answers(a).into_iter().find(|x| is_sent(x) && x.field("as").is_some_and(|v| v.str() != now))?;
    Some(format!("Your {} of {} was to an older text of this card", if is_no(x) { "no" } else { "yes" }, clock(number(x.get("sent")))))
}

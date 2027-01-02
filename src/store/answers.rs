// What the host user wrote and answered on a card: kept while it is a draft, written down as sent once ph has it, and then given to the accepted work.
use super::*;

/// Whether the host user typed this answer, by ph's memory and by no file: typed, not typed or not known. Nothing if ph does not answer that.
pub fn whose(id: &str, words: &str) -> String {
    Some(ask_ph(&[("op", "whose"), ("id", id), ("text", words)])).filter(|s| matches!(s.as_str(), "typed" | "not typed" | "not known")).unwrap_or_default()
}
/// The record of a key whose work is not through. Each key has its own, since a card that is asked anew can have its next answer while the work by the first begins.
pub fn mark(dir: &Path, id: &str, at: &str) -> PathBuf {
    dir.join(".typed").join(format!("{id}~{}.untold", at.replace('.', "_")))
}
/// What ph work says of the answer on this card. It is a program of its own, so that one that hangs or breaks is ended and heard of.
#[cfg(not(test))]
fn by_card(dir: &Path, short: &str) -> String {
    let mut c = std::process::Command::new(env::current_exe().unwrap_or_default());
    c.args(["work", "card", short]).env("WORK_BOARD", dir);
    match crate::py::run(c, "", 60) {
        Ok(r) if r.code == 0 => r.out,
        Ok(r) if r.err.is_empty() => "it ended without a word".into(),
        Ok(r) => r.err,
        Err(e) if e.kind() == std::io::ErrorKind::TimedOut => "nothing came back for a minute".into(),
        Err(e) => format!("it did not begin: {e}"),
    }
}
#[cfg(test)]
fn by_card(dir: &Path, short: &str) -> String {
    crate::work::by_card(dir, short).unwrap_or_else(|e| format!("work: refused, {e}"))
}
/// A yes or a no as the Floor sends it along: its word, or nothing.
fn picks(keys: &J) -> Vec<J> {
    std::iter::once(keys.get("yes")).chain(keys.get("each").arr()).filter(|k| k.full()).cloned().collect()
}
/// Whether all that was in this message is written down as sent.
fn is_booked(a: &J, keys: &J) -> bool {
    let words = ["comments", "whole", "past"].iter().flat_map(|k| a.get(k).arr());
    answers(a).into_iter().chain(words).any(|c| c.full() && c.get("sent") == keys.get("sent"))
}
/// These answers beside what was picked for each question, which has up to 6.
fn beside<'a>(each: &'a [J], picked: &'a [J]) -> impl Iterator<Item = (&'a J, &'a J)> {
    each.iter().chain(std::iter::repeat_n(&J::Null, 6)).zip(picked)
}
/// What asks for several things stays until each has its answer.
fn is_half(each: &[J], has: impl Fn(&J) -> bool) -> bool {
    each.iter().any(&has) && !each.iter().all(&has)
}
fn arr(j: impl IntoIterator<Item = J>) -> J {
    J::Arr(j.into_iter().collect())
}
fn with(mut c: J, k: &str, v: J) -> J {
    c.set(k, v);
    c
}
fn one(s: &str) -> String {
    s.replace(ends, " ")
}

impl Store {
    /// A file of this card, if it is there.
    fn card(&self, id: &str) -> Out<Option<J>> {
        let f = self.file(id, "")?;
        if f.exists() { self.reread(&f).map(Some) } else { Ok(None) }
    }
    /// What was sent stays as it was sent; only what is still a draft is replaced. Gives when it was written, by which a Floor knows its own drafts.
    pub(super) fn save(&self, id: &str, new: &J) -> Out<String> {
        let (old, t) = (self.load(id)?.0.get("answer").clone(), J::Num(now()));
        let keep = |k: &str| list(&old, k).into_iter().filter(is_sent);
        let same = |a: &J, b: &J| a.get("at") == b.get("at") && a.get("text") == b.get("text");
        // A Floor that ended while an answer was on its way does not know that it arrived.
        let gone: Vec<J> = keep("comments").chain(keep("whole")).collect();
        let fresh = |k: &str| {
            let is_new = |c: &J| !is_sent(c) && !c.get("text").str().trim_matches(space).is_empty() && !gone.iter().any(|g| same(g, c));
            list(new, k).into_iter().filter(is_new).map(|c| {
                let at = if c.get("at").full() { c.get("at").clone() } else { t.clone() };
                with(with(c, "at", at), "sent", J::Null)
            }).collect::<Vec<_>>()
        };
        let draft = |k: &J| if k.full() { object([("at", t.clone()), ("sent", J::Null), ("is", text(if k.str() == "no" { "no" } else { "yes" }))]) } else { J::Null };
        let or_draft = |was: &J, k: &J| if is_sent(was) { was.clone() } else { draft(k) };
        let yes = or_draft(old.get("yes"), new.get("yes"));
        let each = arr(beside(old.get("each").arr(), new.get("each").arr()).map(|(w, k)| or_draft(w, k)));
        let (f, mark) = (self.file(id, ".answer")?, self.dir.join(".unread").join(id));
        if mark.exists() {
            // The Floor had this card without what stands in the file. What it does not hand over it may not know, so the file is set aside whole before it is written.
            let has: Vec<&J> = ["comments", "whole"].iter().flat_map(|k| new.get(k).arr()).collect();
            let lost = ["comments", "whole"].iter().flat_map(|k| old.get(k).arr()).any(|c| !is_sent(c) && !has.iter().any(|h| same(h, c)));
            if lost || answers(&old).into_iter().any(|c| c.full() && !is_sent(c)) {
                let aside = (1..).map(|n| self.dir.join(format!("{id}.answer.before-{n}"))).find(|p| !p.exists()).unwrap_or_default();
                fs::copy(&f, &aside).map_err(disk(&aside))?;
            }
            fs::remove_file(&mark).map_err(disk(&mark))?;
        }
        let words = |k: &str| arr(keep(k).chain(fresh(k)));
        self.dump(&f, &over(old.clone(), &object([("each", each), ("comments", words("comments")), ("whole", words("whole")), ("yes", yes)])))?;
        let at = fs::metadata(&f).and_then(|m| m.modified()).map_err(disk(&f))?;
        Ok(format!("{}\n", at.duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_nanos())))
    }

    /// ph has it: what was in the message is written down as sent, and nothing else is, whatever they wrote and the phantom changed since. KEYS is what the Floor
    /// wrote down at their key. A second time changes nothing.
    pub(super) fn book(&self, id: &str, keys: &J) -> Out<()> {
        // To the letter NO_PROOF in src/board/asks.rs.
        if !picks(keys).is_empty() && matches!(whose(&or_nothing(keys.get("tell")), &or_nothing(keys.get("text"))).as_str(), "not typed" | "not known") {
            return Err("ph has no proof that it was your key".into());
        }
        let (mut a, e) = (self.answer_of(id)?, self.card(id)?.unwrap_or(J::Null));
        let (booked, sent) = (is_booked(&a, keys), keys.get("sent"));
        let asked = number(e.get("asked")) <= number(sent);
        let same = asked && keys.get("asked_as").str() == self.asked_as(id)?;
        if !booked {
            for k in ["comments", "whole"] {
                let (mut done, mut left): (Vec<J>, Vec<J>) = list(&a, k).into_iter().partition(is_sent);
                for c in keys.get(k).arr() {
                    // Its line can be another one since. Of 2 that say the same on the same words it is the one on this line or the nearest.
                    let fits = |d: &J| ["part", "quote", "text"].iter().all(|w| d.get(w) == c.get(w));
                    let far = |n: &usize| (number(left[*n].get("line")) - number(c.get("line"))).abs();
                    if let Some(n) = (0..left.len()).filter(|n| fits(&left[*n])).min_by(|a, b| far(a).total_cmp(&far(b))) {
                        left.remove(n);
                    }
                    done.push(with(c.clone(), "sent", sent.clone()));
                }
                a.set(k, arr(done.into_iter().chain(left)));
            }
            // Which text of the card it was to, and since when that was asked.
            let since = keys.field("asked").unwrap_or(e.get("asked"));
            let picked = |k: &J| object([("at", sent.clone()), ("sent", sent.clone()), ("is", k.clone()), ("as", keys.get("asked_as").clone()), ("asked", since.clone())]);
            if same {
                if keys.get("yes").full() && !is_sent(a.get("yes")) {
                    a.set("yes", picked(keys.get("yes")));
                }
                if keys.get("each").full() {
                    let each = arr(beside(a.get("each").arr(), keys.get("each").arr()).map(|(x, k)| if k.full() && !is_sent(x) { picked(k) } else { x.clone() }));
                    a.set("each", each);
                }
            } else {
                // It was the answer to another question, so it is kept and answers nothing.
                add_to(&mut a, "past", picks(keys).iter().map(picked));
            }
        }
        let is_open = !matches!(e.get("state").str(), "done" | "");
        // Before the answer: where this fails the Floor hands the same one in again, and its work begins only if the answer is new then.
        if asked && is_open && (same || picks(keys).is_empty()) && !is_half(a.get("each").arr(), is_sent) {
            self.goes_to_progress(id, e)?;
        }
        if !booked {
            // By what ph can be asked for it before any work begins. It proves nothing by itself.
            add_to(&mut a, "told", [object([("sent", sent.clone()), ("id", text(or_nothing(keys.get("tell")))), ("text", text(or_nothing(keys.get("text"))))])]);
            self.dump(&self.file(id, ".answer")?, &a)?;
        }
        Ok(())
    }
    fn goes_to_progress(&self, id: &str, e: J) -> Out<()> {
        self.dump(&self.file(id, "")?, &with(with(e, "state", text("progress")), "holds", J::Bool(false)))
    }
    /// ph does not have it, or nobody knows: its comments are drafts again, and its yes or no is only in the file. What was written since is one already.
    pub(super) fn unbook(&self, id: &str, keys: &J) -> Out<String> {
        let mut a = self.answer_of(id)?;
        if is_booked(&a, keys) {
            return Ok("written down\n".into());
        }
        if keys.get("asked_as").str() == self.asked_as(id)? && number(self.load(id)?.0.get("asked")) <= number(keys.get("sent")) {
            let pale = |x: &J, k: &J| if x.full() || !k.full() { x.clone() } else { object([("at", keys.get("sent").clone()), ("sent", J::Null), ("is", k.clone())]) };
            let (yes, each) = (pale(a.get("yes"), keys.get("yes")), arr(beside(a.get("each").arr(), keys.get("each").arr()).map(|(x, k)| pale(x, k))));
            a.set("yes", yes);
            if keys.get("each").full() {
                a.set("each", each);
            }
        }
        for k in ["comments", "whole"] {
            let (sent, drafts): (Vec<J>, Vec<J>) = list(&a, k).into_iter().partition(is_sent);
            let is_there = |c: &J| drafts.iter().any(|d| d.get("text") == c.get("text") && d.get("at") == c.get("at"));
            let back = list(keys, k).into_iter().filter(|c| !is_there(c)).map(|c| with(c, "sent", J::Null)).collect::<Vec<_>>();
            a.set(k, arr(sent.into_iter().chain(back).chain(drafts.iter().cloned())));
        }
        self.dump(&self.file(id, ".answer")?, &a)?;
        // A Floor that was killed in book() left the card in progress without its answer. It waits for them again.
        let e = self.card(id)?.unwrap_or(J::Null);
        let words = ["comments", "whole"].iter().flat_map(|k| a.get(k).arr());
        if e.get("state").str() == "progress" && !answers(&a).into_iter().chain(words).any(|c| is_sent(c) && number(c.get("sent")) >= number(e.get("asked"))) {
            self.dump(&self.file(id, "")?, &with(e, "state", text("open")))?;
        }
        Ok(String::new())
    }

    /// For a ph that knows no IDs: what is new becomes one message. Its first line is not set in and the others are, so ph tells one from the next. KEYS is what was
    /// pressed in the Floor for this card, and only such a yes or no goes out: one that is just in the file, anybody can have written. For a ph that knows IDs the
    /// Floor makes the same message (message in src/board.rs).
    pub(super) fn send(&self, id: &str, keys: &J) -> Out<()> {
        if set("PH_ANSWERS").is_some() || keys.get("id").full() {
            return Err("the floor hands that over itself, at a key".into());
        }
        if let Some(aside) = names_in(&self.dir).iter().find(|n| n.starts_with(&format!("{id}.answer.before-"))) {
            return Err(format!("older words on this card were not sent, and are in {}: look there, and move it away", self.dir.join(aside).display()));
        }
        let same = keys.get("asked_as").str() == self.asked_as(id)?;
        if self.dir.join(".unread").join(id).exists() && !same {
            return Err("what was written here before can be read again: look at it, and send it once more".into());
        }
        let (e, t) = (self.load(id)?.0, J::Num(now()));
        let found = e.get("answer").clone();
        let of = |k: &str| or_nothing(e.get(k));
        let is_pick = |k: &J| matches!(k.str(), "yes" | "no");
        let pressed = |x: &J, k: &J| {
            if is_sent(x) || !same || !is_pick(k) { (x.clone(), false) } else { (object([("at", t.clone()), ("sent", t.clone()), ("is", k.clone()), ("as", keys.get("asked_as").clone()), ("asked", e.get("asked").clone())]), true) }
        };
        let left = !same && std::iter::once(keys.get("yes")).chain(keys.get("each").arr()).any(is_pick);
        let drafts = |k: &str| list(&found, k).into_iter().filter(|c| !is_sent(c)).collect::<Vec<_>>();
        let (comments, whole) = (drafts("comments"), drafts("whole"));
        let mut out: Vec<String> = Vec::new();
        let (yes, is_new) = pressed(found.get("yes"), keys.get("yes"));
        if is_new {
            let (ways, no) = (of("ways"), [of("no"), of("enter_no")].into_iter().find(|n| !n.is_empty()));
            out.push(if is_no(&yes) {
                format!("No: {}", no.unwrap_or_else(|| format!("not this, {}", of("yes"))))
            } else {
                let counts = if !(ways.is_empty() || comments.is_empty() && whole.is_empty()) { " (the comment beside it counts where it says something else)" } else { "" };
                format!("Yes{}: {}{counts}", if ways.is_empty() { String::new() } else { format!(", {ways}") }, or(&of("yes"), &of("enter")))
            });
        }
        let each: Vec<(J, bool)> = beside(found.get("each").arr(), keys.get("each").arr()).map(|(x, k)| pressed(x, k)).collect();
        let word = |no: bool| if no { ("No", "no") } else { ("Yes", "yes") };
        let all_one = !each.is_empty() && each.iter().all(|x| x.1) && each.iter().all(|x| is_no(&x.0) == is_no(&each[0].0));
        if all_one {
            let (w, k) = word(is_no(&each[0].0));
            out.push(format!("{w} to all: {}", of(k)));
        }
        for (name, (x, _)) in e.get("asks").arr().iter().zip(&each).filter(|p| p.1.1) {
            let (w, k) = word(is_no(x));
            if !all_one || of(k).is_empty() {
                out.push(format!("{w}, {}", say(name)));
            }
        }
        // Only their own words have lines of their own.
        out.iter_mut().for_each(|o| *o = one(o));
        let version = (!out.is_empty()).then(|| format!("To version {} of the card, asked {} UTC", cut(keys.get("asked_as").str(), 4), stamp(number(e.get("asked")))));
        for c in &comments {
            let part = c.get("part").str();
            let name = e.get("parts").arr().iter().rfind(|p| p.get("file").str() == part).map_or(part, |p| p.get("name").str());
            out.push(format!("{}, line {}, on \"{}\": {}", one(name), say(c.get("line")), one(c.get("quote").str()), c.get("text").str()));
        }
        out.extend(whole.iter().map(|c| format!("On the whole: {}", c.get("text").str())));
        out.extend(version);
        if out.is_empty() {
            return Err(if left { "the card has changed since: press y or n once more" } else { "nothing new to send" }.into());
        }
        // If this cannot be written down as sent, it is not sent: else it would go out twice.
        let probe = self.dir.join(".can-write");
        fs::write(&probe, "").and_then(|()| fs::remove_file(&probe)).map_err(disk(&probe))?;
        let short = if of("short").is_empty() { String::new() } else { format!("{} ", one(&of("short"))) };
        let first = format!("On the Phantom Floor, {short}\"{}\" ({}, entry {id}), the owner says:", one(&of("title")), one(&of("project")));
        let all: Vec<&str> = std::iter::once(first.as_str()).chain(out.iter().flat_map(|o| lines(o))).collect();
        self.hand_over(&(all.join("\n    ") + "\n"))?;
        // What was not pressed stays as it was found: the Floor shows it, and wants the key.
        let each: Vec<J> = each.into_iter().map(|x| x.0).collect();
        let sent = |k: &str| arr(list(&found, k).into_iter().map(|c| if is_sent(&c) { c } else { with(c, "sent", t.clone()) }));
        self.dump(&self.file(id, ".answer")?, &over(found.clone(), &object([("yes", yes), ("each", arr(each.clone())), ("comments", sent("comments")), ("whole", sent("whole"))])))?;
        // One that the phantom has ended stays ended.
        if let Some(d) = self.card(id)?.filter(|d| !left && d.get("state").str() != "done" && !is_half(&each, is_sent)) {
            self.goes_to_progress(id, d)?;
        }
        Ok(())
    }
    /// To a ph that knows no IDs. If it cannot take it, it goes into the file. One that knows them gets it from the Floor itself.
    pub(super) fn hand_over(&self, all: &str) -> Out<()> {
        use std::io::Write;
        let notes = set("PH_NOTES");
        if notes.is_some() {
            let mut c = std::process::Command::new(env::var_os("PH_BIN").unwrap_or("ph".into()));
            c.arg("floor");
            if crate::py::run(c, all, 10).is_ok_and(|r| r.code == 0 && matches!(r.out.trim_matches(space), "typed" | "not typed")) {
                return Ok(());
            }
        }
        let f = notes.map_or_else(|| self.dir.join("sent-to-the-phantom.txt"), PathBuf::from);
        fs::OpenOptions::new().append(true).create(true).open(&f).and_then(|mut o| o.write_all(all.as_bytes())).map_err(disk(&f))
    }
    /// What was sent last on a card did not arrive as theirs: it is a draft again, and the card waits. What they picked wants its key.
    pub(super) fn again(&self, id: &str) -> Out<()> {
        let mut a = self.load(id)?.0.get("answer").clone();
        let all = answers(&a).into_iter().chain(a.get("comments").arr()).chain(a.get("whole").arr());
        let last = all.filter(|c| is_sent(c)).map(|c| number(c.get("sent"))).fold(0.0, f64::max);
        let back = |c: J| if is_sent(&c) && number(c.get("sent")) == last { with(c, "sent", J::Null) } else { c };
        let yes = back(a.get("yes").clone());
        a.set("yes", yes);
        for k in ["each", "comments", "whole"] {
            if a.field(k).is_some() {
                let those = arr(list(&a, k).into_iter().map(back));
                a.set(k, those);
            }
        }
        self.dump(&self.file(id, ".answer")?, &a)?;
        match self.card(id)?.filter(|d| d.get("state").str() != "done") {
            Some(d) => self.dump(&self.file(id, "")?, &with(d, "state", text("open"))),
            None => Ok(()),
        }
    }
    /// What was answered before is kept in the file, and the card takes a new answer.
    pub(super) fn aside(&self, id: &str) -> Out<()> {
        let mut a = self.answer_of(id)?;
        let old: Vec<J> = answers(&a).into_iter().filter(|x| is_sent(x)).cloned().collect();
        if old.is_empty() {
            return Ok(());
        }
        let left = |x: &J| if is_sent(x) { J::Null } else { x.clone() };
        let (yes, each) = (left(a.get("yes")), arr(a.get("each").arr().iter().map(left)));
        a.set("yes", yes);
        a.set("each", each);
        add_to(&mut a, "past", old);
        self.dump(&self.file(id, ".answer")?, &a)
    }

    /// The Floor or the whole machine ended between writing this answer down and the end of its work, so nobody knows how far that came. The phantom hears of it, and
    /// the record of the key stays until they have: right after a restart of ph their session may not be there yet. Where it stays, the next start tries again.
    pub(super) fn untold(&self, id: &str, at: &str) -> Out<()> {
        let f = mark(&self.dir, id, at);
        // The system frees it when goes_on ends, also by a kill, and then the record is there only if that was cut off. Of 2 starts 1 tells.
        let held = fs::File::open(&f).map_err(disk(&f))?;
        held.lock().map_err(disk(&f))?;
        if !f.exists() {
            return Ok(());
        }
        if self.card(id)?.is_none() {
            return fs::remove_file(&f).map_err(disk(&f));
        }
        let (e, _) = self.load(id)?;
        // A no begins nothing, but it is written on the page of its piece. All answers count: the last key can be the no to 1 of several questions.
        let a = e.get("answer");
        let is_yes = answers(a).into_iter().chain(a.get("past").arr()).any(|x| is_sent(x) && !is_no(x));
        let has_work = e.get("work").full() || e.get("gives").full() && is_yes;
        let short = or_nothing(e.get("short"));
        let words = format!("The Floor was cut off right after the host user's answer on card {short} was written down, so its work may not have begun. Look with ph work whether it has. If not, ph work card {short} begins it");
        for _ in 0..120 {
            // With --wake, since ph sends nothing to a session that rests without it.
            if !has_work || ph(&["tell", "phantom", "--wake", &words], 600).is_ok_and(|r| r.code == 0) {
                return fs::remove_file(&f).map_err(disk(&f));
            }
            std::thread::sleep(std::time::Duration::from_secs(5));
        }
        Ok(())
    }

    /// A yes that was just sent goes into the accepted work by itself: a new piece for the session that the card names, or the next step of the one it is about. AT
    /// is when it was sent: if the card was asked anew meanwhile no work begins by it, and the phantom hears of it.
    pub(super) fn goes_on(&self, id: &str, at: &str) -> Out<()> {
        let f = mark(&self.dir, id, at);
        // Held until this ends, so that a Floor that starts meanwhile waits. Where it is not there the work is done all the same.
        let _held = fs::File::open(&f).ok().filter(|f| f.try_lock().is_ok());
        if self.begins(id, at)? {
            let _ = fs::remove_file(&f);
        }
        Ok(())
    }
    /// Whether all is done and said.
    fn begins(&self, id: &str, at: &str) -> Out<bool> {
        let e = self.load(id)?.0;
        let (a, short, has_work) = (e.get("answer"), or_nothing(e.get("short")), e.get("work").full());
        if !(e.get("gives").full() || has_work) || set("PH_NOTES").is_none() {
            return Ok(true);
        }
        let said: Vec<&J> = answers(a).into_iter().filter(|x| is_sent(x)).collect();
        let is_yes = said.iter().any(|x| !is_no(x));
        // ph takes nothing for a session that rests, but it keeps it for later.
        let says = |words: &[&str]| ph(words, 600).is_ok_and(|r| r.code == 0);
        let tell = |words: String| says(&["tell", "phantom", &words]) || says(&["tell", "phantom", "--later", &words]);
        // A no is written on the page of its piece.
        if !is_yes && (said.is_empty() || !has_work) {
            if a.get("past").arr().iter().any(|x| say(x.get("sent")) == at && !matches!(x.get("is").str(), "no" | "")) {
                return Ok(tell(format!("The card {short} was asked anew before its yes was in the accepted work, so nothing began by that yes. Look whether it still counts")));
            }
            return Ok(true);
        }
        let said = by_card(&self.dir, &short);
        let said = said.split('\n').collect::<Vec<_>>().join("; ");
        let said = said.trim_matches([';', ' ']);
        Ok(said.is_empty() || tell(format!("ph work, by the {} on card {short}: {said}", if is_yes { "yes" } else { "no" })))
    }
}

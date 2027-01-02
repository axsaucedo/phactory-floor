// The files of the cards, in phantom/floor. Whoever writes there has the lock. A file that cannot be read is never written, and never taken for one that is not there.
use crate::json::{self, J};
use crate::py::*;
use std::cell::{OnceCell, RefCell};
use std::collections::{BTreeMap, HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::{env, fs};

mod add;
mod answers;
mod commands;
mod list;
pub use answers::{mark, whose};
pub use commands::{command, run, start_alone};
pub use list::older;

/// Without those that look alike: 0 and o, 1 and l and i.
pub const SIGNS: &str = "abcdefghjkmnpqrstuvwxyz23456789";
/// What each card has.
const CARD: [&str; 4] = ["id", "title", "state", "holds"];

pub struct Store {
    pub dir: PathBuf,
    /// The files that cannot be read, and why.
    bad: RefCell<BTreeMap<String, String>>,
    /// While a list is made, what each file held when it was first read. Whoever makes it has the lock.
    seen: Option<RefCell<HashMap<PathBuf, Vec<u8>>>>,
    /// The pieces of the accepted work, which each of them asks for.
    works: OnceCell<Vec<J>>,
    _lock: Option<fs::File>,
}

/// Three signs that the question of a session has had, as a line in .shorts.
pub struct Had {
    pub s: String,
    /// What it asked, as a number.
    pub key: String,
    pub id: String,
}

/// Three of our signs, as each card, each piece of work and each question has.
pub fn is_short(s: &str) -> bool {
    s.len() == 3 && s.chars().all(|c| SIGNS.contains(c))
}
fn is_id(id: &str) -> bool {
    (1..=41).contains(&id.len()) && !id.starts_with('-') && id.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
}
pub fn is_sent(x: &J) -> bool {
    x.get("sent").full()
}
pub fn is_no(x: &J) -> bool {
    x.get("is").str() == "no"
}
/// The yes or no to all, and to each of several things.
pub fn answers(a: &J) -> Vec<&J> {
    std::iter::once(a.get("yes")).chain(a.get("each").arr()).collect()
}

/// An answer with nothing in it.
fn none_yet() -> J {
    object([("comments", J::Arr(Vec::new())), ("whole", J::Arr(Vec::new())), ("yes", J::Null)])
}
fn list(a: &J, k: &str) -> Vec<J> {
    a.get(k).arr().to_vec()
}
/// These behind what is in that list already. Without any nothing changes.
fn add_to(a: &mut J, k: &str, more: impl IntoIterator<Item = J>) {
    let all: Vec<J> = list(a, k).into_iter().chain(more).collect();
    if !all.is_empty() {
        a.set(k, J::Arr(all));
    }
}

/// A page as it is, with a byte that is no letter as \xff. One that nobody can read is empty, and holds up no other card.
pub fn words_of(p: &Path) -> String {
    words_in(&fs::read(p).unwrap_or_default())
}
fn words_in(all: &[u8]) -> String {
    newlines(all.utf8_chunks().map(|c| c.valid().to_string() + &c.invalid().iter().map(|b| format!("\\x{b:02x}")).collect::<String>()).collect())
}

unsafe extern "C" {
    fn CC_SHA256(data: *const libc::c_void, len: u32, out: *mut u8) -> *mut u8;
}
/// What is asked, as a number.
pub fn sign_of(asked: Vec<J>) -> String {
    let (words, mut out) = (J::Arr(asked).ascii(), [0u8; 32]);
    // SAFETY: macOS has it. It reads as many bytes as the text has, and writes the 32 that are there.
    unsafe { CC_SHA256(words.as_ptr().cast(), words.len() as u32, out.as_mut_ptr()) };
    out[..8].iter().map(|b| format!("{b:02x}")).collect()
}
/// The pieces of a list with their places: "12. a2b TITLE".
pub fn placed(list: &str) -> Vec<(usize, &str)> {
    let one = |l: &'_ str| -> Option<(usize, usize)> {
        let (n, rest) = l.split_once(". ")?;
        let id = rest.split_once(' ')?.0;
        (digits(n) && id.chars().count() == 3 && id.chars().all(is_word)).then(|| n.parse().ok().map(|p| (p, n.len() + 2)))?
    };
    list.split('\n').filter_map(|l| one(l).map(|(n, at)| (n, l[at..].split(' ').next().unwrap_or("")))).collect()
}
/// Every page of ph work by its ID: in the folder of its workstream, right in work as before there were any, or in that of the day on which it ended.
pub fn pages(work: &Path) -> BTreeMap<String, PathBuf> {
    let mut out = BTreeMap::new();
    let mut take = |dir: &Path| {
        for n in names_in(dir) {
            if let Some(id) = n.strip_suffix(".md").filter(|i| i.chars().count() == 3) {
                out.entry(id.to_string()).or_insert_with(|| dir.join(&n));
            }
        }
    };
    // The open ones are looked for first, so that one which ends meanwhile is not missed.
    let below = |dir: &Path| names_in(dir).iter().map(|n| dir.join(n)).filter(|d| d.is_dir()).collect::<Vec<_>>();
    below(work).iter().for_each(|d| take(d));
    take(work);
    below(&work.join("done")).iter().for_each(|d| take(d));
    out
}
/// The IDs that pieces of work have or had. Of those that ended long ago only a line is left, in the file of their week.
pub fn ever(work: &Path) -> HashSet<String> {
    let mut out: HashSet<String> = pages(work).into_keys().collect();
    let done = work.join("done");
    for n in names_in(&done).iter().filter(|n| n.ends_with(".md")) {
        let all = loose(&done.join(n)).unwrap_or_default();
        out.extend(all.split('\n').filter_map(|l| l.strip_prefix("- ")?.split_once(' ')).filter(|p| p.0.chars().count() == 3 && p.0.chars().all(is_word)).map(|p| p.0.to_string()));
    }
    out
}
/// With a digit in it, it is never a word. Empty if none is left.
pub fn a_new_one(taken: &mut HashSet<String>) -> String {
    let mut free: Vec<String> = Vec::new();
    for a in SIGNS.chars() {
        for b in SIGNS.chars() {
            free.extend(SIGNS.chars().map(|c| [a, b, c]).filter(|s| s.iter().any(char::is_ascii_digit)).map(String::from_iter).filter(|s| !taken.contains(s)));
        }
    }
    if free.is_empty() {
        return String::new();
    }
    // SAFETY: it takes a number and gives one below it.
    let s = free.swap_remove(unsafe { libc::arc4random_uniform(free.len() as u32) } as usize);
    taken.insert(s.clone());
    s
}

/// The IDs of those of these cards that git keeps on this machine. A page of the Floor may go further than they do, but not where git keeps the whole folder here.
/// Where git gives no answer it is all of them. TO is the folder that something of them is written into, if it is another one.
pub fn kept_here(cards: &[J], at: &Path, to: Option<&Path>) -> HashSet<String> {
    let real = |p: &Path| fs::canonicalize(p).unwrap_or(p.into()).to_string_lossy().into_owned();
    let (at, to, all) = (real(at), to.map(real), || cards.iter().map(|e| say(e.get("id"))).collect::<HashSet<_>>());
    let names = all().into_iter().flat_map(|i| [format!("{i}.json"), format!("{i}.md")]);
    let asked: Vec<String> = std::iter::once(at.clone()).chain(to.clone()).chain(names).collect();
    let Ok(r) = git_for(20, Path::new(&at), &["check-ignore", "--no-index", "-z", "--stdin"], &asked.join("\0")) else { return all() };
    if !matches!(r.code, 0 | 1) {
        return if r.err.contains("not a git repository") { HashSet::new() } else { all() };
    }
    let gone: HashSet<&str> = r.out.split('\0').filter(|p| !p.is_empty()).collect();
    if !gone.contains(at.as_str()) {
        return gone.iter().map(|p| p.rsplit_once('.').map_or(*p, |p| p.0).to_string()).collect();
    }
    if to.is_none_or(|t| gone.contains(t.as_str())) { HashSet::new() } else { all() }
}

/// The text that ph answers over its socket, which starts no program. Nothing if it does not answer.
pub fn ask_ph(ask: &[(&str, &str)]) -> String {
    use std::io::{ErrorKind, Read, Write};
    let fields = std::iter::once(("v".to_string(), J::Int("5".into()))).chain(ask.iter().map(|(k, v)| (k.to_string(), text(*v))));
    let all = J::Obj(fields.collect()).line();
    let sock = env::var_os("PH_SOCK").filter(|s| !s.is_empty()).map_or_else(|| ph_dir().join("ph.sock"), PathBuf::from);
    let go = || -> std::io::Result<Vec<u8>> {
        let (mut s, secs) = (std::os::unix::net::UnixStream::connect(&sock)?, Some(std::time::Duration::from_secs(5)));
        s.set_read_timeout(secs)?;
        s.set_write_timeout(secs)?;
        s.write_all(&[b"J", &(all.len() as u32).to_be_bytes()[..], all.as_bytes()].concat())?;
        let (mut head, mut said) = ([0; 5], Vec::new());
        s.read_exact(&mut head)?;
        s.take(u32::from_be_bytes([head[1], head[2], head[3], head[4]]).into()).read_to_end(&mut said)?;
        Ok(said)
    };
    for _ in 0..3 {
        match go() {
            Ok(said) => {
                let r = json::parse(&String::from_utf8_lossy(&said)).unwrap_or(J::Null);
                return if matches!(r.get("ok"), J::Bool(true)) { or_nothing(r.get("text")) } else { String::new() };
            }
            // ph is slow for a moment.
            Err(e) if matches!(e.kind(), ErrorKind::WouldBlock | ErrorKind::TimedOut) => {}
            Err(_) => break,
        }
    }
    String::new()
}
/// It is settled: it goes from the list, and stands under Done.
pub fn end(dir: &Path, id: &str, why: &str) -> Out<String> {
    let s = Store::open(dir)?;
    s.shorts()?;
    let id = s.whole(id)?;
    s.sound(&id)?;
    s.end(&id, why)?;
    Ok(format!("{id} is settled\n"))
}

impl Store {
    /// To read only, without the lock.
    pub fn at(dir: &Path) -> Store {
        Store { dir: dir.into(), bad: RefCell::default(), seen: None, works: OnceCell::new(), _lock: None }
    }
    pub fn open(dir: &Path) -> Out<Store> {
        let dir = std::path::absolute(dir).map_err(disk(dir))?;
        // Between the two steps of moved() the old name is not there: a new folder of that name would stand in the way of the link.
        if !dir.is_dir() && dir.ends_with("board") && dir.with_file_name("floor").is_dir() {
            return Err(format!("{} is being renamed, and nothing was done. Try it again", dir.display()));
        }
        let lock = lock(&dir)?;
        Ok(Store { _lock: Some(lock), ..Store::at(&dir) })
    }
    pub fn file(&self, id: &str, kind: &str) -> Out<PathBuf> {
        if is_id(id) { Ok(self.dir.join(format!("{id}{kind}.json"))) } else { Err("an ID is small letters, digits and -".into()) }
    }
    fn bytes(&self, p: &Path) -> std::io::Result<Vec<u8>> {
        let Some(seen) = &self.seen else { return fs::read(p) };
        if let Some(b) = seen.borrow().get(p) {
            return Ok(b.clone());
        }
        let b = fs::read(p)?;
        #[cfg(test)]
        tests::READ.with_borrow_mut(|all| all.push(p.to_path_buf()));
        seen.borrow_mut().insert(p.into(), b.clone());
        Ok(b)
    }
    fn strict(&self, p: &Path) -> Out<String> {
        letters(self.bytes(p).map_err(|e| why(&e))?)
    }
    fn words(&self, p: &Path) -> String {
        words_in(&self.bytes(p).unwrap_or_default())
    }
    fn put(&self, p: &Path, all: &str) -> Out<()> {
        if let Some(seen) = &self.seen {
            seen.borrow_mut().remove(p);
        }
        put(p, all)
    }
    fn dump(&self, p: &Path, d: &J) -> Out<()> {
        self.put(p, &d.page())
    }
    /// A card or an answer, or nothing where the file cannot be read: `bad` says why.
    fn read(&self, p: &Path, needs: &[&str]) -> Option<J> {
        let name = p.file_name().unwrap_or_default().to_string_lossy().into_owned();
        let got = self.strict(p).and_then(|s| match json::whole(&s) {
            Err(n) if n > 0 => Err(format!("it breaks off or is wrong in line {n}")),
            Ok(d) if matches!(d, J::Obj(_)) && needs.iter().all(|k| d.field(k).is_some()) && matches!(d.field("asked"), None | Some(J::Int(_) | J::Num(_))) => {
                if needs.contains(&"id") && name.strip_suffix(".json") != Some(d.get("id").str()) { Err("it holds the ID of another card".into()) } else { Ok(d) }
            }
            _ => Err("it holds something else".into()),
        });
        got.map_err(|e| self.bad.borrow_mut().insert(name, e)).ok()
    }
    /// A file for a change to it, or why it cannot be read.
    fn reread(&self, p: &Path) -> Out<J> {
        self.read(p, &[]).ok_or_else(|| format!("{} cannot be read", p.display()))
    }
    pub fn all_of_them(&self) -> Vec<J> {
        names_in(&self.dir).iter().filter(|n| n.ends_with(".json") && !n.ends_with(".answer.json")).filter_map(|n| self.read(&self.dir.join(n), &CARD)).collect()
    }
    /// The answer to a card as it is in its file.
    pub fn answer_of(&self, id: &str) -> Out<J> {
        let f = self.file(id, ".answer")?;
        Ok(if f.exists() { over(none_yet(), &self.reread(&f)?) } else { none_yet() })
    }
    /// Nothing is done to a card while its file or its answer cannot be read.
    fn sound(&self, id: &str) -> Out<()> {
        for (p, needs) in [(self.file(id, "")?, &CARD[..]), (self.file(id, ".answer")?, &[][..])] {
            if p.exists() && self.read(&p, needs).is_none() {
                let name = p.file_name().unwrap_or_default().to_string_lossy();
                let why = self.bad.borrow().get(&*name).cloned().unwrap_or_default();
                return Err(format!("{name} cannot be read: {why}. Nothing is written to {id}. Put {} right by hand", p.display()));
            }
        }
        Ok(())
    }
    /// What a yes to this card is a yes to, with all that it sets in motion. If it is another one when the yes is sent, the yes does not count: the Floor looks at
    /// their key (changed in src/board.rs). The time, the score and the place are not in it, and of the pages behind the card only their names: a session may still write on them.
    fn asked_of(&self, id: &str, e: &J) -> Vec<J> {
        let fields = ["title", "yes", "no", "asks", "go", "enter", "enter_no", "ways", "gives", "ends", "guess", "work", "step", "project", "parts", "kind"];
        // The first page is what is new, on a card that comes back.
        let first = e.get("parts").arr().first().map(|p| p.get("file").str().to_string());
        let pages = [format!("{id}.md"), format!("{id}.summary.md")].into_iter().chain(first).map(|p| text(self.words(&self.dir.join(p))));
        fields.iter().map(|k| e.get(k).clone()).chain(pages).collect()
    }
    /// What this card asks, as a number. The Phantom Work asks nothing.
    pub fn asked_as(&self, id: &str) -> Out<String> {
        let f = self.file(id, "")?;
        Ok(if f.exists() { sign_of(self.asked_of(id, &self.reread(&f)?)) } else { String::new() })
    }

    // ---- the three signs

    /// Those that questions of sessions have had, the oldest first: a line in .shorts has the signs, what is asked as a number without its words, and the ID of
    /// the entry. Of several lines for the same the last one counts.
    pub fn known(&self) -> Vec<Had> {
        let all = words_of(&self.dir.join(".shorts"));
        lines(&all).filter_map(|l| if let [s, key, id] = l.splitn(3, ' ').collect::<Vec<_>>()[..] { Some(Had { s: s.into(), key: key.into(), id: id.into() }) } else { None }).collect()
    }
    /// Those of cards that cannot be read, as far as they still stand in the file, each with the ID of its card.
    fn bad_shorts(&self) -> Vec<(String, String)> {
        let one = |n: &String| {
            let all = self.words(&self.dir.join(n));
            let s = all.match_indices("\"short\":").find_map(|(at, w)| all[at + w.len()..].trim_start_matches(' ').strip_prefix('"')?.split_once('"').map(|p| p.0).filter(|s| s.chars().count() == 3 && s.chars().all(is_word)))?;
            Some((s.to_string(), n.strip_suffix(".json")?.to_string()))
        };
        self.bad.borrow().keys().filter(|n| !n.ends_with(".answer.json")).filter_map(one).collect()
    }
    /// One pool for cards, work and questions.
    pub fn taken(&self) -> HashSet<String> {
        let mut all: HashSet<String> = self.all_of_them().iter().map(|e| e.get("short").str().to_string()).collect();
        all.extend(self.bad_shorts().into_iter().map(|b| b.0));
        all.extend(ever(&self.dir.with_file_name("work")));
        all.extend(self.known().into_iter().map(|k| k.s));
        all
    }
    /// Three signs for each entry that has none yet. Those of ended entries stay taken, since their files stay.
    fn shorts(&self) -> Out<()> {
        let new: Vec<J> = self.all_of_them().into_iter().filter(|e| !e.get("short").full()).collect();
        let mut all = if new.is_empty() { HashSet::new() } else { self.taken() };
        for mut e in new {
            e.set("short", text(a_new_one(&mut all)));
            self.dump(&self.file(e.get("id").str(), "")?, &e)?;
        }
        Ok(())
    }
    /// The IDs whose last three signs are these, in the order in which they first had some.
    fn named_by(&self, short: &str) -> Vec<String> {
        let mut last: Vec<(String, String)> = Vec::new();
        for k in self.known() {
            match last.iter_mut().find(|l| l.0 == k.id) {
                Some(l) => l.1 = k.s,
                None => last.push((k.id, k.s)),
            }
        }
        last.into_iter().filter(|l| l.1 == short).map(|l| l.0).collect()
    }
    /// The ID that belongs to three signs, or the one that was given.
    fn whole(&self, id: &str) -> Out<String> {
        if self.file(id, "")?.exists() {
            return Ok(id.into());
        }
        let card = self.all_of_them().iter().find(|e| e.get("short").str() == id).map(|e| say(e.get("id")));
        let bad = || self.bad_shorts().into_iter().rfind(|b| b.0 == id).map(|b| b.1);
        Ok(card.or_else(bad).or_else(|| self.named_by(id).pop()).unwrap_or_else(|| id.into()))
    }
    fn end(&self, id: &str, why: &str) -> Out<()> {
        let f = self.file(id, "")?;
        if !f.exists() {
            return Err(format!("there is no {id}"));
        }
        self.dump(&f, &over(self.reread(&f)?, &object([("state", text("done")), ("why", text(why)), ("ended", J::Num(now()))])))
    }

    /// The cards of a piece, the older first: their signs, their titles, and what became of each. They are those that name it, and those that its page names. They
    /// are looked up each time, and the piece keeps nothing of them. What is picked and not sent is no answer.
    pub fn its_cards(&self, id: &str, named: &str, all: &[J]) -> Vec<(String, String, String)> {
        let mut its: Vec<&J> = all.iter().filter(|e| split(&or_nothing(e.get("work"))).any(|i| i == id) || e.get("short").full() && split(named).any(|s| s == e.get("short").str())).collect();
        its.sort_by(|a, b| number(a.get("asked")).total_cmp(&number(b.get("asked"))));
        let says = |e: &J| {
            let Ok(a) = self.answer_of(e.get("id").str()) else { return "Your answer cannot be read".to_string() };
            let is_said = |x: &&J| x.get("is").full() && is_sent(x);
            let (said, each): (Vec<&J>, _) = (answers(&a).into_iter().filter(is_said).collect(), a.get("each").arr());
            let Some(first) = said.first() else {
                return match e.get("state").str() {
                    "open" => "Waits for you",
                    "done" => "Done",
                    _ => "In progress",
                }.into();
            };
            let what = if said.iter().any(|x| x.get("is") != first.get("is")) || said.len() < each.len() {
                let one = |(n, x): (usize, &J)| format!("{n}: {}", if is_said(&x) { say(x.get("is")) } else { "open".into() });
                format!("answers {}", (1..).zip(each).map(one).collect::<Vec<_>>().join(", "))
            } else {
                say(first.get("is")) + &if each.len() > 1 { format!(" to all {}", each.len()) } else { String::new() }
            };
            format!("Your {what}, {}", stamp(said.iter().map(|x| number(x.get("sent"))).fold(0.0, f64::max)))
        };
        its.into_iter().map(|e| (say(e.get("short")), say(e.get("title")), says(e))).collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    thread_local! {
        pub static READ: std::cell::RefCell<Vec<PathBuf>> = const { std::cell::RefCell::new(Vec::new()) };
    }

    /// Counted, since the time says nothing on a busy Mac.
    #[test]
    fn each_page_of_the_work_is_read_once_for_a_list() {
        let at = std::env::temp_dir().join(format!("floor-store-{}", std::process::id()));
        let (board, work) = (at.join("board"), at.join("work"));
        [&board, &work].iter().for_each(|d| fs::create_dir_all(d).unwrap());
        let ids: Vec<String> = ('a'..='z').flat_map(|a| [format!("{a}2b"), format!("{a}3b")]).collect();
        let rows: Vec<String> = ids.iter().map(|i| format!(r#"{{"id":"{i}","title":"The bell","is":"next","state":"next","step":"ADRs","project":"shop"}}"#)).collect();
        fs::write(board.join(".work"), format!("[{}]", rows.join(","))).unwrap();
        ids.iter().for_each(|i| fs::write(work.join(format!("{i}.md")), format!("id: {i}\n\nThe bell rings.\n")).unwrap());
        READ.take();
        let list = command(&board, &["cards"], "", false).unwrap();
        let mut read: Vec<PathBuf> = READ.take().into_iter().filter(|p| p.parent() == Some(&work)).collect();
        fs::remove_dir_all(&at).unwrap();
        read.sort();
        assert!(ids.iter().all(|i| list.contains(&format!("work-{i}"))), "{list}");
        assert_eq!(read, ids.iter().map(|i| work.join(format!("{i}.md"))).collect::<Vec<_>>());
    }
}

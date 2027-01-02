// The commands of the phantom, and those that the Floor itself uses: both go through the same lock.
use super::*;

/// What the Floor calls, and what it calls by itself after an answer.
#[cfg(not(test))]
pub fn start_alone(dir: &Path, words: &[&str]) -> Out<()> {
    use std::os::unix::process::CommandExt;
    use std::process::{Command, Stdio};
    // By itself, and it goes on when the Floor ends: it writes to sessions, and that takes as long as they are busy. The next answer must not wait for it.
    let mut c = Command::new(env::current_exe().unwrap_or_default());
    c.args(words).env("BOARD_DIR", dir).stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null());
    // SAFETY: setsid only takes it out of the terminal, and touches nothing of ours.
    unsafe { c.pre_exec(|| if libc::setsid() < 0 { Err(std::io::Error::last_os_error()) } else { Ok(()) }) };
    let mut c = c.spawn().map_err(|e| format!("it is written down as sent, but the work by it did not begin: {e}. ph work card begins it"))?;
    std::thread::spawn(move || c.wait());
    Ok(())
}
/// Without a program of its own. Its mark is there until it is through: ended() in src/board/ground.rs looks for it.
#[cfg(test)]
pub fn start_alone(dir: &Path, words: &[&str]) -> Out<()> {
    static N: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    let mark = dir.join(format!("../../goes-on-{}", N.fetch_add(1, std::sync::atomic::Ordering::Relaxed)));
    fs::write(&mark, "").unwrap();
    let (dir, words) = (dir.to_path_buf(), words.iter().map(|w| w.to_string()).collect::<Vec<_>>());
    std::thread::spawn(move || {
        let done = command(&dir, &words.iter().map(String::as_str).collect::<Vec<_>>(), "", true);
        let _ = fs::remove_file(&mark);
        done.unwrap();
    });
    Ok(())
}

/// What a record of the Floor has of an answer that was sent.
const PRESSED: [&str; 5] = ["sent", "yes", "each", "comments", "whole"];
/// What came with a command. What lacks a field or is something else is refused whole: read as empty it would take the place of what they wrote.
fn keys(input: &str, needs: &[&str]) -> Out<J> {
    let j = json::whole(input).map_err(|n| format!("what came is no JSON, line {n}"))?;
    if !matches!(j, J::Obj(_)) {
        return Err("what came is no record".into());
    }
    let has_words = |k: &str| j.get(k).arr().iter().all(|c| matches!(c.field("text"), Some(J::Str(_))));
    match needs.iter().find(|k| j.field(k).is_none()) {
        Some(k) => Err(format!("what came has no {k}")),
        None if !has_words("comments") || !has_words("whole") => Err("what came has a comment without words".into()),
        None => Ok(j),
    }
}

/// One command, and what it says. FLOOR is that the Floor itself gives it, at a key. Nothing else may write an answer down as sent, and ph is asked for that too.
pub fn command(dir: &Path, words: &[&str], input: &str, floor: bool) -> Out<String> {
    let Some((&cmd, a)) = words.split_first() else { return Err(String::new()) };
    if cmd == "goes-on" && !a.is_empty() {
        return Store::at(dir).goes_on(a[0], a.get(1).unwrap_or(&"")).map(|()| String::new());
    }
    if cmd == "untold" && !a.is_empty() {
        return Store::at(dir).untold(a[0]).map(|()| String::new());
    }
    let mut s = Store::open(dir)?;
    if cmd == "cards" {
        s.seen = Some(RefCell::default());
    }
    s.shorts()?;
    let first = a.first().map_or("", |a| a);
    let id = if matches!(cmd, "save" | "send" | "unsent" | "again" | "add" | "end" | "top" | "back" | "score") && !a.is_empty() { s.whole(first)? } else { String::new() };
    if !id.is_empty() {
        s.sound(&id)?;
    }
    let none = |()| String::new();
    match (cmd, a) {
        ("cards", _) => s.listed(a.strip_prefix(&["rows"])).map(|all| J::Arr(all).line() + "\n"),
        ("save", [_]) => s.save(&id, &keys(input, &[])?),
        ("tell", _) => s.hand_over(input).map(none),
        ("again", [_]) => s.again(&id).map(none),
        ("send", [_]) => {
            let (was, pressed) = (s.answer_of(&id)?, if input.trim_matches(space).is_empty() { object([]) } else { keys(input, &[])? });
            if floor && pressed.get("id").full() { s.book(&id, &keys(input, &PRESSED)?)? } else { s.send(&id, &pressed)? }
            let is = s.answer_of(&id)?;
            drop(s);
            if ["yes", "each"].iter().any(|k| was.get(k) != is.get(k)) {
                // The Floor hands it in again and finds it written down, so the next start has to know of it.
                start_alone(dir, &["goes-on", &id, &or_nothing(pressed.get("sent"))]).inspect_err(|_| {
                    let _ = fs::create_dir_all(dir.join(".typed")).and_then(|()| fs::write(dir.join(format!(".typed/{id}.untold")), input));
                })?;
            }
            Ok(String::new())
        }
        ("unsent", [_]) => s.unbook(&id, &keys(input, &PRESSED)?),
        ("add", [_, more @ ..]) => s.add(&std::iter::once(id.as_str()).chain(more.iter().copied()).map(String::from).collect::<Vec<_>>(), input),
        ("end", [_, more @ ..]) => s.end(&id, more.first().unwrap_or(&"")).map(|()| format!("{id} is settled\n")),
        ("top", [_, n, ..]) => {
            if !s.order(None)?.contains(&id) {
                return Err(format!("{id} is not open"));
            }
            let (f, places) = (s.file(&id, "")?, s.places());
            let e = if f.exists() { s.reread(&f)? } else { J::Null };
            if let Some(i) = split(&or_nothing(e.get("work"))).find(|i| places.contains_key(*i)).filter(|_| !e.get("holds").full()) {
                return Err(format!("it stands where its piece does. ph work move {i} PLACE moves both"));
            }
            s.stand(&id, add::place(n)?)?;
            s.show(true)
        }
        ("back", [_, more @ ..]) => s.back(first, &id, more.first().unwrap_or(&"")).map(|()| format!("{first} waits for them again\n")),
        ("score", [_, now, later]) => {
            let n = |n: &str| n.trim_matches(space).parse().map(J::Num).map_err(|_| "a score is two numbers from 0 up".to_string());
            let (two, f) = (add::scored(n(now)?, n(later)?)?, s.file(&id, "")?);
            if !f.exists() {
                return Err(format!("there is no {first}"));
            }
            s.dump(&f, &over(s.reread(&f)?, &object([("score", two)]))).map(none)
        }
        ("ls", _) => s.show(false),
        // Without words it is the help that the caller gets to read.
        _ => Err(String::new()),
    }
}
impl Store {
    /// What has their answer waits for them again: a card, or the question of a session by its three signs or its pane (NAME, as it was given).
    fn back(&self, name: &str, id: &str, n: &str) -> Out<()> {
        let f = self.file(id, "")?;
        if f.exists() {
            let at = if n.is_empty() { None } else { Some(add::place(n)?) };
            self.aside(id)?;
            self.dump(&f, &over(self.reread(&f)?, &object([("state", text("open")), ("asked", J::Num(now()))])))?;
            return at.map_or(Ok(()), |n| self.stand(id, n).map(drop));
        }
        let (f, its) = (self.dir.join(".wrote"), self.named_by(name));
        let all = if_there(&f)?;
        let is_its = |l: &&str| {
            let row = l.split(' ').next().unwrap_or("");
            row == format!("wait-{id}") || row == id || its.iter().any(|i| i == row) || l.starts_with(&format!("ask-{id}-"))
        };
        let (gone, left): (Vec<&str>, Vec<&str>) = lines(&all).partition(is_its);
        let rows: std::collections::BTreeSet<&str> = gone.into_iter().filter(|l| !l.contains(" back ")).filter_map(|l| l.split(' ').next()).collect();
        if rows.is_empty() {
            return Err(format!("nothing of {id} has an answer here"));
        }
        // With that time the next answer has another ID: ph takes each only once.
        let back = rows.iter().map(|r| format!("{r} back {} -\n", now()));
        self.put(&f, &left.iter().map(|l| format!("{l}\n")).chain(back).collect::<String>())
    }
}

/// The folder gets its new name, whole and at once, and the old name leads to it. No file is opened. Who writes at that moment has the lock, and who waits for it, also a second
/// Floor, goes on in the same folder.
fn moved(dir: &Path) -> Out<()> {
    let old = dir.with_file_name("board");
    while old.is_dir() || dir.is_dir() {
        // It may be moved in this very moment.
        let at = if dir.is_dir() { dir } else { &old }.join(".lock");
        let lock = match fs::File::create(&at) {
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => continue,
            lock => lock.map_err(disk(&at))?,
        };
        lock.lock().map_err(disk(dir))?;
        if old.is_dir() && !old.is_symlink() {
            if dir.symlink_metadata().is_ok() {
                return Err(format!("{} and {} are both there. Nothing was moved: look at what is in them", old.display(), dir.display()));
            }
            fs::rename(&old, dir).map_err(disk(&old))?;
        }
        // A power cut can come between the two: then the next start does this.
        if dir.is_dir() && old.symlink_metadata().is_err() {
            std::os::unix::fs::symlink(dir.file_name().unwrap_or_default(), &old).map_err(disk(&old))?;
        }
        return Ok(());
    }
    Ok(())
}
/// What stands on stdin. It is read before the lock is taken: one that never ends, as in a program that runs in the background, would hold up the Floor and all others.
fn given() -> Out<String> {
    use std::io::IsTerminal;
    if std::io::stdin().is_terminal() {
        return Ok(String::new());
    }
    let (tx, rx) = std::sync::mpsc::channel();
    std::thread::spawn(move || tx.send(std::io::read_to_string(std::io::stdin())));
    let all = rx.recv_timeout(std::time::Duration::from_secs(10)).map_err(|_| "nothing came on stdin for 10 seconds, and it is not closed. Without a text for the page, put < /dev/null behind the command")?;
    all.map(newlines).map_err(|e| format!("stdin: {}", why(&e)))
}
/// A command of bin/board. Gives its exit code.
pub fn run(words: &[String]) -> i32 {
    let dir = PathBuf::from(set("BOARD_DIR").unwrap_or(".".into()));
    let dir = std::path::absolute(&dir).unwrap_or(dir);
    let words: Vec<&str> = words.iter().map(String::as_str).collect();
    let cmd = words.first().map_or("", |w| w);
    let go = || {
        if cmd == "moved" {
            return moved(&dir).map(|()| String::new());
        }
        let input = if matches!(cmd, "save" | "tell" | "send" | "unsent" | "add") { given()? } else { String::new() };
        command(&dir, &words, &input, set("BOARD_KEY").is_some())
    };
    match go() {
        Ok(said) => {
            use std::io::Write;
            let _ = std::io::stdout().write_all(said.as_bytes());
            0
        }
        Err(why) => {
            eprintln!("{}", if why.is_empty() { include_str!("board.txt").into() } else { format!("floor: refused, {why}") });
            1
        }
    }
}

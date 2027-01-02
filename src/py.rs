// What the store and ph work need of Python's own words: their files and their sentences were made by it, and stay as they are to the letter.
use crate::json::J;
use std::collections::HashMap;
use std::io::Error;
use std::path::{Path, PathBuf};
use std::{env, fs};

/// What went wrong, in the words that whoever called gets to read.
pub type Out<T> = Result<T, String>;

pub fn space(c: char) -> bool {
    c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c)
}
/// str.split()
pub fn split(s: &str) -> impl Iterator<Item = &str> {
    s.split(space).filter(|w| !w.is_empty())
}
/// Whether a line ends there, for str.splitlines().
pub fn ends(c: char) -> bool {
    matches!(c, '\n' | '\r' | '\u{b}' | '\u{c}' | '\u{1c}'..='\u{1e}' | '\u{85}' | '\u{2028}' | '\u{2029}')
}
/// str.splitlines()
pub fn lines(mut s: &str) -> impl Iterator<Item = &str> {
    std::iter::from_fn(move || {
        let (line, rest) = match s.find(ends) {
            _ if s.is_empty() => return None,
            Some(n) => (&s[..n], s[n..].strip_prefix("\r\n").or(s[n..].strip_prefix(ends)).unwrap_or_default()),
            None => (s, ""),
        };
        s = rest;
        Some(line)
    })
}
/// A text file is read with "\n" at the end of each line, whatever stands there.
pub fn newlines(s: String) -> String {
    if s.contains('\r') { s.replace("\r\n", "\n").replace('\r', "\n") } else { s }
}
/// str()
pub fn say(j: &J) -> String {
    match j {
        J::Str(s) => s.clone(),
        J::Null => "None".into(),
        J::Bool(b) => if *b { "True" } else { "False" }.into(),
        j => j.line(),
    }
}
/// str(... or '')
pub fn or_nothing(j: &J) -> String {
    if j.full() { say(j) } else { String::new() }
}
pub fn text(s: impl Into<String>) -> J {
    J::Str(s.into())
}
pub fn object<const N: usize>(fields: [(&str, J); N]) -> J {
    J::Obj(fields.into_iter().map(|(k, v)| (k.into(), v)).collect())
}
/// {**one, **two}
pub fn over(mut one: J, two: &J) -> J {
    if let J::Obj(o) = two {
        o.iter().for_each(|(k, v)| one.set(k, v.clone()));
    }
    one
}
/// A number, or 0 for what is none.
pub fn number(j: &J) -> f64 {
    j.num().filter(|n| !n.is_nan()).unwrap_or(0.0) + 0.0
}
pub fn digits(s: &str) -> bool {
    !s.is_empty() && s.bytes().all(|b| b.is_ascii_digit())
}
/// int(), or nothing if it is no number.
pub fn int(s: &str) -> Option<i64> {
    let s = s.trim_matches(space);
    if s.strip_prefix(['+', '-']).unwrap_or(s).split('_').all(digits) { s.replace('_', "").parse().ok() } else { None }
}
/// s[:n]
pub fn cut(s: &str, n: usize) -> String {
    s.chars().take(n).collect()
}
pub fn or<'a>(s: &'a str, other: &'a str) -> &'a str {
    if s.is_empty() { other } else { s }
}
/// It ends in a terminal, so nothing that a terminal obeys stays in it.
pub fn one_line(s: &str) -> String {
    split(s).collect::<Vec<_>>().join(" ").chars().filter(|c| !c.is_control()).collect()
}
/// A sign of a word, as \w.
pub fn is_word(c: char) -> bool {
    c.is_alphanumeric() || c == '_'
}
/// Whether a word is over where this begins, as \b behind one.
pub fn is_over(rest: &str) -> bool {
    !rest.chars().next().is_some_and(is_word)
}
/// Where this stands in the text, and not as a part of another word.
pub fn finds(all: &str, x: &str) -> Option<usize> {
    let alone = |i: usize| !all[..i].chars().next_back().is_some_and(is_word) && is_over(&all[i + x.len()..]);
    all.match_indices(x).map(|m| m.0).find(|i| alone(*i))
}
pub fn stands(all: &str, x: &str) -> bool {
    finds(all, x).is_some()
}
/// Whether it looks like this, where 0 is any digit.
pub fn shaped(s: &str, form: &str) -> bool {
    s.len() == form.len() && s.bytes().zip(form.bytes()).all(|(b, f)| if f == b'0' { b.is_ascii_digit() } else { b == f })
}
pub fn is_hex(s: &str) -> bool {
    s.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}
/// repr() of a text.
pub fn repr(s: &str) -> String {
    let q = if s.contains('\'') && !s.contains('"') { '"' } else { '\'' };
    let mut out = String::from(q);
    for c in s.chars() {
        match c {
            '\n' => out += "\\n",
            '\r' => out += "\\r",
            '\t' => out += "\\t",
            c if c == q || c == '\\' => out.extend(['\\', c]),
            c if c.is_control() => out += &format!("\\x{:02x}", c as u32),
            c => out.push(c),
        }
    }
    out.push(q);
    out
}
/// shlex.quote()
pub fn quoted(s: &str) -> String {
    let safe = !s.is_empty() && s.chars().all(|c| c.is_ascii_alphanumeric() || "_@%+=:,./-".contains(c));
    if safe { s.into() } else { format!("'{}'", s.replace('\'', "'\"'\"'")) }
}
/// os.path.expanduser(), for one's own folder.
pub fn home(p: &str) -> PathBuf {
    match (p.strip_prefix('~'), env::var_os("HOME")) {
        (Some(rest), Some(h)) if rest.is_empty() || rest.starts_with('/') => PathBuf::from(h).join(rest.trim_start_matches('/')),
        _ => p.into(),
    }
}
/// A variable that is set and not empty.
pub fn set(k: &str) -> Option<String> {
    env::var(k).ok().filter(|v| !v.is_empty())
}
/// The time, in seconds.
pub fn now() -> f64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0.0, |d| d.as_secs_f64())
}
/// ph's own folder.
pub fn ph_dir() -> PathBuf {
    set("PH_DIR").map_or_else(|| home("~").join(".ph"), PathBuf::from).components().collect()
}

// ---- times

/// A time in UTC, up to the minute.
pub fn stamp(t: f64) -> String {
    cut(&crate::board::utc(t.floor()), 16).replace('T', " ")
}
/// And back, or nothing if it is none.
pub fn when(s: &str) -> Option<f64> {
    let (day, hour) = s.split_once(space)?;
    let n = |s: &str, low: i64, high: i64| s.parse::<i64>().ok().filter(|n| digits(s) && s.len() <= 2 && (low..=high).contains(n));
    let [y, m, d] = day.split('-').collect::<Vec<_>>()[..] else { return None };
    let (h, min) = hour.trim_start_matches(space).split_once(':')?;
    let y = y.parse::<i64>().ok().filter(|_| digits(y) && y.len() == 4)?;
    let (m, h, min) = (n(m, 1, 12)?, n(h, 0, 23)?, n(min, 0, 59)?);
    let leap = y % 4 == 0 && (y % 100 != 0 || y % 400 == 0);
    let d = n(d, 1, [31, 28 + i64::from(leap), 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m as usize - 1])?;
    Some((days(y, m, d) * 86400 + h * 3600 + min * 60) as f64)
}
/// The days since 1970. The year begins in March, so that the leap day is its last one.
pub fn days(y: i64, m: i64, d: i64) -> i64 {
    let (y, m) = if m > 2 { (y, m - 3) } else { (y - 1, m + 9) };
    y * 365 + y.div_euclid(4) - y.div_euclid(100) + y.div_euclid(400) + (m * 153 + 2) / 5 + d - 1 - 719_468
}

// ---- files

/// What the system says of a file, without its number.
pub fn why(e: &Error) -> String {
    let s = e.to_string();
    s.split(" (os error").next().unwrap_or(&s).to_string()
}
pub fn disk(p: &Path) -> impl Fn(Error) -> String {
    move |e| format!("{}: {}", why(&e), p.display())
}
/// All of a file, or why it cannot be read.
pub fn strict(p: &Path) -> Out<String> {
    letters(fs::read(p).map_err(|e| why(&e))?)
}
/// The text that these bytes are, or which one is no letter.
pub fn letters(all: Vec<u8>) -> Out<String> {
    String::from_utf8(all).map(newlines).map_err(|e| format!("byte {} is no letter", e.utf8_error().valid_up_to() + 1))
}
/// All of a file, with a sign in place of each byte that is no letter.
pub fn loose(p: &Path) -> Out<String> {
    Ok(newlines(String::from_utf8_lossy(&fs::read(p).map_err(disk(p))?).into_owned()))
}
/// The same, and nothing if there is no such file.
pub fn if_there(p: &Path) -> Out<String> {
    if p.exists() { loose(p) } else { Ok(String::new()) }
}
/// The names of all that is in a folder, in their order.
pub fn names_in(dir: &Path) -> Vec<String> {
    let mut all: Vec<String> = fs::read_dir(dir).into_iter().flatten().flatten().filter_map(|f| f.file_name().into_string().ok()).collect();
    all.sort();
    all
}
/// Nothing is written that is there already, and whoever reads at any moment gets all of it, the old or the new.
pub fn put(p: &Path, all: &str) -> Out<()> {
    if fs::read(p).is_ok_and(|was| was == all.as_bytes()) {
        return Ok(());
    }
    if let Some(d) = p.parent() {
        fs::create_dir_all(d).map_err(disk(d))?;
    }
    let mut t = p.as_os_str().to_owned();
    t.push(".tmp");
    let t = PathBuf::from(t);
    fs::write(&t, all).and_then(|()| fs::rename(&t, p)).inspect_err(|_| drop(fs::remove_file(&t))).map_err(disk(&t))
}
/// From here on nobody else writes in this folder, until what this gives is dropped.
pub fn lock(dir: &Path) -> Out<fs::File> {
    fs::create_dir_all(dir).map_err(disk(dir))?;
    let at = dir.join(".lock");
    let lock = fs::File::create(&at).map_err(disk(&at))?;
    while let Err(e) = lock.lock() {
        if e.kind() != std::io::ErrorKind::Interrupted {
            return Err(disk(&at)(e));
        }
    }
    Ok(lock)
}

// ---- other programs

pub struct Said {
    /// Its exit code, or -1 if it was ended.
    pub code: i32,
    pub out: String,
    pub err: String,
}
/// What a program says, with this on its stdin. It has so many seconds, and is ended then.
pub fn run(mut c: std::process::Command, input: &str, seconds: u64) -> std::io::Result<Said> {
    use std::{process::Stdio, sync::mpsc, thread, time::Duration};
    let mut c = c.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()?;
    let (pid, stdin, input) = (c.id() as libc::pid_t, c.stdin.take(), input.to_string());
    let (tx, rx) = mpsc::channel();
    thread::spawn(move || {
        // One that reads nothing does not hold up what it says.
        thread::spawn(move || stdin.map(|mut i| std::io::Write::write_all(&mut i, input.as_bytes())));
        tx.send(c.wait_with_output())
    });
    let o = rx.recv_timeout(Duration::from_secs(seconds)).unwrap_or_else(|_| {
        // SAFETY: it only sends a signal, and to a child of ours that has not ended by itself.
        unsafe { libc::kill(pid, libc::SIGKILL) };
        Err(std::io::ErrorKind::TimedOut.into())
    })?;
    let words = |b: &[u8]| newlines(String::from_utf8_lossy(b).into_owned());
    Ok(Said { code: o.status.code().unwrap_or(-1), out: words(&o.stdout), err: words(&o.stderr) })
}
/// A command of ph, as PH_BIN names it.
pub fn ph(words: &[&str], seconds: u64) -> std::io::Result<Said> {
    let mut c = std::process::Command::new(env::var_os("PH_BIN").unwrap_or("ph".into()));
    c.args(words);
    run(c, "", seconds)
}
/// A command of git in this folder.
pub fn git(repo: &Path, words: &[&str], input: &str) -> Out<Said> {
    git_for(600, repo, words, input)
}
pub fn git_for(seconds: u64, repo: &Path, words: &[&str], input: &str) -> Out<Said> {
    let mut c = std::process::Command::new("git");
    c.arg("-C").arg(repo).args(words).env("LC_ALL", "C");
    run(c, input, seconds).map_err(disk(Path::new("git")))
}

// ---- the words of a command, as argparse takes them

/// What was given for each option, in the order in which it came. The words without an option are under "".
pub struct Args(HashMap<&'static str, Vec<String>>);
impl Args {
    pub fn all(&self, k: &str) -> &[String] {
        self.0.get(k).map_or(&[], Vec::as_slice)
    }
    /// The last one counts.
    pub fn one(&self, k: &str) -> &str {
        self.all(k).last().map_or("", String::as_str)
    }
    pub fn has(&self, k: &str) -> bool {
        self.0.contains_key(k)
    }
    pub fn int(&self, k: &str) -> Option<i64> {
        self.all(k).last().and_then(|n| int(n))
    }
}
/// An option, how many words it takes, and whether they are numbers.
pub type Known = (&'static str, usize, bool);
/// The options that a word can be: the beginning of a name is enough. With it what stands behind a "=".
fn options<'a>(w: &'a str, known: &[Known]) -> (Vec<Known>, Option<&'a str>) {
    let (name, value) = w.split_once('=').map_or((w, None), |p| (p.0, Some(p.1)));
    if w == "--" || !w.starts_with("--") {
        return (Vec::new(), None);
    }
    let whole = known.iter().any(|o| o.0 == name);
    (known.iter().filter(|o| if whole { o.0 == name } else { o.0.starts_with(name) }).copied().collect(), value)
}
/// NAMED are the words without an option, and each of them is needed.
pub fn args(words: &[String], known: &[Known], named: &[&str]) -> Out<Args> {
    // With a "-" before it only a number is a word, or what has a blank in it.
    let is_word = |w: &str| {
        let Some(n) = w.strip_prefix('-') else { return true };
        let is_number = n.split_once('.').map_or(digits(n), |(a, b)| (a.is_empty() || digits(a)) && digits(b));
        n.is_empty() || w != "--" && options(w, known).0.is_empty() && (is_number || w.contains(' '))
    };
    let (mut a, mut plain, mut left) = (Args(HashMap::new()), Vec::new(), Vec::new());
    let mut all = words.iter().peekable();
    while let Some(w) = all.next() {
        if w == "--" {
            plain.extend(all.by_ref().cloned());
            break;
        }
        if is_word(w) {
            if plain.len() < named.len() { &mut plain } else { &mut left }.push(w.clone());
            continue;
        }
        let (of, value) = options(w, known);
        let (name, takes, is_int) = match of[..] {
            [o] => o,
            [] => {
                left.push(w.clone());
                continue;
            }
            _ => return Err(format!("ambiguous option: {w} could match {}", of.iter().map(|o| o.0).collect::<Vec<_>>().join(", "))),
        };
        let mut its: Vec<String> = Vec::new();
        if let Some(v) = value {
            if takes == 0 {
                return Err(format!("argument {name}: ignored explicit argument {}", repr(v)));
            }
            its.push(v.into());
        }
        while value.is_none() && its.len() < takes {
            let Some(v) = all.next_if(|v| is_word(v)) else { break };
            its.push(v.clone());
        }
        if its.len() < takes {
            return Err(format!("argument {name}: expected {}", if takes == 1 { "one argument".into() } else { format!("{takes} arguments") }));
        }
        if let Some(v) = its.iter().find(|v| is_int && int(v).is_none()) {
            return Err(format!("argument {name}: invalid int value: {}", repr(v)));
        }
        let had = a.0.entry(name).or_default();
        if takes > 1 { *had = its } else { had.extend(its) }
    }
    if plain.len() < named.len() {
        return Err(format!("the following arguments are required: {}", named[plain.len()..].join(", ")));
    }
    let more = [left, plain.split_off(named.len())].concat();
    a.0.insert("", plain);
    if more.is_empty() { Ok(a) } else { Err(format!("unrecognized arguments: {}", more.join(" "))) }
}

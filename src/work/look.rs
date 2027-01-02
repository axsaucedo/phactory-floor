// What is looked up for a piece: the source of its yes, its branches in git, its session in ph, and by these where it stands.
use super::*;

/// Where a yes can be looked up.
enum Place<'a> {
    Ledger(&'a str),
    Card(&'a str),
    /// The year and the month, if they are there, and the day with its time.
    Log(&'a str, &'a str),
    /// A line of a file.
    Note(&'a str, usize),
}
fn place(s: &str) -> Option<Place<'_>> {
    let (kind, at) = s.split_once(' ')?;
    match kind {
        "ledger" if shaped(at, "0000-00-00 00:00:00") => Some(Place::Ledger(at)),
        "card" if at.chars().count() == 3 && at.chars().all(is_word) => Some(Place::Card(at)),
        "log" if shaped(at, "00 00:00") => Some(Place::Log("", at)),
        "log" if shaped(at, "0000-00-00 00:00") => Some(Place::Log(&at[..8], &at[8..])),
        "note" => at.rsplit_once(':').filter(|(f, n)| !f.is_empty() && !f.contains('\n') && digits(n)).map(|(f, n)| Place::Note(f, n.parse().unwrap_or(usize::MAX))),
        _ => None,
    }
}
/// The time of a line of the log, if it is of that month, day and time.
fn logged<'a>(l: &'a str, month: &str, at: &str) -> Option<&'a str> {
    let (t, rest) = l.strip_prefix("- ")?.split_at_checked(16)?;
    (shaped(t, "0000-00-00 00:00") && t.starts_with(month) && t.ends_with(at) && rest.starts_with(" UTC")).then_some(t)
}
/// Each entry of a list whose first line is one of these, with the lines below it.
pub fn entries(all: &str, is: impl Fn(&str) -> bool) -> Vec<String> {
    let (mut out, mut inside): (Vec<String>, bool) = (Vec::new(), false);
    for l in all.split('\n') {
        if l.starts_with("- ") {
            inside = is(l);
            if inside {
                out.push(l.into());
            }
        } else if let (true, Some(e)) = (inside, out.last_mut()) {
            *e += "\n";
            *e += l;
        }
    }
    out
}
/// Words without what does not matter: capitals, line breaks, and the signs that stand before a quote or an n where a text was written down in quotes.
pub fn flat(s: &str) -> String {
    let (mut out, mut all) = (String::new(), s.chars().peekable());
    while let Some(c) = all.next() {
        if c != '\\' {
            out.push(c);
            continue;
        }
        let mut n = 1;
        while all.next_if_eq(&'\\').is_some() {
            n += 1;
        }
        if all.next_if_eq(&'n').is_some() || all.peek() == Some(&'"') { out.push(' ') } else { out.extend(std::iter::repeat_n('\\', n)) }
    }
    split(&out.to_lowercase()).collect::<Vec<_>>().join(" ")
}
/// When a file was written.
pub fn written(p: &Path) -> Out<f64> {
    let t = fs::metadata(p).and_then(|m| m.modified()).map_err(disk(p))?;
    Ok(t.duration_since(std::time::UNIX_EPOCH).map_or(0.0, |d| d.as_secs_f64()))
}

/// A commit as a proof names it: its repository and its number.
pub fn commit(s: &str) -> Option<(String, &str)> {
    let (repo, sha) = s.strip_prefix("commit ")?.rsplit_once(' ')?;
    (!repo.is_empty() && !s.contains('\n') && (7..=40).contains(&sha.len()) && is_hex(sha)).then(|| (home(repo).to_string_lossy().into_owned(), sha))
}
pub fn is_page(s: &str) -> bool {
    s.strip_prefix("page http://").or_else(|| s.strip_prefix("page https://")).is_some_and(|p| !p.is_empty() && !p.contains(space))
}
fn is_in(repo: &str, sha: &str, main: &str) -> Out<bool> {
    Ok(git(Path::new(repo), &["merge-base", "--is-ancestor", sha, main], "")?.code == 0)
}
/// Why a commit is no proof, or nothing. One on a branch that nobody merged is none: approved work was lost that way.
fn in_main(repo: &str, sha: &str) -> Out<Option<String>> {
    let has = |words: &[&str]| git(Path::new(repo), words, "").map(|r| r.code == 0);
    if !has(&["cat-file", "-e", &format!("{sha}^{{commit}}")])? {
        return Ok(Some(format!("commit {repo} {sha} is not there")));
    }
    for main in ["main", "master", "origin/main", "origin/master"] {
        if has(&["rev-parse", "-q", "--verify", main])? {
            return Ok((!is_in(repo, sha, main)? && !is_in(repo, sha, &format!("origin/{main}"))?).then(|| format!("commit {sha} is not in {main} of {repo}")));
        }
    }
    Ok(Some(format!("{repo} has no main")))
}
/// Why this is no proof, or nothing.
pub fn proof(s: &str) -> Out<Option<String>> {
    if let Some((repo, sha)) = commit(s) {
        return in_main(&repo, sha);
    }
    if let Some(f) = s.strip_prefix("file ").filter(|f| (f.starts_with('/') && f.len() > 1 || f.starts_with("~/") && f.len() > 2) && !f.contains('\n')) {
        return Ok((!home(f).exists()).then(|| format!("{s} is not there")));
    }
    Ok((!is_page(s)).then(|| "a proof is as: commit REPO SHA, file /WHOLE/PATH, or page ADDRESS".into()))
}

/// What git says of a branch: its commit, whether it is ahead of main, merged into it, or has nothing of its own, and the commits that run here where these do not have it yet.
pub struct Branch(pub String, pub &'static str, Vec<String>);
/// The branches of a repository, and the commits of main itself.
pub struct Repo {
    pub branches: HashMap<String, Branch>,
    mains: HashSet<String>,
}
pub type Branches = Option<Rc<Repo>>;
/// Each branch of a repository, or nothing if there is no such repository. RUNNING are the commits of what runs on this Mac.
fn ask_branches(repo: &str, running: &[String]) -> Option<Repo> {
    const MAINS: [&str; 4] = ["refs/heads/main", "refs/heads/master", "refs/remotes/origin/main", "refs/remotes/origin/master"];
    let p = Path::new(repo);
    let words = |words: &[&str]| -> Vec<String> { git(p, words, "").map_or(Vec::new(), |r| split(&r.out).map(String::from).collect()) };
    let r = git(p, &["for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", MAINS[2], MAINS[3]], "").ok().filter(|r| r.code == 0)?;
    let at: Vec<(&str, &str)> = r.out.lines().filter_map(|l| l.split_once(' ')).collect();
    let mains: Vec<&str> = MAINS.into_iter().filter(|m| at.iter().any(|a| a.0 == *m)).collect();
    if mains.is_empty() {
        return None;
    }
    let merged = |into: &[&str]| {
        let into: Vec<String> = into.iter().map(|m| format!("--merged={m}")).collect();
        words(&[&["for-each-ref"], &into.iter().map(String::as_str).collect::<Vec<_>>()[..], &["--format=%(refname)", "refs/heads"]].concat())
    };
    // Every start of git takes its time, so it is asked 3 times for all branches, and the last 2 at once. Of what runs here it is asked twice more.
    let (there, own, (here, used)) = std::thread::scope(|s| {
        let there = s.spawn(|| merged(&mains).into_iter().collect::<HashSet<_>>());
        let own = s.spawn(|| words(&[&["rev-list", "--first-parent"], &mains[..]].concat()).into_iter().collect::<HashSet<_>>());
        let here = if running.is_empty() { Vec::new() } else { runs_of(repo, running).unwrap_or_default() };
        let used: HashSet<String> = if here.is_empty() { HashSet::new() } else { merged(&here.iter().map(String::as_str).collect::<Vec<_>>()).into_iter().collect() };
        (there.join().unwrap_or_default(), own.join().unwrap_or_default(), (here, used))
    });
    // A branch that stands on a commit of main itself has none of its own, or was only moved forward: that says nothing.
    let one = |(name, sha): (&str, &str)| {
        let short = name.strip_prefix("refs/heads/")?;
        let is = if !there.contains(name) { "ahead" } else if own.contains(sha) { "nothing" } else { "merged" };
        Some((short.to_string(), Branch(cut(sha, 10), is, if used.contains(name) { Vec::new() } else { here.clone() })))
    };
    let branches = at.into_iter().filter_map(one).collect();
    Some(Repo { branches, mains: own })
}
/// Whether a change of this file is one of the program. Tests and texts beside it have nothing to arrive, but the guide for cards is read by sessions as it lies here.
fn is_run(file: &str) -> bool {
    match file.split_once('/') {
        Some(("docs", "cards.md")) => true,
        Some((dir, _)) => !["checks", "tests", "tools", "docs", "adrs", "kb", ".github"].contains(&dir),
        None => !file.is_empty() && !file.ends_with(".md"),
    }
}
/// Whether a commit brings something for the program that is not in HERE, what runs. Only what its branch brought counts, and not what main had from others: that is all
/// below the newest commit of main itself (MAINS) that the branch stands on or took in.
fn to_run(repo: &str, sha: &str, here: &[String], mains: &HashSet<String>) -> bool {
    let here: Vec<&str> = here.iter().map(String::as_str).collect();
    let words = [&["-c", "core.quotepath=off", "log", "--topo-order", "--format=%x00%H %P", "--name-only", sha, "--not"], &here[..]].concat();
    let Some(r) = git(Path::new(repo), &words, "").ok().filter(|r| r.code == 0) else { return true };
    // Each commit with its parents and its files.
    let all: Vec<(&str, Vec<&str>, Vec<&str>)> = r.out.split('\0').skip(1).filter_map(|c| {
        let (head, files) = c.split_once('\n').unwrap_or((c, ""));
        let mut head = head.split(' ');
        Some((head.next()?, head.collect(), files.split('\n').collect()))
    }).collect();
    let parents: HashMap<&str, &Vec<&str>> = all.iter().map(|c| (c.0, &c.1)).collect();
    let mut others: Vec<&str> = match all.first() {
        Some(tip) if mains.contains(tip.0) => tip.1.iter().take(1).copied().collect(),
        _ => all.iter().map(|c| c.0).find(|c| mains.contains(*c)).into_iter().collect(),
    };
    let mut gone = HashSet::new();
    while let Some(c) = others.pop() {
        if let Some(more) = parents.get(c) && gone.insert(c) {
            others.extend(more.iter());
        }
    }
    all.iter().filter(|c| !gone.contains(c.0)).any(|c| c.2.iter().any(|f| is_run(f)))
}
/// Those commits of what runs here that are of this repository. None: nothing of it runs here.
fn runs_of(repo: &str, running: &[String]) -> Out<Vec<String>> {
    let running: Vec<&str> = running.iter().map(String::as_str).collect();
    Ok(split(&git(Path::new(repo), &[&["rev-list", "--no-walk", "--ignore-missing"], &running[..], &["--"]].concat(), "")?.out).map(String::from).collect())
}
/// The last part of a path.
fn name_of(repo: &str) -> String {
    Path::new(repo).file_name().unwrap_or_default().to_string_lossy().into_owned()
}
/// Each branch that a piece is built on: its repository and its name.
fn its_branches(w: &Piece) -> Vec<(&str, &str)> {
    w.get("branch").split(" | ").filter(|b| !b.is_empty()).map(|b| b.rsplit_once(' ').unwrap_or(("", b))).collect()
}

/// The sessions by their name, or nothing if ph does not say.
pub type Sessions = Option<Vec<(String, J)>>;
fn ask_sessions() -> Sessions {
    let r = ph(&["ls", "--json"], 600).ok().filter(|r| r.code == 0)?;
    let J::Arr(all) = json::whole(&r.out).ok()? else { return None };
    Some(all.into_iter().filter(|p| !p.get("exit").full()).map(|p| (say(p.get("pane")), p)).collect())
}

// macOS has it, so no crate is needed.
#[link(name = "z")]
unsafe extern "C" {
    fn gzopen(path: *const c_char, mode: *const c_char) -> *mut c_void;
    fn gzread(file: *mut c_void, to: *mut c_void, len: c_uint) -> c_int;
    fn gzclose(file: *mut c_void) -> c_int;
}
/// What is in a file, packed or not, as far as it can be read.
fn unpacked(p: &Path) -> Vec<u8> {
    let (mut all, mut part) = (Vec::new(), vec![0u8; 1 << 16]);
    let Ok(name) = CString::new(p.as_os_str().as_encoded_bytes()) else { return all };
    // SAFETY: both texts end with a 0, it writes at most as many bytes as the part has, and the file is closed once, after its last use.
    unsafe {
        let f = gzopen(name.as_ptr(), c"rb".as_ptr());
        if f.is_null() {
            return all;
        }
        loop {
            let n = gzread(f, part.as_mut_ptr().cast(), part.len() as c_uint);
            if n <= 0 {
                break;
            }
            all.extend_from_slice(&part[..n as usize]);
        }
        gzclose(f);
    }
    all
}
/// A line of ph's log that says a state: whose, since when, and which.
fn state_in(l: &[u8]) -> Option<(String, f64, bool)> {
    let l = String::from_utf8_lossy(l);
    // Most lines say none, and there are 200,000 of them on a day: they are left out before anything is read as JSON.
    if !l.contains("\"state\"") || l.contains("\"op\"") {
        return None;
    }
    let e = json::whole(l.trim_end()).ok()?;
    e.get("state").full().then(|| (say(e.get("pane")), number(e.get("t")) / 1000.0, e.get("state").str() == "working"))
}

impl Work {
    // ---- what can be looked up again

    pub fn ledger(&self) -> Out<String> {
        if_there(&self.ph.join("mandate-ledger.md"))
    }
    /// Their words: the older days, a file each in log/ (DAY is how its name begins, or all), and then log.md with the last ones. log.md is read first: a day that moves
    /// meanwhile is then there twice and not missed.
    pub fn chat(&self, day: impl Fn(&str) -> bool) -> Out<String> {
        let phantom = self.ph.join("phantom");
        let (last, mut all) = (if_there(&phantom.join("log.md"))?, Vec::new());
        for n in names_in(&phantom.join("log")).iter().filter(|n| n.len() == 13 && n.ends_with(".md") && day(&n[..n.len() - 3])) {
            all.push(loose(&phantom.join("log").join(n))?.trim_end_matches('\n').to_string());
        }
        all.push(last);
        Ok(all.join("\n"))
    }
    fn chat_of(&self, month: &str, at: &str) -> Out<String> {
        self.chat(|d| d.starts_with(month) && d.ends_with(&at[..2]))
    }
    fn note(&self, file: &str) -> PathBuf {
        self.ph.join("notes").join(home(file))
    }
    pub fn card(&self, short: &str) -> Option<J> {
        self.cards().into_iter().find(|c| c.get("short").str() == short)
    }
    /// Why this source of a yes does not hold, or nothing.
    pub fn source(&self, s: &str) -> Out<Option<String>> {
        let there = match place(s) {
            Some(Place::Ledger(at)) => self.ledger()?.contains(&format!("- {at} UTC")),
            Some(Place::Card(short)) => match self.card(short) {
                Some(c) if self.answer(&c).is_none() => return Ok(Some(format!("the answer on {s} cannot be read"))),
                c => c.is_some(),
            },
            Some(Place::Log(month, at)) => {
                let all = self.chat_of(month, at)?;
                let days: BTreeSet<&str> = all.split('\n').filter_map(|l| logged(l, month, at)).collect();
                if days.len() > 1 {
                    return Ok(Some(format!("{s} is there on {} days, say its month: {}", days.len(), days.iter().map(|d| format!("log {d}")).collect::<Vec<_>>().join(" or "))));
                }
                !days.is_empty()
            }
            Some(Place::Note(file, n)) => {
                let f = self.note(file);
                f.is_file() && loose(&f)?.split('\n').count() >= n
            }
            None => return Ok(Some("a source is as: ledger 2026-12-28 14:08:09, card dm7, log 2026-12-28 14:08, or note FILE:LINE".into())),
        };
        Ok((!there).then(|| format!("{s} is not there")))
    }
    /// A time in the log with its month, since log 28 14:08 is there again a month later.
    pub fn dated(&self, s: &str) -> Out<String> {
        let is_short = matches!(place(s), Some(Place::Log("", _)));
        Ok(if is_short && self.source(s)?.is_none() { format!("log {}", self.said_at(s)?) } else { s.into() })
    }
    /// All that they said at that place, which holds.
    fn words_at(&self, s: &str) -> Out<String> {
        let gone = || format!("{s} is not there");
        match place(s) {
            Some(Place::Ledger(at)) => entries(&self.ledger()?, |l| l.strip_prefix("- ").is_some_and(|l| l.starts_with(&format!("{at} UTC")))).into_iter().next().ok_or_else(gone),
            Some(Place::Log(month, at)) => Ok(entries(&self.chat_of(month, at)?, |l| logged(l, month, at).is_some()).join("\n")),
            Some(Place::Note(file, n)) => Ok(loose(&self.note(file))?.split('\n').skip(n.max(1) - 1).take(13).collect::<Vec<_>>().join("\n")),
            Some(Place::Card(short)) => {
                let c = self.card(short).ok_or_else(gone)?;
                let a = self.answer(&c).ok_or_else(gone)?;
                let asks: Vec<String> = c.get("asks").arr().iter().map(say).collect();
                let yes = format!("Yes: {} {} {}", c.get("yes").str(), c.get("enter").str(), asks.join(" "));
                let said = ["comments", "whole", "before"].iter().flat_map(|k| a.get(k).arr()).filter(|x| is_sent(x)).map(|x| x.get("text").str());
                let picks = answers(&a).into_iter().chain(a.get("past").arr()).filter(|x| is_sent(x) && !is_no(x)).map(|_| yes.as_str());
                Ok(said.chain(picks).collect::<Vec<_>>().join("\n"))
            }
            None => Err(gone()),
        }
    }
    /// Why these are not their words there, or why that source does not hold. Parts of them with ... between are all looked for.
    pub fn unfounded(&self, words: &str, s: &str) -> Out<Option<String>> {
        if let Some(why) = self.source(s)? {
            return Ok(Some(why));
        }
        let words = flat(words).replace('\u{2026}', "...");
        let mut parts = words.split("...").map(|p| p.trim_matches(space)).filter(|p| !p.is_empty()).peekable();
        if parts.peek().is_none() {
            return Ok(Some("there are no words in it".into()));
        }
        let there = flat(&self.words_at(s)?);
        Ok(parts.find(|p| !there.contains(*p)).map(|p| format!("the words \"{}\" do not stand in {s}", cut(p, 60))))
    }
    /// When they said it, by the source and not by when somebody wrote it down here.
    pub fn said_at(&self, s: &str) -> Out<String> {
        Ok(match place(s) {
            Some(Place::Ledger(at)) => at[..16].into(),
            Some(Place::Log(month, at)) => self.chat_of(month, at)?.split('\n').find_map(|l| logged(l, month, at)).unwrap_or("").into(),
            Some(Place::Note(file, _)) => stamp(written(&self.note(file))?),
            Some(Place::Card(short)) => {
                let a = self.card(short).and_then(|c| self.answer(&c)).unwrap_or(J::Null);
                let sent = answers(&a).into_iter().chain(["past", "comments", "whole"].iter().flat_map(|k| a.get(k).arr())).filter(|x| is_sent(x)).map(|x| number(x.get("sent")));
                sent.max_by(f64::total_cmp).map_or(String::new(), stamp)
            }
            None => String::new(),
        })
    }

    // ---- git

    /// The commits of what runs on this Mac: ph and its parts as ph says them, and the Floor by the first line of what it shows. Older ones say none.
    fn running(&self) -> &[String] {
        self.running.get_or_init(|| {
            let floor = loose(&self.board.join(".shown.txt")).unwrap_or_default();
            let all = format!("{} {}", ask_ph(&[("op", "version")]), floor.split('\n').next().unwrap_or(""));
            all.split(|c| !is_word(c)).filter(|w| w.len() == 40 && is_hex(w)).map(String::from).collect()
        })
    }
    /// Why the commit of a proof has not arrived on this Mac, or nothing. What is no commit, or of a repository of which nothing runs here, has nothing to arrive.
    pub fn not_in_use(&self, what: &str) -> Out<Option<String>> {
        let Some((repo, sha)) = commit(what).filter(|_| !self.running().is_empty()) else { return Ok(None) };
        let here = runs_of(&repo, self.running())?;
        if here.is_empty() || !self.to_run(&repo, sha, &here) {
            return Ok(None);
        }
        Ok(here.first().map(|h| format!("it is finished and not in use: {} here is still at {}, without {sha}", name_of(&repo), cut(h, 10))))
    }
    pub fn branches(&self, repo: &str) -> Branches {
        if let Some(b) = self.branches.borrow().get(repo) {
            return b.clone();
        }
        let b = ask_branches(repo, self.running()).map(Rc::new);
        self.branches.borrow_mut().insert(repo.into(), b.clone());
        b
    }
    fn to_run(&self, repo: &str, sha: &str, here: &[String]) -> bool {
        let key = (repo.to_string(), sha.to_string());
        if let Some(is) = self.to_run.borrow().get(&key) {
            return *is;
        }
        let (there, none) = (self.branches(repo), HashSet::new());
        let is = to_run(repo, sha, here, there.as_ref().map_or(&none, |r| &r.mains));
        self.to_run.borrow_mut().insert(key, is);
        is
    }
    /// What git says of its branches: a word, and what it goes by.
    pub fn built(&self, w: &Piece) -> (&'static str, String) {
        let (its, mut ahead, mut merged, mut last) = (its_branches(w), Vec::new(), true, String::new());
        for (repo, name) in &its {
            if repo.is_empty() {
                return ("unknown", format!("its page names no repository for the branch {name}"));
            }
            let Some(there) = self.branches(repo) else { return ("unknown", format!("{repo} cannot be read, or has no main")) };
            let Some(Branch(sha, is, _)) = there.branches.get(*name) else { return ("unknown", format!("there is no branch {name} in {repo}")) };
            if *is == "ahead" {
                ahead.push(format!("{name} of {}", name_of(repo)));
            }
            merged &= *is == "merged";
            last = format!("commit {repo} {sha}");
        }
        if !ahead.is_empty() { ("ahead", ahead.join(", ")) } else if merged && !its.is_empty() { ("merged", last) } else { ("", String::new()) }
    }
    /// What runs here in place of its branches, all of which are in main. Nothing if they are in use, or nothing of them runs here.
    fn waits_for_use(&self, w: &Piece) -> Option<String> {
        its_branches(w).into_iter().find_map(|(repo, name)| {
            let there = self.branches(repo)?;
            let Branch(sha, is, old) = there.branches.get(name)?;
            let at = old.first().filter(|_| *is != "ahead" && self.to_run(repo, sha, old))?;
            Some(format!("{} here is still at {}", name_of(repo), cut(at, 10)))
        })
    }

    // ---- what ph knows by itself

    pub fn sessions(&self) -> &Sessions {
        self.sessions.get_or_init(ask_sessions)
    }
    /// What ph says of this session, if it is there.
    pub fn session(&self, pane: &str) -> Option<&J> {
        self.sessions().iter().flatten().rfind(|p| !pane.is_empty() && p.0 == pane).map(|p| &p.1)
    }
    /// The files of ph's log, back over two weeks, the oldest first. Only today is in log.jsonl; each day before has a file of its own, by UTC, and is packed a moment after.
    fn days_of_log(&self) -> Vec<PathBuf> {
        let (first, names) = (cut(&stamp(self.now - 14.0 * 86400.0), 10), names_in(&self.ph));
        let mut days: BTreeMap<String, &String> = BTreeMap::new();
        // One that is not packed yet is whole, and the other may not be.
        for end in [".jsonl.gz", ".jsonl"] {
            days.extend(names.iter().filter(|n| n.starts_with("log-") && n.ends_with(end)).map(|n| (n.chars().skip(4).take(10).collect(), n)));
        }
        days.range(first..).map(|(_, n)| self.ph.join(n)).collect()
    }
    /// When the state of a session changed, and whether it worked from then on. The log is long, so it is read once for all of them.
    fn log_of(&self, pane: &str) -> &[(f64, bool)] {
        let all = self.log.get_or_init(|| {
            // Before the days are listed: what ph moves meanwhile is then read twice and not missed.
            let today = fs::read(self.ph.join("log.jsonl")).unwrap_or_default();
            let mut out: HashMap<String, Vec<(f64, bool)>> = HashMap::new();
            let states = |all: Vec<u8>| all.split(|b| *b == b'\n').filter_map(state_in).collect::<Vec<_>>();
            let days = self.days_of_log();
            // Each day is read beside the others.
            let read = std::thread::scope(|s| {
                let days: Vec<_> = days.iter().map(|p| s.spawn(move || states(unpacked(p)))).chain([s.spawn(move || states(today))]).collect();
                days.into_iter().flat_map(|d| d.join().unwrap_or_default()).collect::<Vec<_>>()
            });
            for (pane, t, works) in read {
                out.entry(pane).or_default().push((t, works));
            }
            out.values_mut().for_each(|v| v.sort_by(|a, b| a.0.total_cmp(&b.0)));
            out
        });
        all.get(pane).map_or(&[], Vec::as_slice)
    }
    /// When its state changed last. The log is read from its end, day by day, up to the first line that says it.
    fn rests_since(&self, pane: &str) -> Option<f64> {
        let sign = format!("\"{pane}\"");
        let last = |all: Vec<u8>| {
            let is = |l: &&[u8]| l.windows(sign.len()).any(|w| w == sign.as_bytes());
            all.rsplit(|b| *b == b'\n').filter(is).filter_map(state_in).find(|s| s.0 == pane && s.1 <= self.now).map(|s| s.1)
        };
        let today = fs::read(self.ph.join("log.jsonl")).unwrap_or_default();
        last(today).or_else(|| self.days_of_log().iter().rev().find_map(|p| last(unpacked(p))))
    }
    /// How long its session was in a turn since it has the piece, and how long not, in minutes.
    pub fn took(&self, w: &Piece) -> (i64, i64) {
        let from = when(w.get("started")).unwrap_or(self.now);
        let (mut work, mut at, mut busy) = (0.0, from, false);
        for &(t, works) in self.log_of(w.get("session")).iter().take_while(|l| l.0 <= self.now) {
            if t > at {
                work += if busy { t - at } else { 0.0 };
                at = t;
            }
            busy = works;
        }
        work += if busy { self.now - at } else { 0.0 };
        let minutes = |s: f64| (s / 60.0).round_ties_even() as i64;
        (minutes(work), minutes(self.now - from - work).max(0))
    }

    // ---- where it stands

    /// Whether the session P is at this one of its pieces: yes, no, or nothing if it does not say. What it asks counts before what it says it is doing.
    fn is_at(&self, w: &Piece, p: &J, all: &[Piece]) -> Option<bool> {
        let open: Vec<&str> = all.iter().filter(|x| x.get("session") == w.get("session") && x.is_open()).map(Piece::id).collect();
        let unread = self.unread.borrow();
        for words in [or_nothing(p.get("needs")), or_nothing(p.get("about"))] {
            // In 'aa2: waits for bb2' it is at aa2.
            for part in [&words[..waits_for(&words).map_or(words.len(), |w| w.0)], &words] {
                let said: Vec<&str> = open.iter().copied().chain(unread.keys().map(String::as_str)).filter(|i| stands(part, i)).collect();
                if !said.is_empty() {
                    return Some(said.contains(&w.id()));
                }
            }
        }
        (open == [w.id()]).then_some(true)
    }
    /// Where it is, and by what. The first source that says something counts, and the order is in .github/adrs/002.
    fn standing(&self, w: &Piece, floor: &[J], all: &[Piece]) -> (&'static str, String) {
        if !w.is_open() {
            return (w.state, String::new());
        }
        if let Some(c) = floor.iter().find(|c| c.get("state").str() == "open" && is_named(c, w)) {
            return ("waits for the host user", format!("card {}", say(c.get("short"))));
        }
        let (who, (word, what)) = (w.get("session"), w.last_word());
        let is_open = |id: &str| all.iter().any(|x| x.is_open() && x.id() == id);
        let mut held = match what.strip_prefix("run ") {
            Some(run) if word == "waits" => Some(("waits for a test run", run.to_string())),
            _ => (word == "waits" && is_open(what)).then(|| ("waits for another piece", what.to_string())),
        };
        let done = word == "done";
        let after = (is_open(w.get("after")) && !done).then(|| ("waits for another piece", w.get("after").to_string()));
        // A report of the one who has it now: what stands before the last 'given' is of another.
        let mut fresh = false;
        for (at, rest) in w.reports.iter().filter_map(|r| stamped(r)).filter(|r| shaped(r.0, "0000-00-00 00:00")) {
            if starts_with_word(rest, "given") {
                fresh = false;
            } else if ["going", "review", "question", "piece", "checked", "failed"].iter().any(|w| starts_with_word(rest, w)) {
                fresh = fresh || when(at).is_some_and(|t| (0.0..=1200.0).contains(&(self.now - t)));
            }
        }
        if !who.is_empty() && self.sessions().is_none() {
            return ("unknown", "ph does not say what its session does".into());
        }
        let p = self.session(who);
        let (mut at, mut asks) = (None, false);
        if let Some(p) = p {
            let works = p.get("state").str() == "working";
            (asks, at) = (p.get("state").str() == "blocked" || p.get("needs").full(), self.is_at(w, p, all));
            if asks && at == Some(true) {
                return ("waits for the host user", format!("{who} asks"));
            }
            if works && at == Some(true) {
                return ("at work", who.into());
            }
            if at == Some(true) && held.is_none() {
                let about = one_line(&or_nothing(p.get("about")));
                held = waits_for(&about).map(|w| &about[w.1..]).filter(|f| !f.is_empty() && !f.starts_with(w.id())).map(|f| ("waits", cut(f, 80)));
            }
            if works && at.is_none() && !done && held.is_none() && !fresh {
                return ("unknown", format!("{who} works, has several pieces and names none of them in ph about"));
            }
        }
        let finished = |why: &str| self.waits_for_use(w).map_or_else(|| ("to be ended", why.to_string()), |old| ("not in use", old));
        // What is true now counts before what was said once.
        let (git, by) = self.built(w);
        match git {
            "unknown" => return ("unknown", by),
            "merged" => return finished("its branch is in main"),
            _ => {}
        }
        if asks && at.is_none() && !done {
            return ("waits for the host user", format!("{who} asks, and does not say about which piece"));
        }
        if !who.is_empty() && p.is_none() && git != "ahead" && !done && !w.get("yes").is_empty() {
            return ("stands still", format!("{who} was closed"));
        }
        if let Some(held) = held.filter(|_| p.is_some() || who.is_empty()) {
            return held;
        }
        if git == "ahead" {
            return after.unwrap_or(("waits for a merge", by));
        }
        if done {
            return finished(&format!("{who} said done"));
        }
        if w.get("yes").is_empty() {
            return ("needs a card", String::new());
        }
        if who.is_empty() {
            return ("next", String::new());
        }
        if let Some(after) = after {
            return after;
        }
        if fresh {
            return ("at work", who.into());
        }
        if at == Some(false) {
            return ("stands still", format!("{who} is at another piece"));
        }
        match self.rests_since(who).map(|t| ((self.now - t) / 60.0).round_ties_even() as i64) {
            None => ("unknown", format!("ph has no word on when {who} went to rest")),
            // It has just ended a turn, and says that it is at this one.
            Some(m) if at == Some(true) && m <= 20 => ("at work", who.into()),
            Some(m) if m < 60 => ("stands still", format!("{who} rests for {m} min")),
            Some(m) => ("stands still", format!("{who} rests for {} h", m / 60)),
        }
    }
    /// It has begun, and no open session has it. With an open card the host user has it, and if ph does not answer nobody knows.
    pub fn lost(&self, w: &Piece, floor: &[J]) -> bool {
        let who = w.get("session");
        let begun = w.is_open() && (!who.is_empty() || !w.get("branch").is_empty() || w.last_word().0 == "done");
        begun && (who.is_empty() || self.sessions().is_some() && self.session(who).is_none()) && !floor.iter().any(|c| c.get("state").str() == "open" && is_named(c, w))
    }
    /// The command that ends it, with what can be looked up filled in.
    fn ending(&self, w: &Piece) -> String {
        let (is, by) = self.built(w);
        format!("ph work end {} {} WHO", w.id(), if is == "merged" { quoted(&by) } else { "PROOF".into() })
    }
    /// Each piece with all that is looked up for it, or ONLY these, and then without the times, which take the whole log. They are in the order of the list.
    pub fn rows(&self, only: Option<&[String]>, all: &[Piece]) -> Vec<J> {
        let floor = self.cards();
        let those: Vec<&Piece> = all.iter().filter(|w| only.is_none_or(|o| o.iter().any(|i| i == w.id()))).collect();
        // ph and the repositories are asked side by side, and what each of them says is kept.
        let repos: BTreeSet<&str> = those.iter().filter(|w| w.is_open()).flat_map(|w| its_branches(w)).map(|b| b.0).filter(|r| !r.is_empty()).collect();
        std::thread::scope(|s| {
            let sessions = self.sessions.get().is_none().then(|| s.spawn(ask_sessions));
            let running = self.running();
            let asked: Vec<_> = repos.iter().map(|r| (*r, s.spawn(move || ask_branches(r, running)))).collect();
            self.branches.borrow_mut().extend(asked.into_iter().map(|(r, t)| (r.to_string(), t.join().ok().flatten().map(Rc::new))));
            sessions.map(|t| self.sessions.set(t.join().unwrap_or_default()))
        });
        // And so is each branch that is in main and not in what runs here, since there are many of these between 2 builds.
        let kept = self.branches.borrow();
        std::thread::scope(|s| {
            let mut asked = BTreeMap::new();
            for (repo, name) in those.iter().filter(|w| w.is_open()).flat_map(|w| its_branches(w)) {
                let Some(there) = kept.get(repo).and_then(|r| r.as_deref()) else { continue };
                let Some(Branch(sha, is, old)) = there.branches.get(name) else { continue };
                if *is != "ahead" && !old.is_empty() {
                    asked.entry((repo, sha)).or_insert_with(|| s.spawn(move || to_run(repo, sha, old, &there.mains)));
                }
            }
            self.to_run.borrow_mut().extend(asked.into_iter().filter_map(|((r, sha), t)| Some(((r.to_string(), sha.clone()), t.join().ok()?))));
        });
        let list = if_there(&self.work.join("priority.md")).unwrap_or_default();
        let places: HashMap<&str, usize> = placed(&list).into_iter().map(|p| p.1).zip(0..).collect();
        let place = |w: &Piece| if places.is_empty() { w.order() } else { places.get(w.id()).copied().unwrap_or(places.len()) as i64 };
        let mut out: Vec<(Option<usize>, i64, J)> = those.iter().map(|w| {
            let r = self.looked_up(w, only.is_none(), &floor, all);
            (PLACES.iter().position(|p| *p == r.get("is").str()), place(w), r)
        }).collect();
        out.sort_by_key(|r| (r.0, r.1));
        out.into_iter().map(|r| r.2).collect()
    }
    fn looked_up(&self, w: &Piece, times: bool, floor: &[J], all: &[Piece]) -> J {
        let (is, by) = self.standing(w, floor, all);
        let kept = |k: &str| if w.get(k).is_empty() { J::Int("0".into()) } else { text(w.get(k)) };
        let (took, rest) = if times && w.state == "going" && !w.get("started").is_empty() {
            let (took, rest) = self.took(w);
            (J::Int(took.to_string()), J::Int(rest.to_string()))
        } else {
            (kept("took"), kept("rest"))
        };
        let (step, lost, after) = (self.step_of(w, floor), self.lost(w, floor), w.get("after"));
        let ready = is == "next" && (after.is_empty() || all.iter().any(|x| x.id() == after && !x.is_open()));
        let mut r = J::Obj(HEAD.iter().map(|k| (k.to_string(), text(w.get(k)))).collect());
        r.set("project", text(or(w.get("project"), &w.folder)));
        r.set("state", text(w.state));
        r.set("step", text(step));
        r.set("checked", text(if !w.pieces.is_empty() && step == "Verification" { format!("{} of {}", w.passed(), w.pieces.len()) } else { String::new() }));
        r.set("is", text(is));
        r.set("by", text(by.as_str()));
        r.set("lost", J::Bool(lost));
        r.set("at", J::Bool(w.is_open() && self.session(w.get("session")).is_some_and(|p| self.is_at(w, p, all) == Some(true))));
        r.set("card", text(by.strip_prefix("card ").unwrap_or("")));
        r.set("end", text(if is == "to be ended" { self.ending(w) } else { String::new() }));
        r.set("took", took);
        r.set("rest", rest);
        r.set("last", text(one_line(w.reports.last().map_or("", String::as_str)).chars().skip(17).collect::<String>()));
        r.set("ready", J::Bool(ready));
        r.set("says", text(in_words(w, is, &by, lost, ready)));
        r
    }
    /// A row for each page that cannot be read, as the Floor takes them: it shows them under unknown.
    pub fn unread_rows(&self) -> Vec<J> {
        let row = |(id, why): (&String, &String)| {
            let mut r = J::Obj(HEAD.iter().map(|k| (k.to_string(), text(""))).collect());
            let says = format!("Stopped, {why}");
            for (k, v) in [("id", id.as_str()), ("title", "Its page cannot be read"), ("state", ""), ("step", ""), ("checked", ""), ("is", "unknown"), ("by", why), ("says", &says)] {
                r.set(k, text(v));
            }
            let (none, nil) = (J::Bool(false), J::Int("0".into()));
            for (k, v) in [("lost", none.clone()), ("at", none.clone()), ("card", text("")), ("end", text("")), ("took", nil.clone()), ("rest", nil), ("last", text("")), ("ready", none)] {
                r.set(k, v);
            }
            r
        };
        self.unread.borrow().iter().filter(|p| is_short(p.0)).map(row).collect()
    }
}

/// The states that everybody reads: Running, Waits for, You, Ready, Stopped, Nobody has it, Finished but not in use, and Done. What has no yes yet is a You without
/// a card, what still needs its end is Running, and what nobody can tell is Stopped with the reason: nobody is known to be on it.
fn in_words(w: &Piece, is: &str, by: &str, lost: bool, ready: bool) -> String {
    let who = w.get("session");
    if lost {
        let closed = if who.is_empty() { String::new() } else { format!("{who} was closed") };
        let more = match is {
            "to be ended" => "its proof is still to come".into(),
            "not in use" => format!("finished, not in use: {by}"),
            "waits for a merge" => format!("waits for a merge, {by}"),
            "waits for another piece" => format!("waits for {by}"),
            "needs a card" => "it has no yes".into(),
            "next" => String::new(),
            _ if by == closed => String::new(),
            _ => by.into(),
        };
        return format!("Nobody has it{}{}", if closed.is_empty() { String::new() } else { format!(", {closed}") }, if more.is_empty() { String::new() } else { format!(": {more}") });
    }
    match is {
        "not in use" => format!("Finished, not in use: {by}"),
        "at work" => format!("Running {by}"),
        "to be ended" => format!("{}, its proof is still to come", format!("Running {who}").trim_end()),
        "waits for the host user" => format!("You, {by}"),
        "needs a card" => "You".into(),
        "waits for a test run" => format!("Waits for a test run, {by}"),
        "waits for a merge" => format!("Waits for a merge, {by}"),
        "waits for another piece" | "waits" => format!("Waits for {by}"),
        "next" if ready => "Ready".into(),
        "next" => format!("Waits for {}", w.get("after")),
        "done" => "Done".into(),
        "dropped" => "Dropped".into(),
        _ => format!("Stopped, {by}"),
    }
}
/// Where "wait for" or "waits for" begins in it as words of their own, and where what it waits for does.
fn waits_for(s: &str) -> Option<(usize, usize)> {
    ["wait for ", "waits for "].iter().filter_map(|w| s.match_indices(w).map(|m| m.0).find(|i| !s[..*i].chars().next_back().is_some_and(is_word)).map(|i| (i, i + w.len()))).min()
}

#[cfg(test)]
mod tests {
    use super::*;

    const DAY: f64 = 86400.0;
    /// A folder of ph with only its log, as 14 days write it.
    struct Logs {
        w: Work,
        at: PathBuf,
    }
    impl Logs {
        fn new(name: &str) -> Logs {
            let at = Path::new(env!("CARGO_MANIFEST_DIR")).join("tmp/logs").join(format!("{}-{name}", std::process::id()));
            fs::create_dir_all(&at).unwrap();
            let mut w = Work::at(at.join("phantom/floor"));
            (w.ph, w.now) = (at.clone(), 1_798_440_000.0);
            Logs { w, at }
        }
        /// The line that says it, so many days ago and so many seconds later.
        fn line(&self, ago: f64, state: &str, more: f64) -> String {
            format!("{{\"pane\": \"shop\", \"state\": \"{state}\", \"t\": {}}}\n", ((self.w.now - ago * DAY + more) * 1000.0) as i64)
        }
        fn day(&self, ago: f64, end: &str) -> PathBuf {
            self.at.join(format!("log-{}.jsonl{end}", cut(&stamp(self.w.now - ago * DAY), 10)))
        }
        fn pack(&self, ago: f64, all: &str) {
            let p = self.day(ago, "");
            fs::write(&p, all).unwrap();
            assert!(std::process::Command::new("/usr/bin/gzip").arg("-f").arg(&p).status().unwrap().success());
        }
        fn today(&self, all: impl AsRef<[u8]>) {
            fs::write(self.at.join("log.jsonl"), all).unwrap();
        }
        /// Whether it worked from each change on. Read from its end the log has the same last one.
        fn works(&mut self) -> Vec<bool> {
            self.w.log = OnceCell::new();
            let all = self.w.log_of("shop").to_vec();
            assert_eq!(self.w.rests_since("shop"), all.iter().map(|l| l.0).max_by(f64::total_cmp));
            all.into_iter().map(|l| l.1).collect()
        }
    }
    impl Drop for Logs {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.at);
        }
    }

    /// Only today is in log.jsonl: each day before has a file of its own, packed or not yet, and one that is broken takes no other with it.
    #[test]
    fn the_log_of_all_days_is_read() {
        let mut l = Logs::new("days");
        assert!(l.works().is_empty(), "no log at all is no fault");
        l.today(l.line(0.0, "done", 0.0));
        assert_eq!(l.works(), [false]);
        l.pack(3.0, &l.line(3.0, "working", 0.0));
        l.pack(2.0, &l.line(2.0, "idle", 0.0));
        assert_eq!(l.works(), [true, false, false], "the oldest first");
        fs::write(l.day(1.0, ""), l.line(1.0, "working", 0.0)).unwrap();
        assert_eq!(l.works(), [true, false, true, false], "a day that is not packed yet");
        fs::write(l.day(1.0, ".gz"), b"\x1f\x8b half").unwrap();
        assert_eq!(l.works(), [true, false, true, false], "it is taken when both are there");
        fs::remove_file(l.day(1.0, "")).unwrap();
        assert_eq!(l.works(), [true, false, false], "one that breaks off");
        fs::write(l.day(1.0, ".gz"), [&b"\x1f\x8b\x08\0\0\0\0\0\0\x03"[..], &[0xff; 30]].concat()).unwrap();
        l.today([b"{\"cut\": \"\xe2\x82\n", l.line(0.0, "done", 0.0).as_bytes()].concat());
        assert_eq!(l.works(), [true, false, false], "one that is broken inside, and a line that is cut inside a letter");
        l.pack(1.0, &l.line(1.0, "working", 0.0));
        l.today(l.line(1.0, "working", 0.0) + &l.line(0.0, "done", 0.0));
        assert_eq!(l.works(), [true, false, true, true, false], "what is moved while it is read");
        l.pack(40.0, &l.line(40.0, "working", 0.0));
        assert_eq!(l.works().len(), 5, "a day long ago is not read");
    }
    #[test]
    fn a_turn_over_the_edge_of_two_days_has_its_whole_length() {
        let l = Logs::new("edge");
        l.pack(3.0, &l.line(3.0, "working", 0.0));
        l.pack(2.0, &l.line(3.0, "idle", 5400.0));
        let mut w = Piece::default();
        w.set("session", "shop");
        w.set("started", stamp(l.w.now - 3.0 * DAY));
        assert_eq!(l.w.took(&w).0, 90);
    }
}

//! The board without a terminal, for checks: the real App, its real loop and the real store.py, with made-up cards. The terminal is a stand-in that
//! gives the keys and says it is gone once they are through, so that `run` comes back. Time stands still but for the pauses of the board, which are
//! jumped over (src/clock.rs). ph is a socket that answers as the real one does (ground/ph.rs), and nothing here starts `open`, `pbpaste` or the
//! real ph. Not here: the thread `waiting`, which asks ph each 4 seconds, and the pictures of the page, which nobody reads.
//!
//! `cargo test -- --test-threads=1`, since the first check sets the environment. The board has one clock and one folder for a process, so within one
//! the checks go one after the other. For more at once start the program several times, each with its own filter. The time of day is the real one,
//! with what was jumped over: no check may count on it.
#![allow(dead_code)] // Each way in uses its own part of it.
mod any;

use super::*;
pub use ph::How;
use ph::Ph;
use std::ffi::OsStr;
use std::os::unix::fs::PermissionsExt;
use std::sync::{Mutex, MutexGuard, OnceLock};

mod ph;

/// So long the board goes on after a key. A page opens in 190 ms, and then a card must have stood for 300 before the next key answers it (STOOD).
const PAUSE: u64 = 700;
/// The signs of ph for a C-a that is on and one that is over. For a letter after it the sign is its number.
const LIT_UP: u32 = 1;
const DARK: u32 = 0;
/// So long ph waits for that letter.
const GLOWS: Duration = Duration::from_secs(5);

/// The terminal: what is still to be typed, and until when it stays.
pub struct Tty {
    pub keys: VecDeque<In>,
    end: Instant,
    size: Size,
    /// When C-a came. ph keeps it and what follows for itself, and says by signs of its own what the board may have of it.
    prefix: Option<Instant>,
    pending: Arc<AtomicUsize>,
    /// Something was at work at the last look, and for how many looks of a millisecond.
    worked: bool,
    slept: usize,
    /// All that was drawn, as a terminal gets it.
    pub out: String,
    /// What it was asked to run in place of the board. Nothing is run.
    pub lent: Vec<String>,
}

impl Tty {
    pub fn open() -> std::io::Result<Tty> {
        Err(std::io::ErrorKind::Unsupported.into())
    }
    pub fn write(&mut self, s: &str) {
        self.out += s;
    }
    pub fn ask(&mut self) -> (Size, bool) {
        (self.size, true)
    }
    /// One at a time, as somebody types.
    pub fn events(&mut self) -> Vec<In> {
        let Some(k) = self.keys.pop_front() else { return Vec::new() };
        if !asks::one() {
            return vec![k];
        }
        let letters = place_of_ours().ph.lock().unwrap().letters.clone();
        let sign = |n: u32| if letters.is_empty() { Vec::new() } else { vec![In::Key(format!("\x1b[9{n:03}~"))] };
        match (self.prefix.take(), &k) {
            (None, In::Key(c)) if c == "\x01" => {
                self.prefix = Some(Instant::now());
                sign(LIT_UP)
            }
            // What follows and is no letter of the board is a command of ph, and never comes here.
            (Some(_), In::Key(c)) => sign(c.chars().next().filter(|l| c.chars().count() == 1 && letters.contains(*l)).map_or(DARK, u32::from)),
            (prefix, _) => {
                self.prefix = prefix;
                vec![k]
            }
        }
    }
    pub fn lend(&mut self, command: &str) -> std::io::Result<std::process::ExitStatus> {
        self.lent.push(command.into());
        Ok(Default::default())
    }
    pub fn wait(&mut self, ms: i32) -> bool {
        if self.keys.is_empty() && self.prefix.is_some_and(|t| t.elapsed() >= GLOWS) {
            self.prefix = None;
            self.keys.push_back(In::Key(format!("\x1b[9{DARK:03}~")));
        }
        if !self.keys.is_empty() {
            return true;
        }
        assert!(!clock::fell(), "a helper of the board has panicked, its words stand above");
        // What is on its way to a file or to ph comes first, and 1 more turn takes in what came of it.
        // Who waits to try an answer again keeps `pending` up while it sleeps, and time must go on for it.
        let writes = self.pending.load(Relaxed) > clock::asleep();
        let works = writes || clock::busy() || FRESH.load(Relaxed);
        let goes = works || self.worked || Instant::now() < self.end;
        self.worked = works;
        self.slept = if works { self.slept + 1 } else { 0 };
        assert!(self.slept < 60_000, "something of the board is at work for a minute");
        if goes {
            clock::over(ms, works);
        }
        goes
    }
}

/// The folder of this process, and ph's socket in it.
struct Place {
    at: PathBuf,
    ph: Arc<Mutex<Ph>>,
    /// Where store.py and work.py are played (checks/fast.py).
    fast: PathBuf,
}

fn place_of_ours() -> &'static Place {
    static P: OnceLock<Place> = OnceLock::new();
    P.get_or_init(|| {
        let at = Path::new(env!("CARGO_MANIFEST_DIR")).join("tmp/ground").join(std::process::id().to_string());
        // One that was cut off left its folder, and after a restart of the Mac the same numbers come again.
        let _ = std::fs::remove_dir_all(&at);
        let bin = at.join("bin");
        for d in ["bin", "home", "t"] {
            std::fs::create_dir_all(at.join(d)).unwrap();
        }
        // checks/fast.py has a server for all of them. Without it this process gets one of its own, while HOME is still the real one: python3 may be a script.
        let fast = std::env::var_os("FLOOR_FAST").map_or_else(
            || {
                let s = at.join("py");
                let mut p = std::process::Command::new("python3").args(["checks/fast.py", "serve"]).arg(&s).current_dir(env!("CARGO_MANIFEST_DIR")).spawn().unwrap();
                while !s.exists() {
                    assert!(p.try_wait().unwrap().is_none(), "checks/fast.py has ended, its words stand above");
                    std::thread::sleep(Duration::from_millis(2));
                }
                s
            },
            PathBuf::from,
        );
        // ph says which sessions there are, and keeps what they are told. All else it does not know.
        let ph = format!("#!/bin/sh\n[ \"$1\" = ls ] && exec cat '{0}/ls.json'\n[ \"$1\" = tell ] && {{ printf '%s|' \"$@\"; echo; }} >> '{0}/tells' && exit\nexit 1\n", at.display());
        for (f, does) in [("ph", ph.as_str()), ("open", "#!/bin/sh\nexit 1\n"), ("pbpaste", "#!/bin/sh\nexit 1\n")] {
            std::fs::write(bin.join(f), does).unwrap();
            std::fs::set_permissions(bin.join(f), std::fs::Permissions::from_mode(0o755)).unwrap();
        }
        let path = format!("{}:/usr/bin:/bin", bin.display());
        let gone: Vec<_> = std::env::vars_os().map(|v| v.0).filter(|k| k.to_str().is_some_and(|k| ["PH_", "BOARD_", "WORK_", "XDG_"].iter().any(|p| k.starts_with(p)))).collect();
        // SAFETY: the first check does this before it starts anything, and the others wait for it.
        unsafe {
            gone.iter().for_each(|k| std::env::remove_var(k));
            for (k, v) in [("PATH", OsStr::new(&path)), ("HOME", at.join("home").as_os_str()), ("TMPDIR", at.join("t").as_os_str()), ("BOARD_STATE", at.join("state").as_os_str())] {
                std::env::set_var(k, v);
            }
            for (k, v) in [("PH_BIN", bin.join("ph")), ("PH_VIEW_OPEN", bin.join("open")), ("PH_SOCK", at.join("s")), ("PH_ASKS", at.join("asks.json")), ("PH_NOTES", at.join("notes"))] {
                std::env::set_var(k, v);
            }
        }
        let ph = Arc::new(Mutex::new(Ph::new(&at)));
        let (p, l) = (ph.clone(), std::os::unix::net::UnixListener::bind(at.join("s")).expect("the path of the socket is too long"));
        std::thread::spawn(move || {
            use std::io::Read;
            for mut c in l.incoming().flatten() {
                let (mut head, mut all) = ([0; 5], Vec::new());
                if c.read_exact(&mut head).is_ok() && (&mut c).take(u32::from_be_bytes([head[1], head[2], head[3], head[4]]).into()).read_to_end(&mut all).is_ok() {
                    // Where it says nothing the connection just ends. The board would wait 3 s for the real one, and does the same after both.
                    let said = p.lock().unwrap().hears(&String::from_utf8_lossy(&all));
                    if let Some(r) = said {
                        let _ = c.write_all(&[b"J".as_slice(), &(r.len() as u32).to_be_bytes(), r.as_bytes()].concat());
                    }
                }
            }
        });
        Place { at, ph, fast }
    })
}

/// One board with its cards. It goes with all of its files when it is dropped.
pub struct Ground {
    pub a: App,
    dir: PathBuf,
    /// Who writes the cards, and who writes down each key that answers.
    writes: Vec<std::thread::JoinHandle<()>>,
    _one: MutexGuard<'static, ()>,
}

pub fn store_py() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("store.py")
}

/// The folder of this process and that of the repository by a word: neither says anything of the board, and they have the name of a person and a number
/// that is another one each time.
pub fn hide(s: &str) -> String {
    s.replace(&*place_of_ours().at.to_string_lossy(), "GROUND").replace(env!("CARGO_MANIFEST_DIR"), "HERE")
}
/// The first line that still has a home folder or the number of this process in it. Only its number, so that a red check does not show it either.
pub fn private(s: &str) -> Option<usize> {
    let pid = std::process::id().to_string();
    // A shorter number can be the place of a word.
    let ours = |l: &str| pid.len() > 4 && l.split(|c: char| !c.is_ascii_alphanumeric()).any(|w| w == pid);
    s.lines().position(|l| ["/Users/", "/home/", "tmp/ground"].iter().any(|p| l.contains(p)) || ours(l)).map(|i| i + 1)
}

#[test]
fn a_path_of_this_mac_is_seen_and_hidden() {
    let work = place_of_ours().at.join("p/work/abc.md");
    let text = format!("a line\nIts page: {} .", work.display());
    assert!(private(&text) == Some(2) && private("/Users/somebody/x") == Some(1));
    assert!(hide(&text) == "a line\nIts page: GROUND/p/work/abc.md ." && private(&hide(&text)).is_none());
}

/// store.py or work.py with these words, as a program of its own would play it (checks/fast.py): what it says, or why not.
pub fn python(script: &Path, args: &[&str], more: &[(&str, &str)], input: &str) -> Result<String, String> {
    use std::io::Read;
    let env: HashMap<String, String> = std::env::vars().chain(more.iter().map(|(k, v)| (k.to_string(), v.to_string()))).collect();
    let env: Vec<String> = env.iter().map(|(k, v)| format!("{}:{}", json::quote(k), json::quote(v))).collect();
    let args: Vec<String> = args.iter().map(|a| json::quote(a)).collect();
    // Each has a helper of its own behind it, which is kept for the next request. Two at once have two.
    static KEPT: Mutex<Vec<std::os::unix::net::UnixStream>> = Mutex::new(Vec::new());
    let kept = KEPT.lock().unwrap().pop();
    let mut c = kept.map_or_else(|| std::os::unix::net::UnixStream::connect(&place_of_ours().fast), Ok).map_err(|e| format!("checks/fast.py: {e}"))?;
    let mut head = [0; 4];
    let all = format!("{{\"script\":{},\"args\":[{}],\"env\":{{{}}},\"in\":{}}}", json::quote(&script.to_string_lossy()), args.join(","), env.join(","), json::quote(input));
    c.write_all(&[&(all.len() as u32).to_be_bytes(), all.as_bytes()].concat()).and_then(|_| c.read_exact(&mut head)).map_err(|e| format!("checks/fast.py: it ended without a word: {e}"))?;
    let mut said = vec![0; u32::from_be_bytes(head) as usize];
    c.read_exact(&mut said).map_err(|e| e.to_string())?;
    KEPT.lock().unwrap().push(c);
    let j = json::parse(&String::from_utf8_lossy(&said)).ok_or("checks/fast.py gave no JSON")?;
    if j.get("code").num() == Some(0.0) { Ok(j.get("out").str().into()) } else { Err(j.get("err").str().trim().into()) }
}

/// A card as the phantom adds it. `more` is what else store.py takes, as `--ask`.
pub fn card(id: &str, more: &[&str], page: &str) {
    let dir = place_of_ours().at.join("p/board");
    let mut args = vec!["add", id];
    for (k, v) in [("--project", "shop"), ("--title", "May the lantern move?"), ("--kind", "permission"), ("--summary", "The old lamp stands in the way of the shop's door."), ("--yes", "It moves to the window."), ("--no", "It stays."), ("--place", "99")] {
        // What --enter puts into a session is what a yes and a no do there, so store.py takes no words for them beside it.
        if !more.contains(&k) && !(more.contains(&"--enter") && ["--yes", "--no"].contains(&k)) {
            args.extend([k, v]);
        }
    }
    if !more.contains(&"--guess") {
        args.extend(["--guess", "60"]);
    }
    args.extend(more);
    store_run(&store_py(), &dir, &args, page).unwrap_or_else(|e| panic!("{}", hide(&e)));
}

/// The cards as they are now, for a check that begins anew with the same ones: store.py makes them once, and then they are only copied.
pub struct Kept(Vec<(PathBuf, Vec<u8>)>);
pub fn keep() -> Kept {
    let all = std::fs::read_dir(place_of_ours().at.join("p/board")).unwrap().flatten().filter(|f| f.path().is_file());
    Kept(all.map(|f| (f.path(), std::fs::read(f.path()).unwrap())).collect())
}
impl Kept {
    pub fn back(&self) {
        self.0.iter().for_each(|(f, b)| std::fs::write(f, b).unwrap());
    }
}

/// The three signs of a card and its age in minutes, which store.py makes up new for each.
pub fn fix(id: &str, short: &str, min: f64) {
    let f = place_of_ours().at.join("p/board").join(format!("{id}.json"));
    let row = |l: &str| match l.trim_start().split(':').next() {
        Some("\"short\"") => format!(" \"short\": \"{short}\","),
        Some("\"asked\"") => format!(" \"asked\": {},", now() - min * 60.0),
        _ => l.into(),
    };
    let text = std::fs::read_to_string(&f).unwrap().lines().map(row).collect::<Vec<_>>().join("\n");
    std::fs::write(&f, text).unwrap();
}
/// The accepted work, as ph work says it: for each piece its ID, its title and what else is known of it, as `"key": "value"`. Each has a page with 2 checks.
pub fn work(all: &[(&str, &str, &str)]) {
    let p = place_of_ours().at.join("p");
    std::fs::create_dir_all(p.join("work")).unwrap();
    let day = clock_day();
    let rows = all.iter().map(|(id, title, more)| {
        let page = format!("id: {id}\ntitle: {title}\n\n## Pieces, each with its check\n\n- [x] The hooks: they carry 5 kg. Proof: by hand\n- [ ] The sign: seen from the road\n");
        std::fs::write(p.join("work").join(format!("{id}.md")), page).unwrap();
        let known = ["is", "by", "says", "step", "checked", "after", "card", "cards", "session", "last", "tag", "branch", "page", "proof", "seen by", "found in", "why", "ends", "imported", "started", "yes", "yes at", "source"];
        let none: String = known.iter().filter(|k| !more.contains(&format!("\"{k}\":"))).map(|k| format!(", \"{k}\": \"\"")).collect();
        let took = if more.contains("\"took\":") { "" } else { ", \"took\": 0" };
        format!("{{\"id\": \"{id}\", \"title\": \"{title}\", \"project\": \"shop\", \"steps\": \"R A V\", \"rest\": 0, \"ended\": \"{day}\", {more}{none}{took}}}")
    });
    std::fs::write(p.join("board/.work"), format!("[{}]", rows.collect::<Vec<_>>().join(",\n"))).unwrap();
}
/// Today as store.py has it, for what is done today.
fn clock_day() -> String {
    String::from_utf8(std::process::Command::new("date").args(["-u", "+%Y-%m-%d"]).output().unwrap().stdout).unwrap().trim().into()
}
/// Any other command of store.py.
pub fn store(args: &[&str], page: &str) -> String {
    store_run(&store_py(), &place_of_ours().at.join("p/board"), args, page).unwrap_or_else(|e| panic!("{}", hide(&e)))
}
/// The three signs of a session's question, which store.py draws by lot for one that it has not seen. `id` is that of its entry. It comes before the question.
pub fn fix_ask(question: &str, id: &str, short: &str) {
    let f = place_of_ours().at.join("p/board/.shorts");
    let all = std::fs::read_to_string(&f).unwrap_or_default();
    std::fs::write(f, format!("{all}{short} {question} {id}\n")).unwrap();
}
/// After a yes or no store.py starts itself once more, for the work, and that takes the time of the Mac. This waits until it is through.
pub fn ended() {
    let end = std::time::Instant::now() + Duration::from_secs(30);
    while std::fs::read_dir(&place_of_ours().at).unwrap().flatten().any(|f| f.file_name().to_string_lossy().starts_with("goes-on-")) {
        assert!(std::time::Instant::now() < end, "store.py goes-on is at work for half a minute");
        clock::wait();
    }
}

/// The two files as diff has them, or nothing if they are the same.
fn differ(one: &str, two: &str) -> Option<String> {
    let d = std::process::Command::new("diff").current_dir(env!("CARGO_MANIFEST_DIR")).args(["-u", "-F", "^==", one, two]).output().unwrap();
    (!d.status.success()).then(|| format!("{}{}", String::from_utf8_lossy(&d.stdout), String::from_utf8_lossy(&d.stderr)))
}
/// PART=1/4 is the 2nd of 4 programs that share the work of one check.
pub fn part() -> Option<(usize, usize)> {
    std::env::var("PART").ok().and_then(|p| p.split_once('/').map(|(k, n)| (k.parse().unwrap(), n.parse().unwrap())))
}
/// The pieces of a text, each from a line that begins with `sep` on. What stands before the first one belongs to all of it.
fn pieces(text: &str, sep: &str, wanted: &dyn Fn(usize) -> bool) -> String {
    let mut at = None;
    let mut keep = |l: &&str| {
        if l.starts_with(sep) {
            at = Some(at.map_or(0, |n: usize| n + 1));
        }
        at.is_some_and(wanted)
    };
    text.split_inclusive('\n').filter(|l| keep(l)).collect()
}
/// How a page is drawn, without its number.
fn no_sums(text: &str) -> String {
    text.lines().map(|l| [SUM, OWN].iter().find(|s| l.starts_with(**s)).map_or_else(|| format!("{l}\n"), |s| format!("{s}left out\n"))).collect()
}
/// What stands before the number for the picture of a page. checks/fast.py counts these lines.
pub const SUM: &str = "the page as the reader draws it: ";
/// The same for the rows that the board draws itself.
pub const OWN: &str = "the rows as the board draws them: ";

/// A text of what the board did, against checks/NAME.txt. If it is another one it is made a second time: what changes by itself is no measure.
///
/// On another Mac than the one that made the texts, as GitHub's with an older macOS, the letters have other pixels. FLOOR_OTHER_MAC=1 says so, and then
/// the number for the picture of a page is no difference. All else is, also a page that has no such number any more.
///
/// PART=1/4 makes and compares only each 4th piece, from the 2nd on, so that several programs share the work. `make` is asked for those that are wanted.
pub fn as_it_was(name: &str, sep: &str, make: impl Fn(&dyn Fn(usize) -> bool) -> String) {
    let part = part();
    let wanted = |i: usize| part.is_none_or(|(k, n)| i % n == k);
    let end = part.map_or(String::new(), |(k, n)| format!("-{k}-{n}"));
    let root = Path::new(env!("CARGO_MANIFEST_DIR"));
    let mut was = format!("checks/{name}.txt");
    if part.is_some() {
        let its = pieces(&std::fs::read_to_string(root.join(&was)).unwrap_or_default(), sep, &wanted);
        was = format!("tmp/{name}{end}-was.txt");
        std::fs::write(root.join(&was), its).unwrap();
    }
    let files = [format!("tmp/{name}{end}.txt"), format!("tmp/{name}{end}-again.txt")];
    let as_was = |f: &str| {
        if std::env::var_os("FLOOR_OTHER_MAC").is_none() {
            return differ(&was, f);
        }
        let both = [(was.as_str(), "was"), (f, "is")].map(|(of, what)| {
            let to = format!("tmp/{name}{end}-other-mac-{what}.txt");
            std::fs::write(root.join(&to), no_sums(&std::fs::read_to_string(root.join(of)).unwrap_or_default())).unwrap();
            to
        });
        differ(&both[0], &both[1])
    };
    for f in &files {
        let text = make(&wanted);
        let text = if part.is_some() { pieces(&text, sep, &|_| true) } else { text };
        assert_eq!(private(&text), None, "this line has a home folder or the number of the process in it, so nothing was written");
        std::fs::write(Path::new(env!("CARGO_MANIFEST_DIR")).join(f), text).unwrap();
        // One that is as it was at the first time needs no second. One that is so only at the second changes by itself.
        // With TWICE=1, as for the night, each has its second time, which also sees what is wrong only later.
        if *f == files[0] && std::env::var_os("TWICE").is_none() && as_was(f).is_none() {
            return;
        }
    }
    if let Some(d) = differ(&files[0], &files[1]) {
        panic!("the second time it is another text, so this check is no measure yet:\n{d}");
    }
    if let Some(d) = as_was(&files[0]) {
        panic!("{d}");
    }
}

#[test]
#[should_panic(expected = "the second time it is another text")]
fn a_text_that_changes_by_itself_is_no_measure() {
    place_of_ours();
    let n = Cell::new(0);
    as_it_was("changes", "== ", |_| format!("== {}\n", n.replace(n.get() + 1)));
}

/// The sessions that ph names, each at rest since just now by ph's log, and all that was told with ph tell.
pub fn sessions(all: &[&str]) {
    let t = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_millis();
    let log: String = all.iter().map(|p| format!("{{\"pane\":\"{p}\",\"state\":\"idle\",\"t\":{t}}}\n")).collect();
    std::fs::create_dir_all(place_of_ours().at.join("home/.ph")).unwrap();
    std::fs::write(place_of_ours().at.join("home/.ph/log.jsonl"), log).unwrap();
    let rows: Vec<String> = all.iter().map(|p| format!("{{\"pane\":\"{p}\",\"state\":\"idle\",\"about\":\"\"}}")).collect();
    std::fs::write(place_of_ours().at.join("ls.json"), format!("[{}]", rows.join(","))).unwrap();
}
pub fn tells() -> String {
    std::fs::read_to_string(place_of_ours().at.join("tells")).unwrap_or_default()
}

type Made = (App, Vec<std::thread::JoinHandle<()>>);
thread_local!(static MADE: Cell<Option<Made>> = const { Cell::new(None) });

/// `run` comes here with all that it has made, right before the first picture.
pub fn made(a: App, w: std::thread::JoinHandle<()>, p: std::thread::JoinHandle<()>) -> Result<(), String> {
    MADE.set(Some((a, vec![w, p])));
    Ok(())
}

impl Ground {
    /// `cards` puts up those that are there at the start.
    pub fn new(cols: usize, rows: usize, cards: impl FnOnce()) -> Ground {
        Ground::beside(true, cols, rows, cards)
    }
    /// The same beside an older ph, which knows no IDs and takes no letters: there store.py sends what is answered.
    pub fn beside_an_old_ph(cols: usize, rows: usize, cards: impl FnOnce()) -> Ground {
        Ground::beside(false, cols, rows, cards)
    }
    fn beside(new: bool, cols: usize, rows: usize, cards: impl FnOnce()) -> Ground {
        static ONE: Mutex<()> = Mutex::new(());
        let one = ONE.lock().unwrap_or_else(|e| e.into_inner());
        let p = place_of_ours();
        let (dir, size) = (p.at.join("p/board"), Size { cols, rows, cell: (16, 33) });
        let _ = std::fs::remove_dir_all(p.at.join("p"));
        for f in ["notes", "asks.json", "ls.json", "tells", "answers.json", "home/.ph/log.jsonl"] {
            let _ = std::fs::remove_file(p.at.join(f));
        }
        std::fs::create_dir_all(&dir).unwrap();
        p.ph.lock().unwrap().begins(new);
        // SAFETY: the last board has gone with its helpers, so nobody else reads the environment now.
        unsafe {
            if new { std::env::set_var("PH_ANSWERS", p.at.join("answers.json")) } else { std::env::remove_var("PH_ANSWERS") }
        }
        // One that fell behind the last board is not the fault of this one.
        clock::fell();
        cards();
        let (a, writes) = Ground::starts(&dir, size);
        Ground { a, dir, writes, _one: one }
    }
    fn starts(dir: &Path, size: Size) -> Made {
        // The board learns anew what ph knows, and has named no letters yet.
        asks::ONE.store(false, Relaxed);
        place_of_ours().ph.lock().unwrap().letters.clear();
        let tty = Tty { keys: VecDeque::new(), end: Instant::now(), size, prefix: None, pending: Default::default(), worked: false, slept: 0, out: String::new(), lent: Vec::new() };
        super::run(tty, store_py(), dir.into(), size).unwrap_or_else(|e| panic!("{}", hide(&e)));
        let (mut a, writes) = MADE.take().unwrap();
        a.tty.pending = a.pending.clone();
        // The first picture, and all that the board does at its start.
        a.tty.end = Instant::now() + Duration::from_millis(1500);
        a.settle();
        a.draw();
        let _ = a.run();
        (a, writes)
    }
    /// The board ends, and another one starts on the same files.
    pub fn starts_anew(&mut self) {
        self.ends();
        (self.a, self.writes) = Ground::starts(&self.dir, self.a.tty.size);
    }
    fn ends(&mut self) {
        (self.a.jobs, self.a.pressed) = (None, None);
        // One that still tries would else do so beside the next board.
        let end = std::time::Instant::now() + Duration::from_secs(30);
        while clock::waits() && std::time::Instant::now() < end {
            clock::over(40, false);
        }
        let mut fell = clock::fell();
        for w in self.writes.drain(..) {
            // A helper may still sleep before it tries again, and the board that let time go on is gone.
            while !w.is_finished() {
                // With nobody asleep the time stays as it is.
                if clock::waits() { clock::over(40, false) } else { clock::wait() }
            }
            fell |= w.join().is_err();
        }
        // Also one that nobody waits for by name.
        fell |= clock::fell();
        // A check that is falling already says why by itself.
        assert!(!fell || std::thread::panicking(), "a helper of the board fell at its end");
        let _ = std::fs::remove_dir_all(&self.a.tmp);
    }

    /// The board goes on for so many of its own milliseconds, and until nothing of it is at work any more.
    pub fn rest(&mut self, ms: u64) {
        self.a.tty.end = Instant::now() + Duration::from_millis(ms);
        let _ = self.a.run();
    }
    /// Something that comes in, and a pause behind it that is longer than that between the letters of a word.
    pub fn comes(&mut self, what: In) {
        self.a.tty.keys.push_back(what);
        self.rest(PAUSE);
    }
    /// One key as the board gets it: "a", "\r", "\x01" for C-a, "\x1b[A".
    pub fn key(&mut self, k: &str) {
        self.comes(In::Key(k.into()));
    }
    /// A word, its letters right behind each other.
    pub fn types(&mut self, word: &str) {
        self.a.tty.keys.extend(word.chars().map(|c| In::Key(c.into())));
        self.rest(PAUSE);
    }
    /// A key, and the board goes on for so many milliseconds.
    pub fn press(&mut self, k: &str, ms: u64) {
        self.a.tty.keys.push_back(In::Key(k.into()));
        self.rest(ms);
    }
    pub fn resize(&mut self, cols: usize, rows: usize) {
        (self.a.tty.size.cols, self.a.tty.size.rows) = (cols, rows);
        RESIZED.store(true, Relaxed);
        self.rest(PAUSE);
    }
    /// The window comes to a screen with other points, as from that of the Mac to one beside it.
    pub fn cell(&mut self, wide: usize, high: usize) {
        self.a.tty.size.cell = (wide, high);
        RESIZED.store(true, Relaxed);
        self.rest(PAUSE);
    }
    /// The phantom or a session did something: the board looks once a second.
    pub fn after(&mut self, what: impl FnOnce()) {
        what();
        self.rest(1300);
    }

    /// What is on the screen in words, as a session reads it.
    pub fn words(&self) -> String {
        self.a.in_words()
    }
    /// One value of what the board says of itself, as `screen` or `id`.
    pub fn state(&self, k: &str) -> String {
        let all = said_there(&place_of_ours().at.join("state"));
        all.split([' ', '\n']).find_map(|w| w.strip_prefix(k)?.strip_prefix('=')).unwrap_or("").into()
    }
    /// A card as store.py has it.
    pub fn card(&self, id: &str) -> J {
        let all = json::parse(&store_run(&store_py(), &self.dir, &["cards"], "").unwrap()).unwrap();
        match all {
            J::Arr(all) => all.into_iter().find(|c| c.get("id").str() == id).unwrap_or(J::Null),
            _ => J::Null,
        }
    }
    /// All that went out to the phantom.
    pub fn sent(&self) -> String {
        std::fs::read_to_string(place_of_ours().at.join("notes")).unwrap_or_default()
    }
    /// All that ph was told through its socket.
    pub fn told(&self) -> Vec<String> {
        place_of_ours().ph.lock().unwrap().told.clone()
    }
    /// What ph does with the next so many answers. After them it takes each again.
    pub fn ph(&self, how: How, times: usize) {
        place_of_ours().ph.lock().unwrap().how = (how, times);
    }
    /// By a reply as it stands in JSON: it takes all from here on, or refuses all for that reason.
    pub fn ph_says(&self, json: &str) {
        let j = json::parse(json).expect("the check itself: that is no JSON");
        self.ph(if j.get("ok").yes() { How::Takes } else { How::Refuses(j.get("err").str().into()) }, usize::MAX);
    }
    /// ph comes to what it was too late for.
    pub fn ph_goes_on(&mut self) {
        place_of_ours().ph.lock().unwrap().goes_on();
        self.rest(2500);
    }
    /// What becomes of the last answer for the phantom, `read`, or of the last one for a session, as `not known` or `done`, and why.
    pub fn becomes(&mut self, state: &str, why: &str) {
        place_of_ours().ph.lock().unwrap().becomes(state, why);
        self.rest(2500);
    }
    /// What Claude Code asks, as ph writes it down: a list in JSON.
    pub fn asks(&mut self, json: &str) {
        std::fs::write(place_of_ours().at.join("asks.json"), json).unwrap();
        place_of_ours().ph.lock().unwrap().looks();
        self.rest(1300);
    }
}

impl Drop for Ground {
    fn drop(&mut self) {
        self.ends();
    }
}

#[test]
fn a_yes_goes_out_with_its_comment_only_behind_c_a() {
    let mut g = Ground::new(100, 55, || card("lamp", &[], "The old lamp:\n\nTake it away.\n"));
    assert_eq!((g.state("screen"), g.state("entries")), ("overview".into(), "1".into()), "{}", g.words());
    g.key("\r");
    assert_eq!((g.state("screen"), g.state("id")), ("entry".into(), "lamp".into()), "{}", g.words());
    g.key("C");
    g.types("only on Sunday");
    g.key("\r");
    assert_eq!(g.card("lamp").get("answer").get("whole").arr()[0].get("text").str(), "only on Sunday");
    g.key("y");
    assert_eq!(g.sent(), "", "a y alone sends nothing");
    g.key("\x01");
    g.key("y");
    g.rest(1300);
    let sent = g.sent();
    assert!(sent.contains("Yes: It moves to the window.") && sent.contains("only on Sunday") && sent.matches("May the lantern move?").count() == 1, "{sent}");
}

#[test]
fn a_new_card_and_another_size() {
    let mut g = Ground::new(100, 55, || (0..7).for_each(|i| card(&format!("c{i}"), &[], "")));
    g.after(|| card("late", &["--title", "Is the shop open on Sunday?"], ""));
    assert!(g.state("entries") == "8" && g.words().contains("Is the shop open on Sunday?"), "{}", g.words());
    g.resize(60, 30);
    assert_eq!((g.a.size.cols, g.a.size.rows), (60, 29), "the last row is that of the keys");
    g.key("\x1b[B");
    assert_eq!((g.state("screen"), g.state("id")), ("overview".into(), "c1".into()), "{}", g.words());
}

/// What can happen to an answer on its way to ph. It arrives once, or not and then the card says so, and one more key sends it.
#[test]
fn an_answer_that_ph_does_not_take_at_once() {
    let yes = |g: &mut Ground| {
        ["g", "\r", "\x01", "y"].iter().for_each(|k| g.key(k));
        g.rest(5000);
    };
    let there = |g: &Ground| (g.sent().matches("Yes: It moves to the window.").count(), g.card("lamp").get("state").str().to_string());
    // What ph does, how often the phantom has the yes then, what its row says, and how often it has it once ph takes it.
    let table = [
        (How::Takes, 1, "it has arrived", 1),
        (How::Silent, 1, "it has arrived", 1),
        (How::Refuses("cannot write the file".into()), 0, "not sent, send it again", 1),
        (How::Lost, 0, "it may have gone out already", 1),
        (How::Late, 0, "it may have gone out already", 1),
        (How::NoProof, 1, "your yes didn't arrive as yours", 2),
    ];
    for (how, times, says, then) in table {
        let mut g = Ground::new(100, 55, || card("lamp", &[], ""));
        g.ph(how.clone(), usize::MAX);
        yes(&mut g);
        if how == How::NoProof {
            g.becomes("read", ph::NO_PROOF);
        }
        assert!(g.words().contains(says), "{how:?}: {}", g.words());
        let open = says != "it has arrived";
        assert_eq!(there(&g), (times, if open { "open" } else { "progress" }.into()), "{how:?}: {}", g.words());
        g.ph(How::Takes, usize::MAX);
        // One that comes late was a key in this very board, so nobody has to press once more.
        if how == How::Late {
            g.ph_goes_on();
        } else if open {
            yes(&mut g);
        }
        assert_eq!(there(&g), (then, "progress".into()), "{how:?}, once ph takes it: {}", g.words());
    }
}

/// The line at the foot stands on whichever card is open. What it says of another one has that one's title and no key, which would answer this one.
#[test]
fn a_card_that_comes_back_is_not_taken_for_the_open_one() {
    let mut g = Ground::new(100, 55, || {
        card("lamp", &["--title", "May the lamp move?"], "");
        card("door", &["--title", "May the door be green?"], "");
    });
    g.ph(How::NoProof, usize::MAX);
    place_of_ours().ph.lock().unwrap().says_whose = false;
    ["g", "\r"].iter().for_each(|k| g.key(k));
    let first = g.state("id");
    let (title, other) = if first == "lamp" { ("May the lamp move?", "door") } else { ("May the door be green?", "lamp") };
    ["\x01", "y"].iter().for_each(|k| g.key(k));
    g.rest(5000);
    ["g", "\r"].iter().for_each(|k| g.key(k));
    assert_eq!((g.state("screen"), g.state("id")), ("entry".into(), other.into()), "the check itself: {}", g.words());
    g.becomes("read", ph::NO_PROOF);
    assert_eq!((g.state("screen"), g.state("id")), ("entry".into(), other.into()), "{}", g.words());
    assert_eq!(g.a.says, format!("{title}: your yes didn't arrive as yours"), "{}", g.words());
    g.key("\x7f");
    assert!(g.words().contains("your yes didn't arrive as yours, press y once more"), "its own row has the key: {}", g.words());
}

/// On the card itself the foot says at once what became of its answer, in place of what stood there before.
#[test]
fn the_open_card_says_what_became_of_its_own_answer() {
    let mut g = Ground::new(100, 55, || card("lamp", &["--blocks", "--enter", "shop", "yes, hang it", "no, wait"], ""));
    ["g", "\r", "\x01", "y"].iter().for_each(|k| g.key(k));
    g.rest(3000);
    ["g", "\r"].iter().for_each(|k| g.key(k));
    assert_eq!((g.state("screen"), g.state("id")), ("entry".into(), "lamp".into()), "the check itself: {}", g.words());
    g.a.says = "shop has it".into();
    g.becomes("not known", "nobody was there to look");
    assert!(g.a.says.contains("ph does not know whether shop has it"), "{:?} {}", g.a.says, g.words());
}

/// The same where ph does not answer or refuses, and somebody has opened the next card meanwhile.
#[test]
fn a_card_whose_answer_does_not_get_in_is_not_taken_for_the_open_one() {
    for refused in [false, true] {
        let mut g = Ground::new(100, 55, || {
            card("lamp", &["--title", "May the lamp move?"], "");
            card("door", &["--title", "May the door be green?"], "");
        });
        g.ph(How::Lost, usize::MAX);
        ["g", "\r"].iter().for_each(|k| g.key(k));
        let first = g.state("id");
        let (title, other) = if first == "lamp" { ("May the lamp move?", "door") } else { ("May the door be green?", "lamp") };
        g.key("\x01");
        // The board tries it 3 times, with half a second between them.
        g.press("y", 50);
        g.press("g", 350);
        g.press("\r", 100);
        assert!(g.a.away.contains_key(&first) && (g.state("screen"), g.state("id")) == ("entry".into(), other.into()), "the check itself: {}", g.words());
        // ph has said nothing so far, and refuses the next try.
        if refused {
            g.ph(How::Refuses("cannot write the file".into()), usize::MAX);
        }
        g.rest(9000);
        assert_eq!((g.state("screen"), g.state("id")), ("entry".into(), other.into()), "{}", g.words());
        assert_eq!(g.a.says, format!("{title}: {}. Your words are kept", if refused { "not sent, cannot write the file; nothing was sent" } else { "ph did not answer, it may have gone out already" }), "{}", g.words());
        g.key("\x7f");
        assert!(g.words().contains(if refused { "not sent, send it again" } else { "it may have gone out already, press once more" }), "its own row has the key: {}", g.words());
    }
}

/// ph cannot say whether the session has the answer. t looks in the tab of the card that is open, so only that card itself may name it.
#[test]
fn an_answer_that_ph_is_not_sure_of_names_its_card() {
    let mut g = Ground::new(100, 55, || {
        card("lamp", &["--title", "May the lamp move?", "--blocks", "--enter", "shop", "yes, hang it", "no, wait", "--place", "1"], "");
        card("door", &["--title", "May the door be green?", "--place", "2"], "");
    });
    g.ph(How::Lost, usize::MAX);
    ["g", "\r"].iter().for_each(|k| g.key(k));
    assert_eq!(g.state("id"), "lamp", "the check itself: {}", g.words());
    g.key("\x01");
    g.press("y", 50);
    g.press("g", 350);
    g.press("\r", 100);
    assert!(g.a.away.contains_key("lamp") && (g.state("screen"), g.state("id")) == ("entry".into(), "door".into()), "the check itself: {}", g.words());
    g.ph(How::Unsure("nobody was there to look".into()), usize::MAX);
    // Only as long as its reply takes: what the list says later has a check of its own.
    let mut said = Vec::new();
    for _ in 0..40 {
        g.rest(50);
        if said.last() != Some(&g.a.says) {
            said.push(g.a.says.clone());
        }
    }
    assert_eq!(g.state("id"), "door", "{}", g.words());
    let its: Vec<&String> = said.iter().filter(|s| s.contains("ph does not know whether shop has it")).collect();
    assert!(!its.is_empty() && its.iter().all(|s| s.starts_with("May the lamp move?: ") && !s.contains("t looks")), "{said:?}");
}

/// An answer to a question of a session had no effect, and by then the next card is open.
#[test]
fn an_answer_without_effect_names_its_question() {
    for (why, says, soon) in [("the keys were pressed, and the question still stands on its screen", "shop still asks the same after your answer: look in its tab first"), ("the session was closed", "your answer did not get in: the session was closed")].into_iter().flat_map(|c| [(c.0, c.1, false), (c.0, c.1, true)]) {
        let mut g = Ground::new(100, 55, || card("door", &["--title", "May the door be green?"], ""));
        g.asks("[{\"code\":\"a1\",\"pane\":\"shop\",\"name\":\"the shop\",\"folder\":\"/x/shop\",\"asks\":\"go on?\",\"since\":1000,\"text\":\"Say it\",\"kind\":\"dialog\",\"yes\":\"Enter\",\"no\":\"Escape\"}]");
        let i = g.a.entries.iter().position(|e| e.ask).expect("the check itself: the question is not there");
        let title = g.a.entries[i].told();
        g.a.decide(i, true);
        g.rest(1500);
        let door = g.a.entries.iter().position(|e| e.id == "door").unwrap();
        g.a.show(door, 0);
        g.rest(500);
        assert_eq!((g.state("screen"), g.state("id")), ("entry".into(), "door".into()), "the check itself: {}", g.words());
        // As if no list had come since ph took the answer: it failed within a second, or they were writing.
        if soon {
            g.a.entries.iter_mut().filter(|e| e.ask).for_each(|e| e.given = false);
        }
        g.becomes("no effect", why);
        assert_eq!((g.state("screen"), g.state("id")), ("entry".into(), "door".into()), "{}", g.words());
        assert_eq!(g.a.says, format!("{title}: {says}"), "{}", g.words());
    }
}

/// Once C-a is pressed the line above the last row and the last row itself name the next key alone, and that a second yes takes the first one away.
/// Where no key leads quickly, what the card has is put there by the check itself.
#[test]
fn the_foot_names_the_next_key_alone() {
    let keys = |g: &Ground| g.a.card_keys(0).iter().map(|k| format!("{} {}", k.0, k.1)).collect::<Vec<_>>().join(", ");
    let bar = |g: &Ground| g.a.bar(0).map(|b| (b.0, b.1)).unwrap_or_default();
    let mut g = Ground::new(100, 55, || card("three", &["--ask", "The shop opens", "--ask", "The page is pushed", "--ask", "The sign is hung"], ""));
    ["\r", "\x1b[A", "\x1b[B", "\x1b[B", "\x01", "y"].iter().for_each(|k| g.key(k));
    assert!(g.state("at") == "yes0" && keys(&g).contains("enter unmark yes"), "{} {}", g.state("at"), keys(&g));
    assert_eq!(bar(&g), ("1 of 3 answered".into(), asks::keys("C-a C-a Enter sends them")), "before C-a it names both keys");
    g.key("\x01");
    assert!(g.a.lit.is_some() && keys(&g).contains("y unmark yes to 1, n no to 1"), "{}", keys(&g));
    assert_eq!(bar(&g).1, "Enter sends them");
    let all = |g: &mut Ground, said| g.a.entries[0].each.iter_mut().for_each(|q| q.said = said);
    all(&mut g, Some((true, None)));
    assert_eq!(bar(&g).1, "Enter sends it");
    g.a.entries[0].unproved = format!("answers {}", asks::mark(&g.a.entries[0]));
    assert_eq!(bar(&g).0, "your answers didn't arrive as yours, press Enter once more");
    all(&mut g, None);
    g.a.entries[0].unproved.clear();
    g.a.entries[0].doubt = true;
    assert_eq!(bar(&g).1, "y or n answers");
}

/// Tab says what Enter does there. Once C-a is pressed Enter sends, so the foot says that and no longer the other.
#[test]
fn tab_to_a_marked_answer_says_that_enter_takes_it_away() {
    let mut g = Ground::new(100, 55, || card("three", &["--ask", "The shop opens", "--ask", "The page is pushed", "--ask", "The sign is hung"], ""));
    ["\r", "\x1b[A", "\x1b[B", "\x1b[B", "\x01", "y", "\t", "\x1b[Z"].iter().for_each(|k| g.key(k));
    assert_eq!((g.state("at").as_str(), g.a.says.as_str()), ("yes0", "Enter unmarks yes"));
    g.key("\x01");
    assert_eq!((g.a.lit.is_some(), g.a.bar(0).map(|b| (b.0, b.1))), (true, Some(("1 of 3 answered".into(), "Enter sends them".into()))), "{}", g.words());
}

/// On a page that a link led to, Tab leads to the answers, and only to Send once the card takes none any more.
#[test]
fn behind_a_link_the_last_row_says_where_tab_leads() {
    let mut g = Ground::new(100, 55, || card("logo", &[], "Take [the one](other.md).\n"));
    std::fs::write(g.a.dir.join("other.md"), "# The one\n\nIt is here.\n").unwrap();
    let keys = |g: &Ground| g.a.card_keys(0).iter().map(|k| format!("{} {}", k.0, k.1)).collect::<Vec<_>>().join(", ");
    ["\r", "C"].iter().for_each(|k| g.key(k));
    g.types("only on Sunday");
    ["\r", "g", "g", "\x1b[B", "\r"].iter().for_each(|k| g.key(k));
    assert!(g.state("home") == "0" && g.a.entries[0].unsent() == 1, "the check itself: {}", g.words());
    assert!(keys(&g).contains("C-a answer") && keys(&g).contains("tab yes, no"), "{}", keys(&g));
    g.a.entries[0].over = true;
    assert!(keys(&g).contains("C-a send") && keys(&g).contains("tab send"), "{}", keys(&g));
}

/// The list is read while 1 of 3 answers is on its way, as when anything else changes just then.
#[test]
fn a_card_with_a_question_left_is_no_new_one() {
    let mut g = Ground::new(100, 55, || card("three", &["--ask", "The shop opens", "--ask", "The page is pushed", "--ask", "The sign is hung"], ""));
    ["\r", "\x1b[A", "\x1b[B", "\x1b[B", "\x01", "y", "\x01"].iter().for_each(|k| g.key(k));
    // ph takes it and says nothing, so the board asks for a second what became of it.
    g.ph(How::Silent, usize::MAX);
    g.press("\r", 50);
    let state = |g: &Ground| g.a.entries.iter().find(|e| e.id == "three").map(|e| e.state.clone()).unwrap();
    card("late", &["--title", "Is the shop open on Sunday?"], "");
    g.a.list();
    g.rest(100);
    assert!(g.a.entries.iter().any(|e| e.id == "late"), "the check itself: the list was not read yet. {}", g.words());
    assert!(g.a.away.contains_key("three"), "the check itself: the answer is not on its way any more. {}", g.words());
    assert_eq!(state(&g), "open", "2 questions are left. {}", g.words());
    g.rest(3000);
    g.a.list();
    g.rest(1300);
    assert!(g.a.away.is_empty() && g.sent().matches("Yes, The shop opens").count() == 1, "the check itself: {}", g.sent());
    assert_eq!((state(&g).as_str(), g.a.says.as_str()), ("open", "sent: 1 of 3 answers"), "{}", g.words());
}

#[test]
fn an_answer_beside_an_old_ph() {
    let mut g = Ground::beside_an_old_ph(100, 55, || card("lamp", &[], ""));
    ["\r", "\x01", "y"].iter().for_each(|k| g.key(k));
    g.rest(1300);
    assert!(g.sent().matches("Yes: It moves to the window.").count() == 1 && g.card("lamp").get("state").str() == "progress", "{}", g.words());
    assert!(!g.told().iter().any(|t| t.contains("\"op\":\"floor\"")), "{:?}", g.told());
}

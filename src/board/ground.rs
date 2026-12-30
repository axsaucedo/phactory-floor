//! The board without a terminal, for checks: the real App, its real loop and the real store.py, with made-up cards. The terminal is a stand-in that
//! gives the keys and says it is gone once they are through, so that `run` comes back. Time stands still but for the pauses of the board, which are
//! jumped over (src/clock.rs). ph is a socket that keeps what it is told, and nothing here starts `open`, `pbpaste` or the real ph. Not here: the
//! thread `waiting`, which asks ph each 4 seconds, and the pictures of the page, which nobody reads.
//!
//! `cargo test -- --test-threads=1`, since the first check sets the environment. The board has one clock and one folder for a process, so within one
//! the checks go one after the other. For more at once start the program several times, each with its own filter. The time of day is the real one,
//! with what was jumped over: no check may count on it.
#![allow(dead_code)] // Each way in uses its own part of it.
use super::*;
use std::ffi::OsStr;
use std::os::unix::fs::PermissionsExt;
use std::sync::{Mutex, MutexGuard, OnceLock};

/// So long the board goes on after a key. A page opens in 190 ms, and then a card must have stood for 300 before the next key answers it (STOOD).
const PAUSE: u64 = 700;

/// The terminal: what is still to be typed, and until when it stays.
pub struct Tty {
    keys: VecDeque<In>,
    end: Instant,
    size: Size,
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
        self.keys.pop_front().into_iter().collect()
    }
    pub fn lend(&mut self, command: &str) -> std::io::Result<std::process::ExitStatus> {
        self.lent.push(command.into());
        Ok(Default::default())
    }
    pub fn wait(&mut self, ms: i32) -> bool {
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
    told: Arc<Mutex<Vec<String>>>,
    says: Arc<Mutex<String>>,
}

fn place_of_ours() -> &'static Place {
    static P: OnceLock<Place> = OnceLock::new();
    P.get_or_init(|| {
        let at = Path::new(env!("CARGO_MANIFEST_DIR")).join("tmp/ground").join(std::process::id().to_string());
        let bin = at.join("bin");
        for d in ["bin", "home", "t"] {
            std::fs::create_dir_all(at.join(d)).unwrap();
        }
        // python3 may be a script that looks for Python, and it is asked while HOME is still the real one.
        let py = std::process::Command::new("python3").args(["-c", "import sys; print(sys.executable)"]).output().unwrap();
        std::os::unix::fs::symlink(String::from_utf8(py.stdout).unwrap().trim(), bin.join("python3")).unwrap();
        // ph says which sessions there are, and keeps what they are told. All else it does not know.
        let ph = format!("#!/bin/sh\n[ \"$1\" = ls ] && exec cat '{0}/ls.json'\n[ \"$1\" = tell ] && {{ printf '%s|' \"$@\"; echo; }} >> '{0}/tells' && exit\nexit 1\n", at.display());
        for (f, does) in [("ph", ph.as_str()), ("open", "#!/bin/sh\nexit 1\n"), ("pbpaste", "#!/bin/sh\nexit 1\n")] {
            std::fs::write(bin.join(f), does).unwrap();
            std::fs::set_permissions(bin.join(f), std::fs::Permissions::from_mode(0o755)).unwrap();
        }
        let python = std::fs::read_link(bin.join("python3")).unwrap();
        let path = format!("{}:/usr/bin:/bin", bin.display());
        let gone: Vec<_> = std::env::vars_os().map(|v| v.0).filter(|k| k.to_str().is_some_and(|k| ["PH_", "BOARD_", "WORK_", "XDG_"].iter().any(|p| k.starts_with(p)))).collect();
        // SAFETY: the first check does this before it starts anything, and the others wait for it.
        unsafe {
            gone.iter().for_each(|k| std::env::remove_var(k));
            for (k, v) in [("PATH", OsStr::new(&path)), ("HOME", at.join("home").as_os_str()), ("TMPDIR", at.join("t").as_os_str()), ("BOARD_PYTHON", python.as_os_str()), ("BOARD_STATE", at.join("state").as_os_str())] {
                std::env::set_var(k, v);
            }
            for (k, v) in [("PH_BIN", bin.join("ph")), ("PH_VIEW_OPEN", bin.join("open")), ("PH_SOCK", at.join("s")), ("PH_ASKS", at.join("asks.json")), ("PH_NOTES", at.join("notes"))] {
                std::env::set_var(k, v);
            }
        }
        let (told, says) = (Arc::new(Mutex::new(Vec::new())), Arc::new(Mutex::new(String::from("{\"ok\":true,\"text\":\"\"}"))));
        let (t, s, l) = (told.clone(), says.clone(), std::os::unix::net::UnixListener::bind(at.join("s")).expect("the path of the socket is too long"));
        std::thread::spawn(move || {
            use std::io::Read;
            for mut c in l.incoming().flatten() {
                let (mut head, mut all) = ([0; 5], Vec::new());
                if c.read_exact(&mut head).is_ok() && (&mut c).take(u32::from_be_bytes([head[1], head[2], head[3], head[4]]).into()).read_to_end(&mut all).is_ok() {
                    t.lock().unwrap().push(String::from_utf8_lossy(&all).into_owned());
                    let r = s.lock().unwrap().clone();
                    let _ = c.write_all(&[b"J".as_slice(), &(r.len() as u32).to_be_bytes(), r.as_bytes()].concat());
                }
            }
        });
        Place { at, told, says }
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

/// A card as the phantom adds it. `more` is what else store.py takes, as `--ask`.
pub fn card(id: &str, more: &[&str], page: &str) {
    let dir = place_of_ours().at.join("p/board");
    let mut args = vec!["add", id];
    for (k, v) in [("--project", "shop"), ("--title", "May the lantern move?"), ("--kind", "permission"), ("--summary", "The old lamp stands in the way of the shop's door."), ("--yes", "It moves to the window."), ("--no", "It stays."), ("--place", "99")] {
        if !more.contains(&k) {
            args.extend([k, v]);
        }
    }
    if !more.contains(&"--guess") {
        args.extend(["--guess", "60"]);
    }
    args.extend(more);
    store_run(&store_py(), &dir, &args, page).unwrap_or_else(|e| panic!("{}", hide(&e)));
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
    let (its, end) = (format!("{} goes-on ", store_py().display()), std::time::Instant::now() + Duration::from_secs(30));
    loop {
        let all = std::process::Command::new("/bin/ps").args(["-axww", "-o", "command="]).output().unwrap();
        assert!(all.status.success(), "ps does not say what runs");
        if !String::from_utf8_lossy(&all.stdout).contains(&its) {
            return;
        }
        assert!(std::time::Instant::now() < end, "store.py goes-on is at work for half a minute");
        std::thread::sleep(Duration::from_millis(20));
    }
}

/// The two files as diff has them, or nothing if they are the same.
fn differ(one: &str, two: &str) -> Option<String> {
    let d = std::process::Command::new("diff").current_dir(env!("CARGO_MANIFEST_DIR")).args(["-u", "-F", "^==", one, two]).output().unwrap();
    (!d.status.success()).then(|| format!("{}{}", String::from_utf8_lossy(&d.stdout), String::from_utf8_lossy(&d.stderr)))
}
/// A text of what the board did, against checks/NAME.txt. It is made twice: what is another one by itself is no measure, and is seen in the very first run.
pub fn as_it_was(name: &str, make: impl Fn() -> String) {
    let files = [format!("tmp/{name}.txt"), format!("tmp/{name}-again.txt")];
    for f in &files {
        let text = make();
        assert_eq!(private(&text), None, "this line has a home folder or the number of the process in it, so nothing was written");
        std::fs::write(Path::new(env!("CARGO_MANIFEST_DIR")).join(f), text).unwrap();
    }
    if let Some(d) = differ(&files[0], &files[1]) {
        panic!("the second time it is another text, so this check is no measure yet:\n{d}");
    }
    if let Some(d) = differ(&format!("checks/{name}.txt"), &files[0]) {
        panic!("{d}");
    }
}

#[test]
#[should_panic(expected = "the second time it is another text")]
fn a_text_that_changes_by_itself_is_no_measure() {
    place_of_ours();
    let n = Cell::new(0);
    as_it_was("changes", || format!("== {}\n", n.replace(n.get() + 1)));
}

/// The sessions that ph names, and all that was told with ph tell.
pub fn sessions(all: &[&str]) {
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
        static ONE: Mutex<()> = Mutex::new(());
        let one = ONE.lock().unwrap_or_else(|e| e.into_inner());
        let p = place_of_ours();
        let (dir, size) = (p.at.join("p/board"), Size { cols, rows, cell: (16, 33) });
        let _ = std::fs::remove_dir_all(p.at.join("p"));
        for f in ["notes", "asks.json", "ls.json", "tells"] {
            let _ = std::fs::remove_file(p.at.join(f));
        }
        std::fs::create_dir_all(&dir).unwrap();
        p.told.lock().unwrap().clear();
        // One that fell behind the last board is not the fault of this one.
        clock::fell();
        cards();
        let tty = Tty { keys: VecDeque::new(), end: Instant::now(), size, pending: Default::default(), worked: false, slept: 0, out: String::new(), lent: Vec::new() };
        super::run(tty, store_py(), dir.clone(), size).unwrap_or_else(|e| panic!("{}", hide(&e)));
        let (mut a, writes) = MADE.take().unwrap();
        a.tty.pending = a.pending.clone();
        // The first picture, and all that the board does at its start.
        a.tty.end = Instant::now() + Duration::from_millis(1500);
        a.settle();
        a.draw();
        let _ = a.run();
        Ground { a, dir, writes, _one: one }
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
        let all = std::fs::read_to_string(place_of_ours().at.join("state")).unwrap_or_default();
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
    /// All that ph was told through its socket, and what it answers from here on.
    pub fn told(&self) -> Vec<String> {
        place_of_ours().told.lock().unwrap().clone()
    }
    pub fn ph_says(&self, json: &str) {
        *place_of_ours().says.lock().unwrap() = json.into();
    }
    /// What Claude Code asks, as ph writes it down: a list in JSON.
    pub fn asks(&mut self, json: &str) {
        std::fs::write(place_of_ours().at.join("asks.json"), json).unwrap();
        self.rest(1300);
    }
}

impl Drop for Ground {
    fn drop(&mut self) {
        (self.a.jobs, self.a.pressed) = (None, None);
        for w in self.writes.drain(..) {
            // A helper may still sleep before it tries again, and the board that let time go on is gone.
            while !w.is_finished() {
                std::thread::sleep(Duration::from_millis(1));
                clock::over(40, false);
            }
            let _ = w.join();
        }
        self.ph_says("{\"ok\":true,\"text\":\"\"}");
        let _ = std::fs::remove_dir_all(&self.a.tmp);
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
    // ph takes the first C-a of the two, and the board gets one.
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
    g.key("\x1b[B");
    assert_eq!((g.state("screen"), g.state("id")), ("overview".into(), "c1".into()), "{}", g.words());
}

//! What Claude Code itself asks before something that cannot be taken back. ph holds the question and writes it into PH_ASKS. The
//! answer goes from this very process to ph's socket, and only a key or a click on the open card gives it. Nothing of it goes into
//! a file, and the card is drawn from what is in memory: the reader follows files, and those any program can change.
//!
//! A session that waits for the host user without that has the same card. There a yes or no is entered in the session as words.
use super::acts::{acts, commands, short, steps};
use super::*;
use std::io::Read;
use std::os::unix::net::UnixStream;

#[derive(Clone, PartialEq)]
pub(super) struct Ask {
    code: String,
    pub pane: String,
    /// The ID of the session that asks, or nothing.
    session: String,
    name: String,
    /// The project of the piece that its session is at, else that of its folder. It stands first in the title.
    project: String,
    about: String,
    folder: String,
    asks: String,
    text: String,
    since: f64,
    /// The keys that ph presses for a yes and a no, where a dialog stands on the session's screen.
    keys: (String, String),
    /// Claude Code has cut what it shows, so not all of it is here.
    cut: bool,
    /// The words of the session for its command. It writes them itself, so they can be wrong.
    says: String,
    /// The command of a shell, if that is what it asks about, and what Claude Code says about why.
    command: Option<String>,
    /// What ph writes below the command of a question that it holds: its other fields, where it goes, and why it waits.
    below: String,
    why: String,
    /// It has left the screen: a yes lets Claude Code try it once more, from its list of what was stopped.
    gone: bool,
    /// Why their last answer did not get in, by ph.
    failed: String,
    /// A no ends the whole turn of that session.
    ends: bool,
    /// claude, codex or copilot, or nothing from a ph that does not say it.
    agent: String,
    /// A fact about the question that ph itself adds. It is no part of what is answered.
    note: String,
    /// A yes is remembered, and there is no other.
    lasting: bool,
    /// The answers that its screen offers by number, where they are no yes and no. What is the same question in several sessions has a word in common.
    options: Vec<Opt>,
    /// It stands on the session's screen, and is not held by ph.
    dialog: bool,
    alike: String,
    /// How old the session is, and how much it holds.
    size: String,
}

/// One of the numbered answers. One that lasts changes a setting for good.
#[derive(Clone, PartialEq, Debug)]
pub struct Opt {
    pub n: usize,
    pub words: String,
    pub recommended: bool,
    pub lasting: bool,
    /// ph says that it is the yes, or the no.
    pub is: Option<bool>,
}

/// The name of the repository that a folder is in, also when it is a worktree of it.
fn of_folder(folder: &str) -> String {
    let at = [".github/worktrees/", ".claude/worktrees/"].iter().find_map(|w| folder.split_once(w)).map_or(folder, |f| f.0);
    at.trim_end_matches('/').rsplit('/').next().unwrap_or("").into()
}

/// The command in the text of a question that ph holds, and what stands below it there. ph writes each field as `name: words` in 1 line, and one
/// with several lines as `name:` with 4 spaces before each of them. So no line of a command passes for a field, and no field for a command.
/// Only a shell runs its `command`. What another tool does can be in any of its fields, so None there, and the card shows the whole text.
fn of_ph(text: &str) -> Option<(String, String)> {
    let rows: Vec<&str> = text.split('\n').collect();
    // Above it ph says which subagent asks.
    let tool = usize::from(rows[0].starts_with("asked by its subagent: "));
    if !rows.get(tool)?.eq_ignore_ascii_case("tool: bash") {
        return None;
    }
    let at = rows.iter().position(|r| *r == "command:" || r.starts_with("command: "))?;
    let (command, end) = if let Some(one) = rows[at].strip_prefix("command: ") {
        (one.to_string(), at + 1)
    } else {
        let end = rows[at + 1..].iter().position(|r| !r.starts_with("    ")).map_or(rows.len(), |n| at + 1 + n);
        (rows[at + 1..end].iter().map(|r| &r[4..]).collect::<Vec<_>>().join("\n"), end)
    };
    let others = rows[..at].iter().enumerate().filter(|(n, r)| *n != tool && !(*n == tool + 1 && r.starts_with("folder: "))).map(|(_, r)| r).chain(&rows[end..]);
    Some((command, others.filter(|r| !r.trim().is_empty()).map(|r| format!("{r}\n")).collect()))
}

impl Ask {
    fn read(j: &J) -> Ask {
        let s = |k: &str| j.get(k).str().to_string();
        Ask { below: String::new(), note: s("note"), agent: s("agent"), failed: s("failed"), ends: j.get("ends").yes(), code: s("code"), pane: s("pane"), session: s("session"), name: s("name"), project: of_folder(j.get("folder").str()), about: s("about"), folder: s("folder"), asks: s("asks"), text: s("text"), since: j.get("since").num().unwrap_or(0.0), keys: if s("kind") == "dialog" { (s("yes"), s("no")) } else { Default::default() }, cut: j.get("cut").yes(), says: s("says"), command: None, why: String::new(), gone: j.get("gone").yes(), lasting: j.get("lasting").yes(),
            dialog: s("kind") == "dialog",
            options: j.get("options").arr().iter().map(|o| Opt { n: o.get("n").num().unwrap_or(0.0) as usize, words: flat(o.get("words").str()), recommended: o.get("recommended").yes(), lasting: o.get("lasting").yes(), is: match o.get("is").str() { "yes" => Some(true), "no" => Some(false), _ => None } }).filter(|o| (1..=9).contains(&o.n)).collect(),
            alike: s("same"), size: [("age", " old"), ("size", "")].iter().filter(|x| !s(x.0).is_empty()).map(|x| s(x.0) + x.1).collect::<Vec<_>>().join(", ") }.with_command(s("kind") == "dialog")
    }
    /// ph uses its codes again.
    fn id(&self) -> String {
        format!("ask-{}-{}", self.code, self.since)
    }
    /// The command out of what ph gave: by its name in a question that ph holds, or as Claude Code draws it on a screen. There the
    /// rows are broken, so a new row in a command cannot be told from a long one. What is answered is always the whole text.
    fn with_command(mut self, screen: bool) -> Ask {
        if !screen {
            (self.command, self.below) = of_ph(&self.text).map_or_else(Default::default, |(c, below)| (Some(c), below));
            return self;
        }
        let rows: Vec<&str> = self.text.lines().collect();
        let first = rows.iter().position(|r| !r.trim().is_empty()).unwrap_or(0);
        let head = rows.get(first).map_or("", |r| r.trim_start_matches(['\u{256d}', '\u{2500}', ' ']).trim());
        let bar = |r: &str| r.trim_start().strip_prefix('\u{2502}').map(|r| r.strip_prefix(' ').unwrap_or(r).trim_end_matches(['\u{2502}']).to_string());
        let rule = |r: &&str| r.trim_start().starts_with('\u{254c}');
        let (command, says, why): (String, String, String) = if let Some(why) = head.strip_prefix("Run anyway?") {
            let (says, command): (Vec<String>, Vec<String>) = rows.iter().filter_map(|r| bar(r)).partition(|r| r.starts_with("Claude says: "));
            (command.concat(), says.concat().replacen("Claude says: ", "", 1), why.trim().into())
        } else if head.ends_with("command") {
            let after = &rows[first + 1..];
            let end = after.iter().position(|r| r.trim_start().starts_with("Do you want")).unwrap_or(after.len());
            let (command, says, why) = if let Some(from) = after[..end].iter().position(rule) {
                let to = after[from + 1..end].iter().position(rule).map_or(end, |n| from + 1 + n);
                (after[from + 1..to].iter().map(|r| bar(r).unwrap_or_default()).collect::<String>(), after[..from].join(" "), &after[(to + 1).min(end)..end])
            } else {
                // The command stands in, and under it in the same way the words of the session.
                let from = after[..end].iter().position(|r| r.starts_with("   ")).unwrap_or(end);
                let to = after[from..end].iter().position(|r| !r.starts_with("   ")).map_or(end, |n| from + n);
                let last = if to - from > 1 { to - 1 } else { to };
                (after[from..last].iter().map(|r| r[3..].to_string()).collect(), after[last..to].join(" "), &after[to..end])
            };
            let why: Vec<String> = why.iter().filter(|r| !r.trim_start().starts_with('/')).map(|r| bar(r).unwrap_or(r.to_string()).trim().to_string()).filter(|r| !r.is_empty()).collect();
            (command, says, why.join(" "))
        } else {
            Default::default()
        };
        self.command = Some(command.trim().to_string()).filter(|c| !c.is_empty());
        self.why = why;
        if self.says.is_empty() {
            self.says = says.split_whitespace().collect::<Vec<_>>().join(" ");
        }
        // Another question on a screen: its first row, and for a folder which one.
        if self.command.is_none() {
            let folder = rows.iter().map(|r| r.trim()).find(|r| r.starts_with('/'));
            self.asks = folder.filter(|_| head.starts_with("Trust")).map_or(head.to_string(), |f| format!("trust the folder {f}"));
        }
        self
    }
    /// A question that ph reads from the screen of the session, and not one that it holds.
    fn on_screen(&self) -> bool {
        self.dialog
    }
    /// Whose it is and what it does, in one line. What matters most in the command goes before the words of the session: those
    /// could leave it out.
    /// The numbers of its answers for a yes and a no, where it has some that are a yes and a no: what it recommends itself, and the one other that does
    /// not last. What changes a setting for good is none: there ph says which is which (line), or it is answered in its tab.
    fn picks(&self) -> Option<(usize, usize)> {
        let once: Vec<&Opt> = self.options.iter().filter(|o| !o.lasting).collect();
        match once[..] {
            [a, b] if self.alike == "resume" && a.recommended != b.recommended => Some(if a.recommended { (a.n, b.n) } else { (b.n, a.n) }),
            _ => None,
        }
    }
    /// The line of its screen that is this answer, where ph names 1 as the no and at most 1 as the yes.
    fn line(&self, yes: bool) -> Option<&Opt> {
        // Nobody says yes here to what does not stand here whole.
        if yes && self.cut {
            return None;
        }
        let of = |yes: bool| self.options.iter().filter(move |o| o.is == Some(yes));
        (of(false).count() == 1 && of(true).count() < 2).then(|| of(yes).next())?
    }
    /// The words of this answer as they stand on the screen, of a question whose yes is remembered and that ph answers with keys: of its rows only 1 may begin as a yes, or as a no.
    fn row(&self, yes: bool) -> Option<&str> {
        let bare = |l: &str| l.len() - l.trim_start_matches(|c: char| " \u{276f}\u{203a}.".contains(c) || c.is_ascii_digit()).len();
        // Codex says "Trust and continue". The first row can begin so too, and is a question.
        let begins: &[&str] = if yes { &["Yes", "Trust"] } else { &["No"] };
        let mut all = self.text.lines().map(|l| l[bare(l)..].trim_end()).filter(|l| !l.ends_with('?') && begins.contains(&l.split([' ', ',']).next().unwrap_or_default()));
        all.next().filter(|_| self.lasting && self.can(yes) && all.next().is_none())
    }
    /// Whether ph can give this answer. Else it can only be given in the tab.
    fn can(&self, yes: bool) -> bool {
        // ph names no key for the yes to what it could not read whole, also once that has left the screen.
        if yes && self.cut && self.dialog && self.keys.0.is_empty() {
            return false;
        }
        !self.dialog || self.gone || self.picks().is_some() || self.line(yes).is_some() || !if yes { &self.keys.0 } else { &self.keys.1 }.is_empty()
    }
    /// What ph gets as the answer.
    fn answer(&self, yes: bool) -> String {
        let n = self.picks().map(|p| if yes { p.0 } else { p.1 }).or(self.line(yes).map(|o| o.n));
        n.map_or(if yes { "yes" } else { "no" }.into(), |n| n.to_string())
    }
    fn first(&self) -> &str {
        if self.project.is_empty() { &self.name } else { &self.project }
    }
    fn title(&self) -> String {
        format!("{}: {}", self.first(), if self.picks().is_some() { "go on from a summary?".into() } else { self.what() })
    }
    /// What it asks for, in one line.
    fn what(&self) -> String {
        let first = self.text.lines().find(|l| !l.trim().is_empty()).unwrap_or(&self.asks);
        if !self.options.is_empty() || self.lasting && first.trim_end().ends_with('?') {
            return flat(first);
        }
        let all = self.command.as_deref().map_or(Vec::new(), commands);
        let what = match (acts(&all).first(), self.said()) {
            (Some(a), _) => a.short.clone(),
            (None, Some(says)) => format!("in its own words: {}", says.trim_end_matches(['.', '?'])),
            (None, None) if all.is_empty() => self.asks.trim_end_matches('?').into(),
            (None, None) => format!("run {}", all[0].name()),
        };
        let what = flat(&what);
        format!("{}?", if what.chars().count() > 70 { format!("{}\u{2026}", what.chars().take(69).collect::<String>().trim_end()) } else { what })
    }
    /// The same where others may ask alike: for what is trusted for good with the row below it, which says for what.
    fn named(&self) -> String {
        let below = self.text.lines().filter(|l| !l.trim().is_empty()).nth(1).filter(|_| self.lasting && self.options.is_empty());
        below.map_or(self.what(), |b| format!("{} {}", self.what(), flat(b)))
    }
    /// Who asks: by what ph says, or by what stands in the question.
    fn who(&self) -> &'static str {
        match self.agent.as_str() {
            "codex" => "Codex",
            "copilot" => "Copilot",
            "" if self.text.contains("Codex") => "Codex",
            _ => "Claude Code",
        }
    }
    /// What the session says that the command does, if it says something.
    fn said(&self) -> Option<&str> {
        Some(self.says.trim()).filter(|s| s.split_whitespace().count() > 1 && !["run shell command", "run command", "run a command", "shell command"].contains(&s.to_lowercase().trim_end_matches('.')))
    }
    /// All that has to stay the same for an answer to count.
    fn same(&self) -> String {
        format!("{}|{}|{}|{}|{}", self.id(), self.keys.0, self.gone, self.note, self.text)
    }
    /// What Claude Code gives, to the letter, as rows of code. Only what cannot be seen has its number.
    fn letters(&self) -> String {
        let text: String = match (&self.command, self.on_screen()) {
            (Some(c), false) => commands(c).iter().map(|x| format!("{}\n", c[x.at.clone()].trim_end())).collect::<String>() + &self.below,
            // Without the frame that is drawn round it. Every word stays.
            _ => {
                let frame = |c: char| ('\u{2500}'..='\u{257f}').contains(&c);
                let rows = self.text.trim_end().lines().filter(|r| r.trim().is_empty() || !r.chars().all(|c| frame(c) || c == ' '));
                rows.map(|r| format!("{}\n", r.trim_start().strip_prefix(frame).map_or(r, |r| r.strip_prefix(' ').unwrap_or(r)))).collect()
            }
        };
        fence(&plain(&text))
    }
}

/// Rows of code that nothing in them can end.
fn fence(text: &str) -> String {
    let longest = text.split(|c| c != '`').map(str::len).max().unwrap_or(0).max(2);
    let f = "`".repeat(longest + 1);
    format!("{f}sh\n{text}{f}\n")
}

/// The words of the phantom for a question that ph made, from a file of its own. Of its form only what stands before the
/// command is taken: that comes from ph.
pub(super) struct Words {
    panes: Vec<String>,
    at: f64,
    text: String,
}

/// They stand in asks/PANE.md, or in asks/PANE+PANE.md for several that are one question.
fn words(dir: &Path) -> Vec<Words> {
    let files = std::fs::read_dir(dir.join("asks")).into_iter().flatten().flatten().map(|f| f.path());
    let mut all: Vec<Words> = files.filter(|p| p.extension().is_some_and(|e| e == "md")).filter_map(|p| {
        let at = p.metadata().ok()?.modified().ok()?.duration_since(std::time::UNIX_EPOCH).ok()?.as_secs_f64();
        Some(Words { panes: p.file_stem()?.to_str()?.split('+').map(String::from).collect(), at, text: std::fs::read_to_string(&p).ok()? })
    }).collect();
    all.sort_by(|a, b| b.panes.len().cmp(&a.panes.len()).then(b.at.total_cmp(&a.at)));
    all
}

/// The acts that ph holds.
fn held(command: &str) -> bool {
    let push = command.contains("push") && [" --force", " -f", " +", "--delete", "--mirror"].iter().any(|f| command.contains(f));
    push || ["gh repo edit", "gh repo create", "gh repo delete", "gh release create"].iter().any(|a| command.contains(a))
}

/// What Yes and No say where only the tab of the session can answer.
fn in_its_tab(e: &mut Entry) {
    if e.in_tab {
        e.yes = "Opens its tab, where you choose. Nothing is answered from here.".into();
    }
    if e.tab_only {
        e.no = "Nothing is pressed. The card moves down to Open, and the session goes on waiting.".into();
    }
}

/// A card for one question, or for several that the phantom has put together. It is a page as every card has one.
/// BESIDE is what the phantom or the session has asked in words meanwhile.
fn card(asks: &[&Ask], words: Option<&Words>, beside: &[(String, String, String)], whole: bool) -> Entry {
    let first = asks[0];
    let mut e = Entry::read(&J::Null);
    let all = first.command.as_deref().map_or(Vec::new(), commands);
    let body = words.map(|w| w.text.split("\n**Command").next().unwrap_or("").trim().to_string());
    let line = |start: &str| body.as_deref().and_then(|b| b.lines().find_map(|l| l.trim().strip_prefix(start))).map(|l| plain(l.trim()));
    e.title = line("# ").unwrap_or_else(|| first.title());
    let (yes, no) = if first.picks().is_some() {
        ("it goes on from a summary.", "it goes on with the whole session.")
    } else if first.gone {
        ("Claude Code may try it once more, and its check looks at it again.", "nothing happens, and it stays stopped.")
    } else if first.command.is_some() {
        ("it runs, this once. The next time it asks again.", "nothing of it runs.")
    } else if first.lasting {
        ("the session goes on, and this yes is remembered.", "it is not trusted, and the session does not go on there.")
    } else {
        ("the session goes on, this once.", "it does not do it.")
    };
    (e.yes, e.no) = (line("- **Yes:**").unwrap_or(yes.into()), line("- **No:**").unwrap_or(no.into()));
    if first.picks().is_some() && asks.len() > 1 {
        e.title = line("# ").unwrap_or_else(|| {
            let of = if asks.iter().all(|a| a.first() == first.first()) { format!("{}, ", first.first()) } else { String::new() };
            format!("{of}{} sessions: go on from a summary?", asks.len())
        });
    }
    // The very line of the screen that is pressed, also where the phantom has words of its own.
    let said = |a: &Ask, yes: bool| a.line(yes).map(|o| (o.words.clone(), o.lasting)).or_else(|| a.row(yes).map(|w| (w.to_string(), yes)));
    let answers = |(words, lasting): (String, bool)| format!("Answers: {}{}", plain(&words).trim_end_matches('.'), if lasting { ". It won't ask again." } else { "" });
    if let Some(a) = said(first, true) {
        e.yes = answers(a);
    }
    if let Some(a) = said(first, false) {
        e.no = answers(a);
    }
    // Where 1 card is for several sessions, their lines have to be the same ones, since each gets its own pressed.
    let lines = |a: &Ask| [true, false].map(|yes| said(a, yes));
    let differ = asks.iter().any(|a| lines(a) != lines(first));
    e.in_tab = differ || asks.iter().any(|a| !a.can(true));
    e.tab_only = differ || asks.iter().any(|a| !a.can(false));
    in_its_tab(&mut e);
    if !e.tab_only && asks.iter().any(|a| a.ends) {
        e.no = format!("{} It ends the whole turn of that session.", e.no.trim_end());
    }
    // The session went on without it: nothing stands still for this, so it does not stand with what does.
    (e.past, e.failed_as) = (first.gone, asks.iter().map(|a| plain(&a.failed)).find(|f| !f.is_empty()).unwrap_or_default());
    let names = asks.iter().map(|a| plain(&a.name)).collect::<Vec<_>>().join(", ");
    let (mut page, tab) = (String::new(), whose(asks, e.tab_only && e.in_tab, e.in_tab));
    if let Some(b) = &body {
        let b = b.trim_end_matches(['-', '\n', ' ']);
        let (head, rest) = if b.starts_with("# ") { b.split_once('\n').unwrap_or((b, "")) } else { ("", b) };
        page += &[head, &tab, rest.trim()].iter().filter(|p| !p.is_empty()).map(|p| format!("{p}\n\n")).collect::<String>();
        page += "*The words above are the phantom's. What follows comes from the session's own screen or command, and that is what a yes is for.*\n\n";
    } else {
        // The question stands above the page already, where it is a yes or no of ours.
        let head = if first.picks().is_none() { format!("# {}\n\n`Permission` ", e.title) } else { String::new() };
        page += &format!("{head}`{}` \u{b7} {names}\n\n", if first.gone { "Refused, and the session went on" } else { "Blocking" });
        if !tab.is_empty() {
            page += &format!("{tab}\n\n");
        }
        if !first.about.is_empty() {
            page += &format!("The session works on: {}\n\n", flat(&first.about));
        }
        if let Some(says) = first.said() {
            page += &format!("Its own words for this: \"{}\"\n\n", flat(says));
        }
        for a in asks.iter().filter(|a| a.picks().is_some() && !a.size.is_empty()) {
            page += &format!("- {}: {}\n", plain(&a.name), a.size);
        }
        if first.picks().is_some() {
            page += "\n";
        }
        if first.options.is_empty() {
            page += &format!("**Question: {}**\n\n- **Yes:** {}\n- **No:** {}\n\n", if first.command.is_some() { "may it run?" } else { "shall it go on?" }, &e.yes, e.no);
        }
        let steps = steps(&all);
        if !steps.is_empty() {
            page += "**What it does**\n\n";
            steps.iter().enumerate().for_each(|(i, s)| page += &format!("{}. {}\n", i + 1, flat(s)));
            page += "\n";
        }
        let why = if !first.why.is_empty() {
            format!("Claude Code says: {}", flat(&first.why))
        } else if acts(&all).first().is_some_and(|a| a.weight < 4) {
            "this is one of the acts that always need your own yes.".into()
        } else if first.command.is_some() {
            "Claude Code did not let it through by itself. It gives no reason.".into()
        } else {
            String::new()
        };
        if !why.is_empty() {
            page += &format!("**Why it asks:** {why}\n\n");
        }
    }
    let mut notes: Vec<String> = asks.iter().map(|a| plain(&flat(&a.note))).filter(|n| !n.is_empty()).collect();
    notes.dedup();
    notes.iter().for_each(|n| page += &format!("**ph adds:** {n}\n\n"));
    if asks.iter().any(|a| a.gone) {
        page += "**The question has left its screen:** Claude Code's own check refused this, and the session went on without it. It is not needed any more, unless you want it tried again.\n\n";
    }
    if !e.failed_as.is_empty() {
        let (how, why) = (fault(&e.failed_as), e.failed_as.trim_end_matches('.'));
        page += &format!("**Your answer {how}:** {why}. {}\n\n", if how == "did not get in" { "Nothing was run." } else { "Nothing is pressed again without your key." });
    }
    if asks.iter().any(|a| a.lasting) {
        page += "**A yes is remembered,** and it does not ask again. There is no yes for just this once.\n\n";
    }
    if asks.iter().any(|a| a.cut) {
        page += &format!("**{} itself has cut this,** so not all of it stands here. {}\n\n", first.who(), if e.in_tab { "Yes opens its tab, where you can read it whole." } else { "`t` goes to its tab." });
    }
    for a in asks {
        for (_, by, text) in beside.iter().filter(|b| b.0 == a.pane) {
            page += &says(by, text, if asks.len() > 1 { &a.name } else { "" });
        }
    }
    let keys = if e.in_tab { String::new() } else if first.on_screen() && !first.gone && first.options.is_empty() { format!(" A yes presses `{}` there, a no `{}`.", first.keys.0, first.keys.1) } else { String::new() };
    // What cannot be taken back is shown to the last letter, and never in short.
    let act = first.command.as_deref().is_some_and(|c| acts(&all).first().is_some_and(|a| a.weight < 4) || held(c));
    // The rows of a screen cannot be told from lines, and where a text after << ends only the shell knows. Neither is taken apart.
    let act = act || asks.len() > 1 || first.command.as_deref().is_some_and(|c| first.on_screen() || c.contains("<<"));
    let whole = whole || act;
    let much = if asks.iter().any(|a| a.cut) { "as much of it as there is" } else { "all of it" };
    match (whole, first.command.is_some()) {
        (true, true) if act => page += &format!("**Command**, {much}.{keys}\n\n"),
        (false, true) => page += &format!("**Command** (shortened, `a` shows all of it)\n\n{}\n", fence(&plain(&format!("{}\n{}", short(&all).trim_end(), first.below)))),
        (true, true) => page += &format!("**Command**, {much} (`a` shortens it).{keys}\n\n"),
        _ => page += &format!("**On the screen of {}**, {}.{keys}\n\n", if asks.len() > 1 { "each session" } else { "the session" }, if asks.iter().any(|a| a.cut) { "as many of its words as there are" } else { "all its words" }),
    }
    if whole || first.command.is_none() {
        for a in asks {
            if asks.len() > 1 {
                page += &format!("{}, in `{}`:\n\n", plain(&a.name), plain(&a.folder).replace('`', "'"));
            }
            page += &format!("{}\n", a.letters());
        }
    }
    // The page is what they read, and the text of each question what they answer.
    // An answer counts for both: other words of the phantom need another key.
    let beside = beside.iter().filter(|b| asks.iter().any(|a| a.pane == b.0)).map(|b| b.2.clone());
    e.asked_as = asks.iter().map(|a| a.same()).chain(body).chain(beside).collect();
    e.text = page;
    (e.id, e.kind, e.state) = (if asks.len() > 1 { format!("asks-{}", asks.iter().map(|a| a.pane.as_str()).collect::<Vec<_>>().join("-")) } else { first.id() }, "asks".into(), "open".into());
    // The same card while more sessions come to the same question.
    if first.picks().is_some() {
        e.id = format!("asks-{}-{}", first.alike.replace(|c: char| !c.is_ascii_alphanumeric(), "-"), first.options.len());
    }
    e.parts = vec![(if first.options.is_empty() { "The question" } else { "On the screen" }.into(), e.id.clone())];
    // The project stands in the title that is made here, so under it stands whose it is and what that session works on.
    e.project = if words.is_some() || first.about.is_empty() { names } else { format!("{names}   {}", flat(&first.about)) };
    (e.asked, e.holds, e.ask, e.go) = (asks.iter().map(|a| a.since).fold(f64::MAX, f64::min), !first.gone, true, first.pane.clone());
    // Who asks, by what stands in its question.
    e.step = first.who().into();
    e.of = asks.iter().map(|a| a.id()).collect();
    e
}

/// The words of the phantom or of the session on its page, as a quote and marked as whose they are.
fn says(by: &str, text: &str, name: &str) -> String {
    let (who, on) = (if by == "phantom" { "phantom" } else { "session" }, if name.is_empty() { String::new() } else { format!(", on {}", flat(name)) });
    format!("**The {who} says{on}:**\n\n{}\n", quote(text))
}
fn quote(text: &str) -> String {
    plain(text).lines().map(|l| format!("> {l}\n")).collect()
}

/// The first line of what ph asks: who asks and what for, and where the key is.
fn whose(asks: &[&Ask], tab_only: bool, in_tab: bool) -> String {
    let first = asks[0];
    if first.gone {
        return String::new();
    }
    let panes = asks.iter().map(|a| flat(&a.pane)).collect::<Vec<_>>().join(", ");
    // Each question that 1 key answers for several sessions is named.
    let mut all: Vec<String> = asks.iter().map(|a| if a.picks().is_some() { "go on from a summary?".into() } else { a.named() }).collect();
    all.dedup();
    let ask = all.join("\", \"");
    if tab_only && first.options.is_empty() {
        return super::menus::first(&panes, None);
    }
    let there = if tab_only {
        format!("{} t goes to it.", super::menus::lines(first.options.iter().map(|o| (o.n, o.words.as_str())), true))
    } else if in_tab {
        "No here presses the key there, and Yes opens its tab.".into()
    } else if first.on_screen() {
        "Yes and No here press the key there.".into()
    } else {
        "Yes and No here answer it.".into()
    };
    format!("{} asks in the tab{} {panes}: \"{ask}\" {there}", first.who(), if asks.len() > 1 { "s" } else { "" })
}

/// Words of a session in one line, where they stand between those of the card.
pub(super) fn flat(text: &str) -> String {
    plain(text).split_whitespace().collect::<Vec<_>>().join(" ")
}

/// The text with what one cannot see: a sign that turns the direction or has no width stands there by its number.
pub(super) fn plain(text: &str) -> String {
    let mut out = String::new();
    for c in text.chars() {
        match c {
            '\n' => out.push(c),
            '\t' => out += "    ",
            '\u{ad}' | '\u{34f}' | '\u{61c}' | '\u{115f}' | '\u{1160}' | '\u{17b4}' | '\u{17b5}' | '\u{180b}'..='\u{180f}' | '\u{2000}'..='\u{200f}' | '\u{2028}'..='\u{202f}' | '\u{205f}'..='\u{206f}' | '\u{3000}' | '\u{3164}' | '\u{fe00}'..='\u{fe0f}' | '\u{feff}' | '\u{ffa0}' | '\u{fff0}'..='\u{fffb}' | '\u{e0000}'..='\u{e0fff}' | '\u{a0}' => out += &format!("<U+{:04X}>", c as u32),
            c if c.is_control() => out += &format!("<U+{:04X}>", c as u32),
            c => out.push(c),
        }
    }
    out
}

/// One request to ph and its reply: the byte J, the length in 4 bytes, and JSON.
const SILENT: &str = "ph did not answer";

/// Whether ph knows answers by an ID, and says in a file what became of each.
pub(super) fn known() -> bool {
    std::env::var_os("PH_ANSWERS").is_some()
}

/// What ph says of an answer: its state, why, and how many stand before it.
#[derive(Clone, Default)]
pub(super) struct Answers {
    /// State, why, how many stand before it, and the session it is for, or nothing for the phantom.
    all: HashMap<String, (String, String, usize, String)>,
    busy: bool,
}

impl Answers {
    pub(super) fn read() -> Answers {
        let j = std::env::var_os("PH_ANSWERS").and_then(|p| std::fs::read_to_string(p).ok()).and_then(|t| json::parse(&t)).unwrap_or(J::Null);
        let one = |a: &J| (a.get("id").str().to_string(), (a.get("state").str().to_string(), a.get("why").str().to_string(), a.get("before").num().unwrap_or(0.0) as usize, a.get("pane").str().to_string()));
        Answers { all: j.get("answers").arr().iter().map(one).collect(), busy: j.get("phantom").get("does").str() == "work" }
    }
    /// The same, or nothing where ph's file cannot be read: then nobody can say that ph does not have an answer.
    pub(super) fn there() -> Option<Answers> {
        let t = std::fs::read_to_string(std::env::var_os("PH_ANSWERS")?).ok()?;
        matches!(json::parse(&t)?.get("answers"), J::Arr(_)).then(Answers::read)
    }
    /// ph has it, and as theirs.
    pub(super) fn has(&self, id: &str) -> bool {
        self.all.contains_key(id) && self.wrong(id).is_none()
    }
    /// How far it is, in words behind "you answered 14:05". Nothing where ph says nothing of it.
    pub(super) fn words(&self, id: &str) -> Option<String> {
        let (state, why, before, pane) = self.all.get(id)?;
        Some(match state.as_str() {
            _ if self.stuck(id) && state == "arrived" => format!("no effect yet: {why}"),
            "pressed" => format!("sent to {pane}, checking that it worked"),
            "done" if why == "its session goes on" => format!("{pane} goes on"),
            "done" => "the question is closed".into(),
            "read" => "the phantom has it".into(),
            "arrived" if !pane.is_empty() => format!("{pane} gets it next"),
            "arrived" if *before > 0 => format!("yours is number {}", before + 1),
            "arrived" if self.busy => "the phantom works on something else first".into(),
            "arrived" => "it has arrived".into(),
            "entered" => format!("{pane} has it"),
            "not known" => format!("ph does not know whether {pane} has it, t looks"),
            _ => return None,
        })
    }
    /// It is there and nothing comes of it, or nobody knows: so it waits for them again. It is not theirs to send anew, since it may still count.
    pub(super) fn stuck(&self, id: &str) -> bool {
        self.all.get(id).is_some_and(|(state, why, ..)| state == "not known" || state == "arrived" && !why.is_empty())
    }
    fn done(&self, id: &str) -> bool {
        self.all.get(id).is_some_and(|a| a.0 == "done")
    }
    /// Why ph cannot say whether it counted, for a question that it answered with keys.
    fn open(&self, id: &str) -> Option<String> {
        self.all.get(id).filter(|a| a.0 == "not known").map(|a| a.1.clone())
    }
    /// Why it does not count, if it does not.
    pub(super) fn wrong(&self, id: &str) -> Option<String> {
        let (state, why, ..) = self.all.get(id)?;
        match state.as_str() {
            "not entered" | "no effect" => Some(why.clone()),
            "read" if !why.is_empty() => Some(NO_PROOF.into()),
            _ => None,
        }
    }
}

pub(super) fn request(json: &str, secs: u64) -> Result<String, String> {
    let sock = std::env::var_os("PH_SOCK").ok_or("ph has no socket here")?;
    let go = || -> std::io::Result<Vec<u8>> {
        let mut s = UnixStream::connect(sock)?;
        s.set_read_timeout(Some(Duration::from_secs(secs)))?;
        s.set_write_timeout(Some(Duration::from_secs(3)))?;
        s.write_all(&[b"J".as_slice(), &(json.len() as u32).to_be_bytes(), json.as_bytes()].concat())?;
        let mut head = [0; 5];
        s.read_exact(&mut head)?;
        let mut all = Vec::new();
        s.take(u32::from_be_bytes([head[1], head[2], head[3], head[4]]) as u64).read_to_end(&mut all)?;
        Ok(all)
    };
    let all = go().map_err(|e| format!("{SILENT}, so look at the tab of the session: {e}"))?;
    let j = json::parse(&String::from_utf8_lossy(&all)).ok_or("ph said something that is no answer")?;
    if j.get("ok").yes() { Ok(j.get("text").str().into()) } else { Err(j.get("err").str().into()) }
}

/// With an ID ph takes the same only once, so what it did not confirm is asked again, and it says what became of it.
fn ask_again(json: &str, secs: u64) -> Result<String, String> {
    let mut how = request(json, secs);
    for _ in 0..2 {
        if !how.as_ref().is_err_and(|e| e.starts_with(SILENT)) {
            break;
        }
        clock::sleep(Duration::from_millis(500));
        how = request(json, secs);
    }
    how
}

/// A message for the phantom with its ID. ph takes it only from this process and right after a key here.
pub(super) fn floor(text: &str, name: &str) -> Result<String, String> {
    ask_again(&format!("{{\"op\":\"floor\",\"v\":5,\"id\":{},\"text\":{}}}", json::quote(name), json::quote(text)), 3).or_else(|why| match why.starts_with(SILENT) {
        // It has it, and only its reply did not come.
        true if Answers::read().all.contains_key(name) => Ok(String::new()),
        true => Err(SILENT.into()),
        false => Err(why),
    })
}

/// Each answer goes to ph with the very text of its question. What ph took, with the ID that it knows it by, and what not.
fn hand_in(its: Vec<Ask>, name: &str, yes: bool, no: &str) -> (Vec<(Ask, String)>, Vec<String>) {
    let (mut done, mut bad) = (Vec::new(), Vec::new());
    let several = its.len() > 1;
    for (i, a) in its.into_iter().enumerate() {
        let one = format!("{name}-{i}");
        let id = if known() { format!(",\"id\":{}", json::quote(&one)) } else { String::new() };
        // A question that ph holds takes the words of a no itself.
        let words = if a.on_screen() { "" } else { no };
        let json = format!("{{\"op\":\"answer\",\"v\":5,\"name\":{},\"text\":\"{}\",\"title\":{},\"data\":\"{}\"{id}}}", json::quote(&a.code), a.answer(yes), json::quote(words), b64(&a.text));
        // What has left the screen is looked up in a list first, and that takes ph some seconds.
        let wait = if a.gone { 10 } else { 3 };
        let how = if id.is_empty() { request(&json, wait) } else { ask_again(&json, wait) };
        let how = how.and_then(|h| match h.split_once(": ") {
            Some(("not entered" | "no effect" | "not known", why)) => Err(why.to_string()),
            _ => Ok(h),
        });
        match how {
            Ok(_) => done.push((a, one)),
            Err(why) => bad.push(if several { format!("{}: {why}", a.name) } else { why }),
        }
    }
    (done, bad)
}

/// What ph puts under the words, so that the session knows where they come from. It is entered too, so the card shows it, to the
/// letter of ph (src/core/tell.rs there). CARD is its three signs, or nothing where a session waits without a card of the phantom.
pub(super) fn given(card: &str) -> String {
    let card = if card.is_empty() { "the card of this session".into() } else { format!("card {card}") };
    format!("(Given by the host user with their own key on {card} of the Phantom Floor.)")
}

/// Whether ph can enter an answer in a session. An older one cannot, and the card says so.
pub(super) fn enters() -> bool {
    std::env::var_os("PH_ASKS").is_some() && request("{\"op\":\"enter\",\"text\":\"ready\",\"v\":5}", 3).is_ok()
}

/// These very words into that session, as an answer of the host user. ph takes it only from this process and right after a key here,
/// and only while the session with that ID is in the pane, where one is given.
pub(super) fn enter(pane: &str, session: &str, card: &str, yes: bool, title: &str, words: &str, name: &str) -> Result<String, String> {
    let id = if name.is_empty() || !known() { String::new() } else { format!(",\"id\":{}", json::quote(name)) };
    let session = if session.is_empty() { String::new() } else { format!(",\"session\":{}", json::quote(session)) };
    let json = format!("{{\"op\":\"enter\",\"v\":5,\"pane\":{},\"name\":{},\"text\":\"{}\",\"title\":{},\"data\":\"{}\"{id}{session}}}", json::quote(pane), json::quote(card), if yes { "yes" } else { "no" }, json::quote(title), b64(words));
    // Without an ID ph is heard out: it says within 4 s whether the words went in, and a second time they would stand there twice.
    let how = if id.is_empty() { request(&json, 10) } else { ask_again(&json, 3) }?;
    match how.split_once(": ").unwrap_or((&how, "")) {
        ("not entered", why) => Err(why.into()),
        ("not known", why) => Ok(format!("ph does not know whether {pane} has it, t looks: {why}")),
        ("queued", _) => Ok(format!("{pane} is at work and gets it next")),
        _ => Ok(format!("{pane} has it")),
    }
}

pub(super) const NOT_YET: &str = "ph cannot pass your answer on yet. Its next version does, and until then t goes to the tab";

/// ph holds a question only once we have said that we can answer. One that does not know this asks in the tabs, as ever.
pub(super) fn ready() {
    if std::env::var_os("PH_ASKS").is_some() {
        let _ = request("{\"op\":\"answer\",\"text\":\"ready\",\"v\":5}", 3);
    }
}

/// ph takes the letters that the board names, and hands them over after one C-a. Known by its reply, which has those letters and nothing else, and then for good.
pub(super) static ONE: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
pub(super) fn one() -> bool {
    ONE.load(std::sync::atomic::Ordering::Relaxed)
}

/// Our words name the key as somebody has to press it. In a ph that takes no letters from us, the first C-a is its own: there they need 2. Outside of ph 1 is enough.
pub(super) fn keys(words: &str) -> String {
    static OUTSIDE: std::sync::LazyLock<bool> = std::sync::LazyLock::new(|| std::env::var_os("PH_PANE").is_none_or(|p| p.is_empty()));
    if one() || *OUTSIDE { words.replace("C-a C-a", "C-a") } else { words.into() }
}

/// Tells ph which letters answer here after a C-a, each time they change, one after the other.
pub(super) fn letters() -> Option<mpsc::Sender<String>> {
    std::env::var_os("PH_ASKS")?;
    let (to, all) = mpsc::channel::<String>();
    std::thread::spawn(move || {
        for l in all {
            if request(&format!("{{\"op\":\"answer\",\"text\":\"ready\",\"v\":5,\"data\":\"{}\"}}", b64(&l)), 3).is_ok_and(|t| !t.is_empty() && t.chars().all(|c| l.contains(c))) && !ONE.swap(true, std::sync::atomic::Ordering::Relaxed) {
                super::FRESH.store(true, std::sync::atomic::Ordering::Relaxed);
            }
            #[cfg(test)]
            clock::end();
        }
    });
    Some(to)
}

/// A session that waits by itself: its question as a page, with what a yes and a no enter there. At a menu it says who asks what and what the lines are,
/// and the words of the phantom or the session stand below. Those can wait for no answer here: ph types nothing over a menu.
pub(super) fn wait_card(e: &mut Entry, menu: Option<&super::menus::Menu>) {
    e.there = menu.map_or(String::new(), |m| m.ask.clone());
    let about = if e.about.is_empty() { String::new() } else { format!("The session works on: {}\n\n", plain(&e.about)) };
    let mut page = format!("# {}\n\n`Waits for you` \u{b7} {}\n\n", plain(&e.headline()).trim(), plain(&e.project));
    if e.menu_since > 0.0 {
        (e.in_tab, e.tab_only) = (true, true);
        in_its_tab(e);
        let words = if e.by.is_empty() { String::new() } else { says(&e.by, &e.message, "") };
        page += &format!("{}\n\n{words}{}{about}A comment here goes to the phantom.\n", super::menus::first(&e.go, menu), if words.is_empty() { "" } else { "\n" });
    } else {
        page += &format!("{about}**Question**\n\n{}", quote(&e.message));
        let more = |s: &str| if s.is_empty() { String::new() } else { format!(" {}", plain(s)) };
        (e.yes, e.no) = (format!("enters \"{}\" in the session.{}", e.enter.0, more(&e.does.0)), format!("enters \"{}\" in the session.{}", e.enter.1, more(&e.does.1)));
        page += &format!("\n- **Yes:** {}\n- **No:** {}\n\nYour comments go in behind it, and ph adds: {}\n", e.yes, e.no, given(""));
    }
    // Words that a menu came over are another question than those alone.
    e.asked_as = if e.menu_since > 0.0 { format!("{}||{}", e.message, e.menu_since) } else { format!("{}|{}", e.message, e.enter.0) };
    (e.text, e.ask, e.parts) = (page, true, vec![("The question".into(), e.id.clone())]);
}

/// The answer to a question of an agent, once ph has it: the IDs that ph knows it by, and what the questions were. Its row stays until
/// something has come of it, and for most of a minute after their key.
pub(super) struct Given {
    pub at: f64,
    ids: Vec<String>,
    same: Vec<String>,
    /// Whose questions they were: that these sessions wait is said by this row.
    pub panes: Vec<String>,
}

/// So long after their key it says what came of it, in seconds, also if ph says nothing any more. ph itself needs up to 48.
const MINUTE: f64 = 55.0;

/// What a yes that did not count is called: where keys were pressed, it did get in.
pub(super) fn fault(why: &str) -> &'static str {
    let went_in = ["the keys were pressed", "Claude Code has it", "ph stopped", "ph has not said", "r was pressed", "its session has ended since"];
    if went_in.iter().any(|w| why.starts_with(w)) { "may have had no effect" } else { "did not get in" }
}

const NO_PROOF: &str = "ph has no proof that it was your key";
/// ph says that of an answer to the phantom once it is read, and of one to a session at once. Where some of several sessions have it, the reason is said as it is.
pub(super) fn unproved(why: &str) -> bool {
    [NO_PROOF, "ph has seen no key of the host user"].iter().any(|w| why.contains(w)) && !why.contains(" have it. ")
}

/// The same as a sentence for its row. Where the same words still stand on the screen it can be the next question, or a program that has read
/// the key and is slow: ph cannot tell, and a second yes could then count twice. So they are sent to the tab first, and not asked to answer again.
pub(super) fn failed(pane: &str, why: &str) -> String {
    if !still(why) {
        return format!("your answer {}: {why}", fault(why));
    }
    format!("{} still asks the same after your answer: look in its tab first", if pane.is_empty() { "the session" } else { pane })
}

pub(super) fn still(why: &str) -> bool {
    why == "the keys were pressed, and the question still stands on its screen"
}

pub(super) const REWRITTEN: &str = "another program has changed this page: Backspace, open it again, and read it";
/// ph refused it since another session is in that pane by now. Once more would be refused too, until the phantom asks anew.
pub(super) const OTHER: &str = "another session is in that pane now, so tell the phantom";
/// And then it can go to that one.
pub(super) const ANEW: &str = "not sent: another session is there, asked anew. Your answer is kept, send it again";

/// What they can do about an answer that was not sent, on its row.
pub(super) fn again(why: &str) -> &'static str {
    if why.contains(OTHER) { "tell the phantom" } else { "send it again" }
}

/// What became of an answer that was on its way.
pub(super) enum Reply {
    /// The words for a session.
    Entered(String, String, Result<String, String>),
    /// What the store sends or writes down, and what ph has with the ID that it is given back.
    Job(String, Result<String, String>),
    /// The card has the words of an answer that came back: its line in .wrote and the ID there.
    Again(String, String),
    /// Why ph did not go to a tab.
    Focus(String),
    /// Which card, what ph took and what not, and for a yes or no the words that go along. At the end what was answered.
    Asks { id: String, done: Vec<(Ask, String)>, bad: Vec<String>, yes: bool, words: String, title: String, what: String },
}

/// What they wrote to the phantom on a row that is in no file: which question it was, and when.
pub(super) const WROTE: &str = ".wrote";

/// By this a question is known that they moved down.
pub(super) fn low_mark(e: &Entry) -> String {
    let mut h = std::collections::hash_map::DefaultHasher::new();
    // ph can name 2 menus of a session by the same words and the same time, so what was read of one counts too.
    std::hash::Hash::hash(if e.of.is_empty() { e.text.as_str() } else { "" }, &mut h);
    format!("{} {:016x}", mark(e), std::hash::Hasher::finish(&h))
}
/// The question on such a row as it is now, in a line of its own. Another one, or new words of the phantom, make it another.
pub(super) fn mark(e: &Entry) -> String {
    let mut h = std::collections::hash_map::DefaultHasher::new();
    std::hash::Hash::hash(&(&e.asked_as, e.asked as i64), &mut h);
    format!("{} {:016x}", e.id, std::hash::Hasher::finish(&h))
}

/// When, and by which ID ph knows the answer, or nothing where ph knows none.
pub(super) fn wrote(dir: &Path) -> HashMap<String, (f64, String)> {
    let all = std::fs::read_to_string(dir.join(WROTE)).unwrap_or_default();
    all.lines().filter_map(|l| {
        let mut w = l.rsplitn(3, ' ');
        let (id, at, mark) = (w.next()?, w.next()?, w.next()?);
        Some((mark.to_string(), (at.parse().ok()?, if id == "-" { String::new() } else { id.to_string() })))
    }).collect()
}

/// Those of the last two days, and this one.
pub(super) fn write_down(dir: &Path, mark: &str, at: f64, id: &str) -> std::io::Result<()> {
    let mut all = wrote(dir);
    all.retain(|_, t| at - t.0 < 172800.0);
    all.insert(mark.into(), (at, id.into()));
    put(dir, &all)
}

/// It was not sent, so it has no answer.
fn strike(dir: &Path, mark: &str) -> std::io::Result<()> {
    let mut all = wrote(dir);
    all.remove(mark);
    put(dir, &all)
}

/// Until when the words on this question went out with the last answer to it. One that the last Floor sent and that ph does not know did not
/// arrive: it is struck, and all of them are still to be sent. The oldest is the time of the first of these words.
pub(super) fn sent_until(dir: &Path, mark: &str, oldest: f64) -> f64 {
    let states = Answers::read();
    let Some((at, id)) = wrote(dir).remove(mark) else { return 0.0 };
    if at < oldest || states.all.contains_key(&id) && states.wrong(&id).is_none() {
        return at;
    }
    let _ = strike(dir, mark);
    0.0
}

/// The question of a session, which is in no file.
pub(super) fn is_row(id: &str) -> bool {
    ["ask-", "asks-", "wait-"].iter().any(|s| id.starts_with(s))
}

fn put(dir: &Path, all: &HashMap<String, (f64, String)>) -> std::io::Result<()> {
    let new = dir.join(format!("{WROTE}.new"));
    std::fs::write(&new, all.iter().map(|(m, (t, id))| format!("{m} {t} {}\n", if id.is_empty() { "-" } else { id })).collect::<String>())?;
    std::fs::rename(new, dir.join(WROTE))
}

/// How words begin that were written on another question of the same session.
const EARLIER: &str = "On your earlier question \"";

/// The row of a session can ask something else now than when they wrote on it: then the words say which question they are about, here and where
/// they go. WAS is the title that they stood under. When the same is asked again they are as they wrote them.
pub(super) fn about(e: &mut Entry, was: &str) {
    let on = |title: &str| format!("{EARLIER}{title}\": ");
    if !e.id.starts_with("wait-") {
        return;
    }
    for n in e.notes.iter_mut().chain(&mut e.whole).filter(|n| !n.text.trim().is_empty()) {
        if let Some(own) = n.text.strip_prefix(&on(&e.title)) {
            n.text = own.into();
        } else if was != e.title && !n.text.starts_with(EARLIER) {
            n.text = on(was) + &n.text;
        }
    }
}

/// By which 2 Floors know the same comment: each has a time of its own for it, and one may say already which earlier question it was on.
pub(super) fn word(n: &Note) -> (String, String) {
    (n.part.clone(), own_words(&n.text).into())
}
/// A comment without the earlier question that stands before it.
pub fn own_words(text: &str) -> &str {
    text.strip_prefix(EARLIER).and_then(|t| t.split_once("\": ")).map_or(text, |t| t.1).trim()
}
/// Those of a card that are not sent.
pub(super) fn row_words(e: &Entry) -> Vec<(String, String)> {
    e.notes.iter().chain(&e.whole).filter(|n| n.sent.is_none()).map(word).collect()
}

/// Their comments on such a page as one line, since that is what a session gets. Those on an earlier question come last.
pub(super) fn comments(e: &Entry) -> String {
    let flat = |s: &str| s.split_whitespace().collect::<Vec<_>>().join(" ");
    let mut new: Vec<&Note> = e.notes.iter().chain(&e.whole).filter(|n| n.sent.is_none() && !n.text.trim().is_empty()).collect();
    new.sort_by_key(|n| n.text.starts_with(EARLIER));
    let on = new.iter().map(|n| if n.quote.trim().is_empty() { flat(&n.text) } else { format!("on \"{}\": {}", flat(&n.quote).chars().take(80).collect::<String>(), flat(&n.text)) });
    on.collect::<Vec<_>>().join("; ")
}

impl App {
    /// Once a second: what is asked now, and what the phantom says to it. True when that is something else.
    pub(super) fn hear_asks(&mut self) -> bool {
        let came = self.what_came();
        self.new_asks() || came
    }

    /// What has come of the answers that ph has pressed. True when a row changes by it.
    fn what_came(&mut self) -> bool {
        if self.given.is_empty() {
            return false;
        }
        let states = Answers::read();
        let mut changed = false;
        let open = self.open.as_ref().filter(|_| self.entry).map(|o| o.id.clone());
        for (id, g) in std::mem::take(&mut self.given) {
            let late = now() - g.at > MINUTE;
            let done = g.ids.iter().all(|i| states.done(i));
            let why = g.ids.iter().find_map(|i| states.wrong(i).or_else(|| states.open(i))).or((late && !done).then(|| "ph has not said what came of it".into()));
            if why.is_none() && !(late && done) {
                self.given.insert(id, g);
                continue;
            }
            changed = true;
            if let Some(why) = why {
                // The question may stand there again, and another try is another answer.
                self.answered.retain(|a| !g.same.contains(a));
                *self.tries.entry(id.clone()).or_insert(0) += 1;
                if let Some(e) = self.entries.iter_mut().find(|e| e.id == id) {
                    // The foot stands on whichever card is open, so on another one it has to say whose answer that was.
                    let title = if open.as_ref() == Some(&e.id) { String::new() } else { format!("{}: ", e.told()) };
                    self.says = title + &failed(&e.go, &why);
                    // Also where it failed before a list was laid over the cards: so the list that comes now does not call it new.
                    (e.given, e.failed_as) = (true, why);
                }
            }
        }
        changed
    }

    /// Something has come of each: what its sessions wait for now is another thing.
    pub(super) fn all_done(&self, g: &Given) -> bool {
        g.ids.iter().all(|i| self.states.done(i))
    }

    /// The rows of the answers that ph has pressed: how far each is.
    pub(super) fn show_given(&self, cards: &mut [Entry]) {
        for e in cards {
            if let Some(g) = self.given.get(&e.id) {
                (e.state, e.holds, e.wrote, e.past, e.given) = ("progress".into(), false, g.at, false, true);
                // The one that is least far.
                let least = g.ids.iter().find(|i| !self.states.done(i)).or(g.ids.first());
                e.how = least.and_then(|i| self.states.words(i)).unwrap_or_default();
            }
        }
    }

    fn new_asks(&mut self) -> bool {
        let all = std::env::var_os("PH_ASKS").and_then(|f| std::fs::read_to_string(f).ok()).and_then(|t| json::parse(&t));
        let Some(all) = all else { return false };
        // One that has its answer may stand in the file for a moment longer.
        let mut new: Vec<Ask> = all.arr().iter().map(Ask::read).filter(|a| !self.answered.contains(&a.same())).collect();
        for a in &mut new {
            let its = self.entries.iter().find(|e| e.work.as_ref().is_some_and(|w| w.is_with(&a.pane)));
            a.project = its.map_or(std::mem::take(&mut a.project), |e| e.project.clone());
            // It stays with the session that asked it first.
            if let Some(old) = self.asks.iter().find(|o| o.same() == a.same()) {
                a.session = old.session.clone();
            }
        }
        let words = words(&self.dir);
        let now = format!("{:?}{:?}", new.iter().map(|a| (a.same(), &a.project)).collect::<Vec<_>>(), words.iter().map(|w| (&w.panes, w.at.to_bits())).collect::<Vec<_>>());
        if now == self.asked {
            return false;
        }
        (self.asks, self.words, self.asked) = (new, words, now);
        true
    }

    /// The cards for all that is asked now. Several questions are one card only where the phantom has said so.
    pub(super) fn ask_cards(&self) -> Vec<Entry> {
        let mut left: Vec<&Ask> = self.asks.iter().collect();
        let mut out = Vec::new();
        for w in &self.words {
            // Words that are older than the question were for another one.
            let (its, rest): (Vec<&Ask>, Vec<&Ask>) = left.iter().partition(|a| w.panes.contains(&a.pane) && w.at > a.since);
            if !its.is_empty() {
                out.push(self.ask_card(&its, Some(w)));
                left = rest;
            }
        }
        while !left.is_empty() {
            let a = left.remove(0);
            // The same question with the very same answers is asked once, for all sessions that stand at it.
            let (more, rest): (Vec<&Ask>, Vec<&Ask>) = left.iter().partition(|b| a.picks().is_some() && a.alike == b.alike && a.options == b.options);
            out.push(self.ask_card(&[vec![a], more].concat(), None));
            left = rest;
        }
        out.sort_by(|a, b| a.asked.total_cmp(&b.asked));
        out
    }

    fn ask_card(&self, asks: &[&Ask], words: Option<&Words>) -> Entry {
        let mut e = card(asks, words, &self.said_there, false);
        if self.wholes.contains(&e.id) {
            e = card(asks, words, &self.said_there, true);
        }
        e
    }

    /// Its three signs are in .shorts, where the store writes them once it has the list: the last line for a question in it counts.
    pub(super) fn sign(&self, cards: &mut [Entry]) {
        let all = std::fs::read(self.dir.join(".shorts")).map_or(String::new(), |b| String::from_utf8_lossy(&b).into_owned());
        for e in cards.iter_mut().filter(|e| !e.of.is_empty()) {
            let its = all.lines().rev().find_map(|l| l.split_once(' ').filter(|(_, l)| l.split_once(' ').is_some_and(|(k, id)| id == e.id && e.of.iter().any(|o| o == k))));
            e.short = its.map_or(String::new(), |l| l.0.into());
        }
    }

    /// How the store hears of the question of a session. One from ph is in no file, so its panes and questions go along.
    pub(super) fn for_store(&self, e: &Entry) -> String {
        if e.of.is_empty() {
            return e.id.clone();
        }
        let list = |of: Vec<&String>| of.iter().map(|x| json::quote(x)).collect::<Vec<_>>().join(",");
        format!("[{},[{}],[{}]]", json::quote(&e.id), list(self.asks.iter().filter(|a| e.of.contains(&a.id())).map(|a| &a.pane).collect()), list(e.of.iter().collect()))
    }

    /// a: all of what it asks, or the short form again.
    pub(super) fn ask_whole(&mut self, e: usize) {
        let id = self.entries[e].id.clone();
        if !self.wholes.remove(&id) {
            self.wholes.insert(id);
        }
        // Its page is made anew right behind this key, and not at the next full second.
        self.asks_due = true;
        super::FRESH.store(true, std::sync::atomic::Ordering::Relaxed);
    }

    /// The answer goes to ph with the very text of each question, right after their key here. What they wrote goes to the
    /// session along with it, and without an answer to the phantom, while the question stays.
    pub(super) fn ask_send(&mut self, was: usize) {
        // What another Floor has sent or taken away meanwhile does not go out from here.
        self.take_row(was, false);
        let e = &self.entries[was];
        let (id, title, pane, words) = (e.id.clone(), e.title.clone(), e.go.clone(), comments(e));
        let refuse = |app: &mut App, why: String| {
            app.refused = Some((id.clone(), why.clone()));
            app.says = why;
            app.fit();
        };
        let Some((yes, None)) = e.said else {
            if words.is_empty() {
                return refuse(self, "yes or no first, or a comment".into());
            }
            let still = match e.said {
                _ if e.over => "which waits no more",
                Some((true, _)) => "answered with yes",
                Some(_) => "answered with no",
                None => "it still waits",
            };
            let text = format!("On the Phantom Floor, on the question \"{title}\" (session {pane}, {still}), the owner says:\n    {words}\n    Answer it on the card: asks/{pane}.md beside the cards.\n");
            let (at, name) = (now(), self.name(was, &text));
            if let Err(why) = write_down(&self.dir, &mark(&self.entries[was]), at, &name) {
                return refuse(self, format!("not sent: {why}. Your words are kept, send it again"));
            }
            let what = self.entries[was].going();
            self.sent_words(was, at);
            self.job(Job::Tell(id.clone(), name, text));
            return self.leave(was, at, what);
        };
        // They have read the page, so it has to be the one that was made here: a file any program can change.
        if self.open.as_ref().is_some_and(|o| self.entry && o.e == was && !o.as_made()) {
            return refuse(self, REWRITTEN.into());
        }
        if self.entries[was].of.is_empty() {
            let word = if yes { &self.entries[was].enter.0 } else { &self.entries[was].enter.1 };
            let line = if words.is_empty() { word.clone() } else { format!("{word}. {words}") };
            if !self.enters {
                return refuse(self, NOT_YET.into());
            }
            let to = self.replies.0.clone();
            let (name, session) = (self.name(was, &line), self.whose(&id));
            clock::spawn(move || drop(to.send(Reply::Entered(id, name.clone(), enter(&pane, &session, &pane, yes, &title, &line, &name)))));
            let at = now();
            let what = self.entries[was].going();
            self.sent_words(was, at);
            return self.leave(was, at, what);
        }
        let its: Vec<Ask> = self.asks.iter().filter(|a| self.entries[was].of.contains(&a.id())).cloned().collect();
        // While a comment was typed the card stayed as it was, and ph can have taken its question away meanwhile.
        if its.len() < self.entries[was].of.len() {
            return refuse(self, "not sent: the question is over. Your words are kept".into());
        }
        // No key comes here with such an answer. It is the last look before something is pressed.
        if its.iter().any(|a| !a.can(yes)) {
            return refuse(self, "not sent: only its tab can answer this. Your words are kept".into());
        }
        let to = self.replies.0.clone();
        // The same card comes again with other sessions, and their answer is another one.
        let name = self.name(was, &format!("{} {}", if yes { "yes" } else { "no" }, its.iter().map(|a| a.id()).collect::<Vec<_>>().join(" ")));
        clock::spawn(move || {
            let word = if yes { "yes" } else { "no" };
            let (done, bad) = hand_in(its, &name, yes, if yes { "" } else { &words });
            let _ = to.send(Reply::Asks { id, done, bad, yes, words, title, what: word.into() });
        });
        // The words went along with it.
        let at = now();
        let what = self.entries[was].going();
        self.sent_words(was, at);
        self.leave(was, at, what);
    }

    /// An answer is on its way: its card leaves what waits for them, and the list is there. Nobody stands still for ph.
    pub(super) fn leave(&mut self, was: usize, at: f64, what: String) {
        self.goes_anew(was);
        let e = &mut self.entries[was];
        self.away.insert(e.id.clone(), Away { at, was: (e.state.clone(), e.holds), what: what.clone(), mark: mark(e), ..Away::default() });
        (e.state, e.holds, e.wrote, e.away) = ("progress".into(), false, at, true);
        // Why an answer before did not get in has been read by now.
        e.failed_as.clear();
        let id = e.id.clone();
        (self.refused, self.over, self.open, self.spare, self.entry, self.at) = (None, None, None, (None, None), false, At::Page);
        self.places.remove(&id);
        super::sorted(&mut self.entries, &self.dir);
        self.sel = self.stays(was).or((0..self.entries.len()).find(|i| !self.hidden(*i))).unwrap_or(0);
        self.says = format!("sending: {what}");
        self.settle();
    }

    /// What became of an answer. True if there was one.
    pub(super) fn hear_replies(&mut self) -> bool {
        let Ok(r) = self.replies.1.try_recv() else { return false };
        match r {
            Reply::Entered(id, name, how) => {
                let mark = self.away.get(&id).map(|a| a.mark.clone());
                match (how, self.later.remove(&id)) {
                    // A card is in a file, and only what is sent is written there as sent.
                    (Ok(how), Some(job)) => {
                        self.says = self.at_foot(&id, how);
                        if let Some(m) = mark {
                            let _ = write_down(&self.dir, &m, now(), &name);
                        }
                        if let Some(a) = self.away.get_mut(&id) {
                            a.entered = true;
                        }
                        self.job(job);
                    }
                    (Ok(how), None) => {
                        self.says = self.at_foot(&id, how);
                        self.away.remove(&id);
                        self.has(&id);
                        if let Some(m) = mark {
                            let _ = write_down(&self.dir, &m, now(), &name);
                        }
                    }
                    (Err(why), _) => {
                        self.not_sent(&id, why);
                        self.has(&id);
                    }
                }
            }
            Reply::Job(id, how) if self.away.get(&id).is_some_and(|a| !a.record.is_empty() && (a.has || a.entered || how.is_ok())) => self.arrived(id, how.err()),
            Reply::Job(id, Ok(name)) => {
                let (at, what) = self.away.remove(&id).map_or_else(|| (now(), String::new()), |a| (a.at, a.what));
                self.has(&id);
                self.says = if what.is_empty() { format!("you answered {}, it has arrived", clock(at)) } else { format!("sent: {what}") };
                // What it was sent as came back from the store. One that went into a session has that already, and there it matters more.
                let had = wrote(&self.dir);
                if let Some(e) = self.entries.iter().find(|e| e.id == id && !e.ask && had.get(&mark(e)).is_none_or(|w| w.0 < at)) {
                    let _ = write_down(&self.dir, &mark(e), at, name.trim());
                }
            }
            Reply::Job(id, Err(why)) => {
                self.not_sent(&id, why);
                self.has(&id);
            }
            Reply::Again(line, name) => {
                self.returns.remove(&line);
                // Unless they have answered once more since.
                if wrote(&self.dir).get(&line).is_some_and(|w| w.1 == name) {
                    let _ = strike(&self.dir, &line);
                }
            }
            // No answer: it is for no question and touches no row, only the line.
            Reply::Focus(why) => {
                self.says = why;
                return true;
            }
            Reply::Asks { id, done, bad, yes, words, title, what } => {
                self.asks.retain(|a| !done.iter().any(|d| d.0.same() == a.same()));
                for (a, _) in &done {
                    // With others that were refused it has no row of its own, so ph alone says whether it still waits.
                    if bad.is_empty() {
                        self.answered.push(a.same());
                    }
                    if !words.is_empty() && (yes || a.on_screen()) {
                        self.ask_follow(a, title.clone(), yes, words.clone());
                    }
                }
                // What went to nobody has not arrived.
                let bad = if done.is_empty() && bad.is_empty() { vec!["the question is over".to_string()] } else { bad };
                if bad.is_empty() {
                    let at = self.away.remove(&id).map_or_else(now, |a| a.at);
                    self.has(&id);
                    // A ph that says nothing of it in its file does not know IDs here.
                    self.states = Answers::read();
                    if done.iter().all(|d| self.states.all.contains_key(&d.1)) {
                        let (same, ids) = done.iter().map(|(a, i)| (a.same(), i.clone())).unzip();
                        let panes = done.iter().map(|d| d.0.pane.clone()).collect();
                        // More sessions may stand at the same question, and theirs is open still.
                        let id = if done.iter().any(|d: &(Ask, String)| !d.0.options.is_empty()) { format!("{id} {}", done[0].1) } else { id };
                        self.given.insert(id, Given { at, ids, same, panes });
                    }
                    self.says = format!("{} has your {}", done.iter().map(|a| a.0.name.clone()).collect::<Vec<_>>().join(", "), what);
                } else {
                    let some = if done.is_empty() { String::new() } else { format!("{} of {} have it. ", done.len(), done.len() + bad.len()) };
                    self.not_sent(&id, format!("{some}{}", bad.join("; ")));
                }
            }
        }
        // All rows as they are now, from what is in the files and what is in memory.
        self.asks_due = true;
        self.list();
        true
    }

    /// What ph said of an answer, for the line at the foot. That one stands on whichever card is open, and t there leads to the tab of that card. So what
    /// asks for a look at the tab has the title of its card and no key, but for on the card itself.
    fn at_foot(&self, id: &str, how: String) -> String {
        let open = self.entry && self.open.as_ref().is_some_and(|o| o.id == id);
        match self.entries.iter().find(|e| e.id == id) {
            Some(e) if !open && how.contains(", t looks") => format!("{}: {}", e.told(), how.replacen(", t looks", "", 1)),
            _ => how,
        }
    }

    /// Nothing of it is on its way any more: what is still not sent is what the disk keeps of it.
    fn has(&mut self, id: &str) {
        match self.entries.iter().position(|e| e.id == id) {
            // What they took away meanwhile is only in this file, and the store has it still.
            Some(e) if self.entries[e].ask || self.entries[e].drafts() > 0 || super::typed(&self.dir, id, "json").exists() => drop(self.save(e)),
            Some(_) => {
                self.unsaved.remove(id);
                super::drop_typed(&self.dir, id);
            }
            None if is_row(id) => {
                self.row_words.remove(id);
                super::drop_typed(&self.dir, id);
            }
            None => {}
        }
    }

    /// ph has the answer to a card, so it never counts as not sent again. It is written down beside the screen, and that is tried until it works. WHY is
    /// what went wrong with it.
    fn arrived(&mut self, id: String, why: Option<String>) {
        let Some(a) = self.away.get_mut(&id) else { return };
        let (first, record, at) = (!a.has, a.record.clone(), a.at);
        // That is the last word of ph, so it's no use to try it again: the card waits for a key once more, and the next try has a new name.
        if !first && why.as_ref().is_some_and(|w| unproved(w)) {
            // What was picked is no answer until its own key is pressed again, as with one that comes back later.
            a.filed = true;
            let (name, mark) = (a.name.clone(), a.mark.clone());
            let _ = strike(&self.dir, &mark);
            // As after a card was put up again: with that time the next try has a new name, also after a new start.
            let _ = write_down(&self.dir, &format!("{id} back"), now(), "");
            self.not_sent(&id, NO_PROOF.into());
            // Its session has it all the same, under a name of its own, so the next key sends only the message, and that under a new one.
            let j = json::parse(&record).unwrap_or(J::Null);
            let tell = j.get("tell").str();
            if let Some(i) = self.entries.iter().position(|e| e.id == id).filter(|_| tell != name) {
                // All else stays as it went out, also where they have written something on the card since.
                let allows = tell.find('.').map_or("", |at| &tell[at..]);
                let record = record.replace(&json::quote(tell), &json::quote(&self.name_with(i, j.get("text").str(), allows)));
                let _ = super::write_typed(&self.dir, &id, "doubt", &record);
                self.doubts.insert(id, super::Doubt { record, away: None });
            }
            return;
        }
        a.has = true;
        if first {
            self.says = why.map_or(format!("sent: {}", a.what), |why| format!("its session has it, and the phantom does not: {why}"));
            // One that went into a session has its line already, and there it matters more.
            if wrote(&self.dir).get(&a.mark).is_none_or(|w| w.0 < at) {
                let _ = write_down(&self.dir, &a.mark, at, &a.name);
            }
            if let Some(e) = self.entries.iter_mut().find(|e| e.id == id) {
                (e.away, e.how) = (false, "it has arrived".into());
            }
            return self.job(Job::Send(id, record));
        }
        let Some(why) = why else {
            self.away.remove(&id);
            return self.has(&id);
        };
        self.says = format!("it has arrived, and is not written down yet: {}", why.lines().last().unwrap_or(""));
        let Some(jobs) = self.jobs.clone() else { return };
        // It is on its way only after the wait: meanwhile the board still hears what a second Floor writes.
        let pending = self.pending.clone();
        clock::spawn(move || {
            clock::sleep(Duration::from_secs(3));
            pending.fetch_add(1, Relaxed);
            let _ = jobs.send(Job::Send(id, record));
        });
    }

    /// The ID of an answer: the same one again has the same, also after a new start. Another try after ph had refused it has a new one, and so has
    /// one to a question that the phantom brought back (board back).
    pub(super) fn name(&self, was: usize, words: &str) -> String {
        self.name_with(was, words, "")
    }
    /// The same, and it ends with ALLOWS. ph keeps the whole ID in memory, so that part of it stands in no file that another program can change.
    pub(super) fn name_with(&self, was: usize, words: &str, allows: &str) -> String {
        let e = &self.entries[was];
        let (answers, back) = (Answers::read(), wrote(&self.dir).get(&format!("{} back", e.id)).map(|w| w.0));
        (self.tries.get(&e.id).copied().unwrap_or(0)..).map(|n| Self::named_as(e, words, back, n) + allows).find(|id| answers.wrong(id).is_none()).unwrap_or_default()
    }
    fn named_as(e: &Entry, words: &str, back: Option<f64>, tries: u32) -> String {
        let mut h = std::collections::hash_map::DefaultHasher::new();
        let at: Vec<u64> = e.notes.iter().chain(&e.whole).filter(|n| n.sent.is_none()).map(|n| n.at).chain(back).map(f64::to_bits).collect();
        std::hash::Hash::hash(&(mark(e), words, at, tries), &mut h);
        format!("r{:016x}", std::hash::Hasher::finish(&h))
    }

    /// What ph says later of an answer that it had taken: it did not get in, or there is no proof of their key. Then the card waits again.
    pub(super) fn come_back(&mut self) {
        if !known() {
            return;
        }
        let wrote = wrote(&self.dir);
        for i in 0..self.entries.len() {
            let m = mark(&self.entries[i]);
            if self.away.contains_key(&self.entries[i].id) {
                continue;
            }
            let Some((name, why)) = wrote.get(&m).filter(|_| !self.returns.contains(&m)).and_then(|w| Some((w.1.clone(), self.states.wrong(&w.1)?))) else { continue };
            // What was sent last on it, by the card itself: ph and the store have times of their own.
            let e = &self.entries[i];
            let said = e.each.iter().map(|q| q.said).chain([e.said]).filter_map(|s| s?.1);
            let at = e.notes.iter().chain(&e.whole).filter_map(|n| n.sent).chain(said).fold(0.0, f64::max);
            let (id, ask) = (self.entries[i].id.clone(), self.entries[i].ask);
            self.away.insert(id.clone(), Away { at, was: ("open".into(), false), mark: m.clone(), filed: true, ..Away::default() });
            self.not_sent(&id, why);
            if ask {
                let _ = strike(&self.dir, &m);
            } else {
                // It is struck once the card has its words back as not sent. A Floor that ends before that does it anew.
                self.returns.insert(m.clone());
                self.job(Job::Again(id, m, name));
            }
        }
        // One that was settled has left the list with its words, and is there again with them.
        for (m, w) in &wrote {
            let id = m.split(' ').next().unwrap_or("");
            let Some(why) = self.states.wrong(&w.1).filter(|_| !is_row(id) && !self.entries.iter().any(|e| e.id == id)) else { continue };
            let Some(j) = std::fs::read_to_string(self.dir.join(format!("{id}.answer.json"))).ok().and_then(|t| json::parse(&format!("{{\"answer\":{t}}}"))) else { continue };
            let mut e = Entry::read(&j);
            // It is in no list now, so its title comes from its own file.
            e.title = std::fs::read_to_string(self.dir.join(format!("{id}.json"))).ok().and_then(|t| json::parse(&t)).map_or("a settled card".into(), |c| c.get("title").str().into());
            let last = e.notes.iter().chain(&e.whole).filter_map(|n| n.sent).fold(0.0, f64::max);
            if self.returns.contains(m) {
                continue;
            }
            if last > 0.0 && last >= e.said.and_then(|s| s.1).unwrap_or(0.0) {
                self.says = format!("{}: not sent, {why}. Your words are kept", e.told());
                self.refused = Some((id.into(), format!("not sent: {why}. Your words are kept, send it again")));
                if unproved(&why) {
                    e.notes.iter_mut().chain(&mut e.whole).filter(|n| n.sent == Some(last)).for_each(|n| n.sent = None);
                    e.came_unproved();
                    let _ = super::write_typed(&self.dir, id, "unproved", &e.unproved);
                    self.unproved.insert(id.into(), e.unproved.clone());
                    self.says = e.came_back().unwrap_or(std::mem::take(&mut self.says));
                }
                self.returns.insert(m.clone());
                self.job(Job::Again(id.into(), m.clone(), w.1.clone()));
            } else {
                let _ = strike(&self.dir, m);
            }
        }
    }

    /// ph has taken what it was silent about. It was a key of theirs in this Floor, so it is written down now, and what they wrote since stays a draft.
    /// While they have picked something else, the card stays in doubt, and their next key says what it takes the place of.
    pub(super) fn turned_up(&mut self) {
        if self.doubts.values().all(|d| d.away.is_none()) {
            return;
        }
        let Some(there) = Answers::there() else { return };
        let other = |id: &String, d: &super::Doubt| self.entries.iter().any(|e| e.id == *id && d.unlike(e));
        let ids: Vec<String> = self.doubts.iter().filter(|(id, d)| d.away.as_ref().is_some_and(|a| there.has(&a.name)) && !self.away.contains_key(*id) && !other(id, d)).map(|d| d.0.clone()).collect();
        for id in ids {
            let Some(super::Doubt { record, away: Some(mut away) }) = self.doubts.remove(&id) else { continue };
            let j = json::parse(&record).unwrap_or(J::Null);
            let _ = std::fs::rename(super::typed(&self.dir, &id, "doubt"), super::typed(&self.dir, &id, "sent"));
            if let Some(e) = self.entries.iter_mut().find(|e| e.id == id) {
                e.leave_out(&j, away.at);
            }
            self.refused.take_if(|r| r.0 == id);
            let tell = j.get("tell").str();
            away.entered = tell != away.name;
            let missing = away.entered && !there.has(tell);
            self.away.insert(id.clone(), away);
            if missing { self.job(Job::Tell(id, tell.into(), j.get("text").str().into())) } else { self.arrived(id, None) }
            self.asks_due = true;
        }
    }

    /// It did not go out: the card waits again, with their words and what they picked, and says why.
    fn not_sent(&mut self, id: &str, why: String) {
        let was = self.away.remove(id);
        let at = was.as_ref().map(|w| w.at);
        // ph may still take what it was silent about, so that is in doubt. What it refused is not, but the one before it is again.
        let record = was.as_ref().map(|w| w.record.clone()).unwrap_or_default();
        let silent = why.starts_with(SILENT) && !record.is_empty();
        let old = json::parse(&record).map(|j| j.get("old").str().to_string()).filter(|o| !o.is_empty() && !silent);
        if silent {
            let _ = std::fs::rename(super::typed(&self.dir, id, "sent"), super::typed(&self.dir, id, "doubt"));
            self.doubts.insert(id.into(), super::Doubt { record, away: was.clone() });
        } else if !record.is_empty() {
            if let Some(record) = old {
                let _ = super::write_typed(&self.dir, id, "doubt", &record);
                self.doubts.insert(id.into(), super::Doubt { record, away: None });
            }
            self.job(Job::Back(id.into(), record));
        }
        self.later.remove(id);
        let why = why.lines().last().unwrap_or("").trim_start_matches("floor: refused, ").to_string();
        // What ph never confirmed is tried with the same ID, and what it refused with a new one.
        if !why.starts_with(SILENT) && !why.starts_with("ph does not answer") {
            *self.tries.entry(id.into()).or_insert(0) += 1;
        }
        let other = why.starts_with("another session than the one that asked");
        self.says = if silent {
            format!("{SILENT}: {}. Your words are kept", super::DOUBT)
        } else if other {
            format!("not sent: {OTHER}. Your answer is kept")
        } else {
            format!("not sent: {why}. Your words are kept, send it again")
        };
        self.refused = Some((id.into(), self.says.clone()));
        // The line at the foot stands on whichever card is open, and a key that it names would answer that one. The card itself says the key.
        let open = self.entry && self.open.as_ref().is_some_and(|o| o.id == id);
        let send_again = again(&self.says);
        if !open {
            let title = self.entries.iter().find(|e| e.id == id).map_or(String::new(), |e| format!("{}: ", e.told()));
            self.says = title + &if silent {
                format!("{SILENT}, {}. Your words are kept", super::DOUBT.split(", ").next().unwrap_or_default())
            } else if other {
                format!("not sent, {OTHER}. Your answer is kept")
            } else {
                format!("not sent, {why}. Your words are kept")
            };
        }
        if let Some(e) = self.entries.iter_mut().find(|e| e.id == id) {
            let back = |t: &mut Option<f64>| if t.is_some() && *t == at { *t = None };
            e.notes.iter_mut().chain(&mut e.whole).for_each(|n| back(&mut n.sent));
            e.said.iter_mut().chain(e.each.iter_mut().filter_map(|q| q.said.as_mut())).for_each(|s| back(&mut s.1));
            (e.wrote, e.away, e.failed) = (0.0, false, (!silent).then_some(send_again));
            let mark = was.as_ref().map_or_else(|| mark(e), |w| w.mark.clone());
            let filed = was.as_ref().is_some_and(|w| w.filed);
            if let Some(w) = was {
                (e.state, e.holds) = w.was;
            }
            if unproved(&why) {
                e.came_unproved();
            }
            if filed {
                for (said, was) in std::iter::once((&mut e.said, &mut e.was)).chain(e.each.iter_mut().map(|q| (&mut q.said, &mut q.was))) {
                    if let Some((yes, None)) = *said {
                        (*said, *was) = (None, Some(yes));
                    }
                }
            }
            if unproved(&why) {
                let _ = super::write_typed(&self.dir, id, "unproved", &e.unproved);
                self.unproved.insert(id.into(), e.unproved.clone());
                self.says = if open { e.no_proof() } else { e.no_proof().and_then(|_| e.came_back()) }.unwrap_or(std::mem::take(&mut self.says));
            }
            if e.ask {
                let _ = strike(&self.dir, &mark);
                self.has(id);
            }
        }
        self.doubted();
        // In its place again at once, and the mark stays on the row where it is. While they read a card, it waits for the next reading.
        if !self.entry {
            let on = self.entries.get(self.sel).map(|e| e.id.clone());
            super::sorted(&mut self.entries, &self.dir);
            self.sel = self.entries.iter().position(|e| Some(&e.id) == on.as_ref()).unwrap_or(0);
            (self.open, self.head, self.spare) = (None, None, (None, None));
        }
        self.over = None;
    }

    /// Their words go in behind the answer, as soon as the session can take them. If it cannot, the phantom has them.
    fn ask_follow(&self, a: &Ask, title: String, yes: bool, words: String) {
        let Some(jobs) = self.jobs.clone() else { return };
        self.pending.fetch_add(1, Relaxed);
        let (pending, pane, session) = (self.pending.clone(), a.pane.clone(), a.session.clone());
        clock::spawn(move || {
            #[cfg(test)]
            clock::holds();
            let line = format!("To your question that I have just answered with {}: {words}", if yes { "yes" } else { "no" });
            let start = now();
            let end = Instant::now() + Duration::from_secs(4);
            while enter(&pane, &session, &pane, yes, &title, &line, "").is_err() {
                if Instant::now() > end {
                    let text = format!("On the Phantom Floor, on the question \"{title}\" (session {pane}, answered with {}), the owner says:\n    {words}\n    The session could not take these words, so please give them to it.\n", if yes { "yes" } else { "no" });
                    let mut h = std::collections::hash_map::DefaultHasher::new();
                    std::hash::Hash::hash(&(&pane, &text, start.to_bits()), &mut h);
                    // From this process, since ph takes nothing else for a key of theirs. If it does not take them, they still go into its file.
                    if known() && floor(&text, &format!("r{:016x}", std::hash::Hasher::finish(&h))).is_ok() {
                        pending.fetch_sub(1, Relaxed);
                        #[cfg(test)]
                        clock::news();
                    } else {
                        let _ = jobs.send(Job::Tell(String::new(), String::new(), text));
                    }
                    return;
                }
                clock::sleep(Duration::from_millis(400));
            }
            pending.fetch_sub(1, Relaxed);
            #[cfg(test)]
            clock::news();
        });
    }

    /// All that is new on it goes out at this time, the yes or no too: a comment that comes later does not take it along again.
    fn sent_words(&mut self, was: usize, t: f64) {
        let e = &mut self.entries[was];
        if let Some((_, sent @ None)) = &mut e.said {
            *sent = Some(t);
        }
        e.notes.iter_mut().chain(e.whole.iter_mut()).filter(|n| n.sent.is_none()).for_each(|n| n.sent = Some(t));
    }

    /// The pages of questions that are over go, with what was written on them: they are nobody's to keep.
    pub(super) fn forget(&mut self) {
        // One that is made ready behind the list, and that nobody looks at, is not kept for being open.
        if !self.entry && self.open.as_ref().is_some_and(|o| !self.entries.iter().any(|e| e.id == o.id)) {
            self.open = None;
        }
        for f in std::fs::read_dir(self.dir.join(".pages")).into_iter().flatten().flatten() {
            let name = f.file_name().to_string_lossy().into_owned();
            let id = name.split('.').next().unwrap_or("");
            // What a tab showed goes with its menu, also where the words beside it still wait.
            let old = |e: &Entry| id.starts_with("wait-") && !std::fs::read_to_string(self.dir.join(".pages").join(format!("{id}.md"))).unwrap_or_default().starts_with(e.text.trim_end());
            if is_row(id) && self.entries.iter().find(|e| e.id == id).is_none_or(old) && self.open.as_ref().is_none_or(|o| o.id != id) {
                let _ = std::fs::remove_file(f.path());
            }
        }
    }
}

/// What ph writes below a command is no command, whether that has 1 line or several.
#[test]
fn only_the_command_is_read_as_one() {
    let below = "description: Take the oil away\ntarget: example.com\nit waits since: it cannot be taken back\n";
    let card = |command: &str| format!("tool: Bash\nfolder: /x/shop\n{command}\n{}", below.trim_end());
    let one = of_ph(&card("command: sh buy-lamps.sh 'The second level'"));
    assert_eq!(one, Some(("sh buy-lamps.sh 'The second level'".into(), below.into())));
    assert_eq!(commands(&one.unwrap().0).len(), 1);
    assert_eq!(of_ph(&card("command:\n    ls\n    \n    description: x")), Some(("ls\n\ndescription: x".into(), below.into())));
    assert_eq!(of_ph("tool: Bash\nfolder: /x\ncommand: ls"), Some(("ls".into(), String::new())));
    assert_eq!(of_ph("tool: Read\nfolder: /x\nfile_path: a"), None);
    // What another tool does is not only in its command, and nothing above a command is lost.
    assert_eq!(of_ph("tool: mcp__shop__run\nfolder: /x\naction: delete\ncommand:\n    ls\n    pwd"), None);
    assert_eq!(of_ph("tool: Bash\nfolder: /x\nas: root\ncommand: ls\ndescription: d"), Some(("ls".into(), "as: root\ndescription: d\n".into())));
    assert_eq!(of_ph("asked by its subagent: docs\ntool: Bash\nfolder: /x\ncommand:\n    ls\n    pwd"), Some(("ls\npwd".into(), "asked by its subagent: docs\n".into())));
    assert_eq!(of_ph(""), None);
}

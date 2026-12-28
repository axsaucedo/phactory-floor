//! What a command of a shell does, in plain words: for the title of a card and for what is lit in it. It is read only roughly, so it
//! names what it knows and counts the rest, and the command itself stands on the card to the letter.
use std::ops::Range;

/// One command of a line: where it stands in the text, with what parts it from the next, and its words without quotes.
pub struct Cmd {
    pub at: Range<usize>,
    words: Vec<String>,
}

/// Something that cannot simply be taken back. The lower its weight, the sooner it is the title.
pub struct Act {
    pub weight: u8,
    /// "push red-lantern to GitHub", and the same as a sentence.
    pub short: String,
    pub long: String,
}

pub fn commands(text: &str) -> Vec<Cmd> {
    let (mut all, mut words, mut word, mut quote, mut start) = (Vec::new(), Vec::new(), String::new(), None, 0);
    let mut end_of: Vec<String> = Vec::new();
    let chars: Vec<(usize, char)> = text.char_indices().collect();
    let at = |i: usize| chars.get(i).map(|c| c.1);
    let mut i = 0;
    while let Some(&(p, c)) = chars.get(i) {
        i += 1;
        let close = |words: &mut Vec<String>, word: &mut String| words.extend(Some(std::mem::take(word)).filter(|w| !w.is_empty()));
        match (quote, c) {
            (Some(q), c) if c == q => quote = None,
            (None, '\'' | '"') => quote = Some(c),
            (q, '\\') if q != Some('\'') => {
                word.extend(at(i).filter(|c| *c != '\n'));
                i += 1;
            }
            (None, '#') if word.is_empty() => while at(i).is_some_and(|c| c != '\n') {
                i += 1;
            },
            // A text that is given to a command, up to its last line.
            (None, '<') if at(i) == Some('<') && at(i + 1) != Some('<') => {
                let name: String = text[p + 2..].trim_start_matches(['-', ' ']).chars().take_while(|c| !c.is_whitespace() && !";&|)".contains(*c)).filter(|c| !"'\"\\".contains(*c)).collect();
                end_of.push(name);
                i += 1;
            }
            (None, ' ' | '\t') => close(&mut words, &mut word),
            (None, '&') if text[..p].ends_with('>') || at(i) == Some('>') => word.push(c),
            (None, ';' | '&' | '|' | '\n') => {
                close(&mut words, &mut word);
                if c == '\n' {
                    for name in std::mem::take(&mut end_of) {
                        while i < chars.len() {
                            let from = i;
                            while at(i).is_some_and(|c| c != '\n') {
                                i += 1;
                            }
                            let line: String = chars[from..i].iter().map(|c| c.1).collect();
                            i += 1;
                            if line.trim() == name {
                                break;
                            }
                        }
                    }
                }
                while at(i).is_some_and(|c| c.is_whitespace() || ";&|".contains(c)) && end_of.is_empty() {
                    i += 1;
                }
                let to = chars.get(i).map_or(text.len(), |c| c.0);
                if words.is_empty() {
                    continue;
                }
                all.push(Cmd { at: start..to, words: std::mem::take(&mut words) });
                start = to;
            }
            (_, c) => word.push(c),
        }
    }
    words.extend(Some(word).filter(|w| !w.is_empty()));
    if !words.is_empty() {
        all.push(Cmd { at: start..text.len(), words });
    } else if let Some(last) = all.last_mut() {
        last.at.end = text.len();
    }
    all
}

impl Cmd {
    /// Without what stands before a command: names that are set, and words of the shell.
    fn bare(&self) -> Vec<&str> {
        let set = |w: &str| w.split_once('=').is_some_and(|(n, _)| !n.is_empty() && n.chars().all(|c| c.is_ascii_alphanumeric() || c == '_'));
        self.words.iter().map(|w| w.trim_start_matches(['(', '{'])).skip_while(|w| w.is_empty() || set(w) || ["if", "then", "else", "elif", "do", "while", "until", "!", "time", "sudo", "env", "exec", "command", "nohup"].contains(w)).collect()
    }
    /// The name of what runs, as "git push" or "take-dag.py".
    pub fn name(&self) -> String {
        let w = self.bare();
        let last = |w: &str| w.rsplit('/').next().unwrap_or(w).to_string();
        let first = w.first().map_or(String::new(), |w| last(w));
        match first.as_str() {
            "git" => format!("git {}", git(&w).first().unwrap_or(&"")),
            "gh" | "cargo" | "npm" | "ph" | "make" | "brew" => format!("{first} {}", w.get(1).unwrap_or(&"")).trim_end().into(),
            "python3" | "python" | "node" | "sh" | "bash" | "zsh" => w.iter().skip(1).find(|w| !w.starts_with('-')).map_or(first, |w| last(w).chars().take(30).collect()),
            _ => first,
        }
    }
    fn act(&self) -> Vec<Act> {
        let w = self.bare();
        let act = |weight, short: String, long: String| vec![Act { weight, short, long }];
        let arg = |from: usize| w.iter().skip(from).find(|w| !w.starts_with('-')).copied().unwrap_or("?");
        let flag = |f: &str| w.iter().any(|w| *w == f || w.starts_with(&format!("{f}=")));
        let first = w.first().map_or("", |w| w.rsplit('/').next().unwrap_or(w));
        match (first, w.get(1).copied().unwrap_or(""), w.get(2).copied().unwrap_or("")) {
            // A line within a line.
            ("bash" | "sh" | "zsh" | "eval", ..) => {
                let Some(line) = (if first == "eval" { w.get(1) } else { w.iter().position(|w| w.starts_with('-') && w.ends_with('c')).and_then(|i| w.get(i + 1)) }) else { return Vec::new() };
                commands(line).iter().flat_map(Cmd::act).collect()
            }
            ("git", ..) => {
                let g = git(&w);
                if g.first() != Some(&"push") {
                    return Vec::new();
                }
                let args: Vec<&str> = g[1..].iter().filter(|a| !a.starts_with('-')).copied().collect();
                let force = g.iter().any(|a| a.starts_with("--force") || *a == "-f" || a.starts_with('+'));
                let gone = g.iter().any(|a| *a == "--delete" || *a == "-d" || *a == "--mirror" || *a == "--prune" || a.starts_with(':'));
                let to = args.first().copied().unwrap_or("its usual place");
                let what = args.iter().skip(1).filter(|a| !a.contains('>')).map(|a| a.trim_start_matches('+').split(':').next().unwrap_or(a)).filter(|a| !a.is_empty()).collect::<Vec<_>>().join(" and ");
                let name = to.trim_end_matches('/').trim_end_matches(".git").rsplit(['/', ':']).next().unwrap_or(to);
                let place = if to.contains("github.com") { format!("{name} to GitHub") } else { format!("to {to}") };
                let whole = if to.starts_with("https://") { format!("[{name}]({})", to.trim_end_matches(".git")) } else { format!("`{to}`") };
                let how = if gone { "It can also delete branches there." } else if force { "It is a force push: what stands there now is overwritten." } else { "It is an ordinary push: nothing there is overwritten." };
                act(if force || gone { 2 } else { 5 }, format!("{} {place}", if force { "force push" } else { "push" }), format!("Pushes {} to {whole}. {how}", if what.is_empty() { "the present branch".into() } else { format!("`{what}`") }))
            }
            ("gh", "repo", "delete") => act(0, format!("delete the repository {}", arg(3)), format!("Deletes the repository {}. That cannot be taken back.", arg(3))),
            ("gh", "repo", "create") => {
                let how = if flag("--public") { "public " } else { "" };
                act(1, format!("create the {how}repository {}", arg(3)), format!("Creates the {how}repository {}.", arg(3)))
            }
            ("gh", "repo", "edit") if flag("--visibility") => {
                let how = w.iter().find_map(|w| w.strip_prefix("--visibility=")).or(w.iter().position(|w| *w == "--visibility").and_then(|i| w.get(i + 1)).copied()).unwrap_or("?");
                act(1, format!("make {} {how}", arg(3)), format!("Makes the repository {} {how}.{}", arg(3), if how == "public" { " What is public can be copied, and that cannot be taken back." } else { "" }))
            }
            ("gh", "release", "create") => act(3, format!("release {}", arg(3)), format!("Makes the release {}, for all to see.", arg(3))),
            ("gh", "pr", "merge") => act(4, format!("merge pull request {}", arg(3)), format!("Merges pull request {}.", arg(3))),
            ("gh", "api", _) if w.iter().any(|w| ["DELETE", "PUT", "PATCH", "POST"].contains(w)) => act(3, "change something on GitHub".into(), format!("Changes something on GitHub, by {}.", arg(2))),
            ("cargo" | "npm" | "pnpm" | "yarn", "publish", _) => {
                let to = if first == "cargo" { "crates.io" } else { "npm" };
                act(3, format!("publish on {to}"), format!("Publishes on {to}, for all to use. A version that is out cannot be taken back."))
            }
            ("rm", ..) => {
                let what = w[1..].iter().filter(|w| !w.starts_with('-')).copied().collect::<Vec<_>>().join(", ");
                act(6, format!("delete {what}"), format!("Deletes `{what}`."))
            }
            _ => Vec::new(),
        }
    }
}

/// The words of git from its own command on, without what says where it runs.
fn git<'a>(w: &[&'a str]) -> Vec<&'a str> {
    let mut at = 1;
    while w.get(at).is_some_and(|a| a.starts_with('-')) {
        at += if matches!(w[at], "-C" | "-c") { 2 } else { 1 };
    }
    w.get(at..).unwrap_or(&[]).to_vec()
}

/// All that matters in these commands, the weightiest first.
pub fn acts(all: &[Cmd]) -> Vec<Act> {
    let mut acts: Vec<Act> = all.iter().flat_map(Cmd::act).collect();
    acts.sort_by_key(|a| a.weight);
    acts
}

/// Commands that only read and list, as far as their names say.
const READS: &str = " echo printf cd ls cat grep egrep rg head tail wc sort uniq cut tr awk test [ true false pwd date which stat diff cmp less jq sleep file du df basename dirname realpath readlink seq ";
const READS_GIT: &str = " status log diff show fetch ls-files ls-remote ls-tree merge-base rev-parse rev-list describe blame cat-file grep shortlog ";

/// A word as it can stand in a page: a long path keeps its last two names, and a long text its beginning.
fn brief(w: &str) -> String {
    let last: Vec<&str> = w.trim_end_matches('/').rsplit('/').take(2).collect();
    let w = match last[..] {
        [name, above] if w.starts_with('/') && w.matches('/').count() > 3 => format!("\u{2026}/{above}/{name}"),
        _ => w.to_string(),
    };
    let cut = if w.chars().count() > 70 && !w.contains("://") { format!("{}\u{2026}", w.chars().take(40).collect::<String>().trim_end()) } else { w };
    if cut.contains(' ') { format!("\"{cut}\"") } else { cut }
}

impl Cmd {
    /// The files that it writes.
    fn writes(&self) -> Vec<&str> {
        let mut to = Vec::new();
        for (i, w) in self.words.iter().enumerate() {
            let Some((from, file)) = w.split_once('>').filter(|(n, _)| n.is_empty() || *n == "1" || *n == "2" || *n == "&") else { continue };
            let file = file.trim_start_matches('>');
            let file = if file.is_empty() { self.words.get(i + 1).map_or("", |w| w) } else { file };
            if from != "2" && !file.is_empty() && !file.starts_with('&') && file != "/dev/null" {
                to.push(file);
            }
        }
        to
    }
    /// Whether its words can run another program, which its name does not say.
    fn runs(&self) -> bool {
        let w = self.bare();
        let has = |all: &[&str]| self.words.iter().any(|w| all.iter().any(|a| w.contains(a)));
        has(&["$(", "`", "<(", ">("])
            || match w.first().map_or("", |w| w) {
                "awk" => has(&["system", "|", ">"]),
                "git" => w.contains(&"-c") || w.contains(&"--ext-diff"),
                _ => false,
            }
    }
    fn only_reads(&self) -> bool {
        let w = self.bare();
        let has = |all: &str, w: &str| all.contains(&format!(" {w} "));
        self.writes().is_empty()
            && self.act().is_empty()
            && !self.runs()
            && match w.first().map_or("", |w| w) {
                "git" => git(&w).first().is_some_and(|g| has(READS_GIT, g)) && !w.iter().any(|w| w.starts_with("--output")),
                "sort" => !w.iter().any(|w| w.starts_with("-o") || w.starts_with("--output")),
                "sed" => !w.iter().any(|w| w.starts_with("-i")),
                "find" => !w.iter().any(|w| ["-delete", "-exec", "-execdir", "-ok"].contains(w)),
                first => has(READS, first),
            }
    }
}

/// Step by step what they do, as points of a page. What it cannot know, it says so.
pub fn steps(all: &[Cmd]) -> Vec<String> {
    let code = |w: &str| format!("`{}`", w.replace('`', "'"));
    let (mut out, mut runs, mut reads): (Vec<String>, Vec<String>, Vec<String>) = Default::default();
    let once = |list: &mut Vec<String>, name: String| if !name.is_empty() && !list.contains(&name) { list.push(name) };
    for c in all {
        let acts = c.act();
        out.extend(acts.iter().map(|a| a.long.clone()));
        out.extend(c.writes().iter().map(|f| format!("Writes {}.", code(&brief(f)))));
        if c.only_reads() {
            once(&mut reads, c.name());
        } else if acts.is_empty() && (c.runs() || !READS.contains(&format!(" {} ", c.name()))) {
            once(&mut runs, code(&c.name()));
        }
    }
    let list = |l: &[String]| if l.len() > 1 { format!("{} and {}", l[..l.len() - 1].join(", "), l[l.len() - 1]) } else { l.concat() };
    if !runs.is_empty() {
        out.push(format!("Runs {}. What {} inside cannot be seen here.", list(&runs), if runs.len() == 1 { "it does" } else { "they do" }));
    }
    reads.retain(|r| r != "cd" && r != "echo");
    if !reads.is_empty() {
        out.push(format!("Only reads and lists with {}.", list(&reads)));
    }
    out
}

/// The commands in short, a row for each that can do more than read, with a word behind what matters. One that can run another
/// program stands there to its end.
pub fn short(all: &[Cmd]) -> String {
    let (mut rows, mut left): (Vec<(String, &str)>, usize) = (Vec::new(), 0);
    for c in all {
        let mark = c.act().first().map_or("", |a| match a.weight {
            0 | 6 => "deletes",
            2 => "overwrites",
            _ => "public",
        });
        if c.only_reads() && c.name() != "cd" && c.name() != "git fetch" {
            left += 1;
            continue;
        }
        let mut row = c.words.iter().map(|w| if c.runs() { w.clone() } else { brief(w) }).collect::<Vec<_>>().join(" ");
        if mark.is_empty() && !c.runs() && row.chars().count() > 110 {
            row = format!("{}\u{2026}", row.chars().take(100).collect::<String>().trim_end());
        }
        rows.push((row, mark));
    }
    let mut out: String = rows.iter().map(|(r, m)| if m.is_empty() { format!("{r}\n") } else { format!("{r}   # {m}\n") }).collect();
    if left > 0 {
        out += &format!("# and {left} more {} that only read{} and list{}\n", if left == 1 { "step" } else { "steps" }, if left == 1 { "s" } else { "" }, if left == 1 { "s" } else { "" });
    }
    out
}

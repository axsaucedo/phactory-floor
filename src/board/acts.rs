//! What a command of a shell does, in plain words: for the title of a card and for what is lit in it. It is read only roughly, so it
//! names what it knows and counts the rest, and the command itself stands on the card to the letter.
use std::ops::Range;

/// One command of a line: where it stands in the text, with what parts it from the next, and its words without quotes.
pub struct Cmd {
    pub at: Range<usize>,
    words: Vec<String>,
    /// What it says goes into the next one.
    pipes: bool,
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
    let mut end_of: Vec<(String, bool)> = Vec::new();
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
                let name: String = text[p + 2..].trim_start_matches(['-', ' ']).chars().take_while(|c| !c.is_whitespace() && !";&|)".contains(*c)).collect();
                let bare = name.replace(['\'', '"', '\\'], "");
                end_of.push((bare.clone(), bare == name));
                i += 1;
            }
            (None, ' ' | '\t') => close(&mut words, &mut word),
            // An arrow is a word of its own with what stands right before it, a number, & or <, also without a space: cat a>b.
            (None, '&' | '|') if text[..p].ends_with('>') => word.push(c),
            (None, '>' | '&') if c == '>' || at(i) == Some('>') => {
                if !text[..p].ends_with('>') && !word.chars().all(|c| c.is_ascii_digit()) && !["&", "<"].contains(&word.as_str()) {
                    close(&mut words, &mut word);
                }
                word.push(c);
            }
            (None, ';' | '&' | '|' | '\n') => {
                close(&mut words, &mut word);
                let pipes = c == '|' && at(i) != Some('|');
                if c == '\n' {
                    for (name, open) in std::mem::take(&mut end_of) {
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
                            // The shell runs what stands in such a text, unless its name has quotes.
                            if open && (line.contains("$(") || line.contains('`')) {
                                words.push("$(".into());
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
                all.push(Cmd { at: start..to, words: std::mem::take(&mut words), pipes });
                start = to;
            }
            (_, c) => word.push(c),
        }
    }
    words.extend(Some(word).filter(|w| !w.is_empty()));
    if !words.is_empty() {
        all.push(Cmd { at: start..text.len(), words, pipes: false });
    } else if let Some(last) = all.last_mut() {
        last.at.end = text.len();
    }
    all
}

impl Cmd {
    /// Without what stands before a command: names that are set, and words of the shell.
    fn bare(&self) -> Vec<&str> {
        let set = |w: &str| w.split_once('=').is_some_and(|(n, _)| !n.is_empty() && n.chars().all(|c| c.is_ascii_alphanumeric() || c == '_'));
        self.words.iter().map(|w| w.trim_start_matches(['(', '{'])).skip_while(|w| w.is_empty() || set(w) || ["if", "then", "else", "elif", "do", "while", "until", "!", "time", "sudo", "env", "exec", "command", "nohup"].contains(&last(w))).collect()
    }
    /// The name of what runs, as "git push" or "take-dag.py".
    pub fn name(&self) -> String {
        let w = gh(self.bare());
        let first = w.first().map_or("", |w| last(w));
        match first {
            // Options of sudo and its like: what runs behind them is not told apart, so it is named by the word before them.
            f if f.starts_with('-') => self.words.iter().take_while(|w| !w.starts_with('-')).last().map_or("", |w| last(w)).into(),
            "git" => format!("git {}", git(&w).0.first().unwrap_or(&"")),
            "gh" | "cargo" | "npm" | "ph" | "make" | "brew" => format!("{first} {}", w.get(1).unwrap_or(&"")).trim_end().into(),
            "python3" | "python" | "node" | "sh" | "bash" | "zsh" => w.iter().skip(1).find(|w| !w.starts_with('-')).map_or(first.into(), |w| last(w).chars().take(30).collect()),
            _ => first.into(),
        }
    }
    fn act(&self) -> Vec<Act> {
        let w = self.bare();
        // Behind options of sudo and its like any word can be where the command begins.
        let behind = w.first().is_some_and(|f| f.starts_with('-') || ["nice", "timeout", "caffeinate", "doas"].contains(&last(f)));
        (0..if behind { w.len() } else { 1 }).map(|i| self.act_of(gh(w[i.min(w.len())..].to_vec()))).find(|a| !a.is_empty()).unwrap_or_default()
    }
    fn act_of(&self, w: Vec<&str>) -> Vec<Act> {
        let act = |weight, short: String, long: String| vec![Act { weight, short, long }];
        // What a command of gh is about: its first word that is no option and no value of one, or else the repository that it is told.
        let its = |takes: &[&str]| (3..w.len()).find(|&i| !w[i].starts_with('-') && !takes.contains(&w[i - 1])).map(|i| w[i]);
        let told = told(&self.words);
        let there = told.map_or(String::new(), |r| format!(" in {r}"));
        let flag = |f: &str| w.iter().any(|w| *w == f || w.starts_with(&format!("{f}=")));
        let first = w.first().map_or("", |w| last(w));
        match (first, w.get(1).copied().unwrap_or(""), w.get(2).copied().unwrap_or("")) {
            // A line within a line.
            ("bash" | "sh" | "zsh" | "eval", ..) => {
                let Some(line) = (if first == "eval" { Some(w[1..].join(" ")) } else { w.iter().position(|w| w.starts_with('-') && w.ends_with('c')).and_then(|i| w.get(i + 1)).map(|l| l.to_string()) }) else { return Vec::new() };
                commands(&line).iter().flat_map(Cmd::act).collect()
            }
            ("git", ..) => {
                let (g, sets) = git(&w);
                if g.first() != Some(&"push") {
                    return Vec::new();
                }
                let p = push(&g[1..]);
                let unsure = p.unsure || sets || self.words.iter().any(|w| w.starts_with("GIT_"));
                let name = p.to.trim_end_matches('/').trim_end_matches(".git").rsplit(['/', ':']).next().unwrap_or(p.to);
                let name = if name.chars().count() > 30 { format!("{}\u{2026}", name.chars().take(29).collect::<String>()) } else { name.into() };
                let place = if on_github(p.to) { format!("{name} to GitHub") } else { format!("to {}", if p.to.chars().count() > 30 { name.as_str() } else { p.to }) };
                let whole = match p.to.trim_end_matches(".git").strip_prefix("https://github.com/") {
                    Some(path) if !path.contains([']', ')']) => format!("[{path}](https://github.com/{path})"),
                    _ => code(p.to),
                };
                let what = if !p.what.is_empty() { p.what.join(" and ") } else if p.all { "all that is asked for".into() } else { "the present branch".into() };
                let mut long = if p.what.is_empty() && !p.gone.is_empty() { format!("Deletes {} in {whole}.", p.gone.join(" and ")) } else { format!("Pushes {what} to {whole}.") };
                if p.force {
                    long += " It is a force push: what stands there now is overwritten.";
                }
                if !p.what.is_empty() && !p.gone.is_empty() {
                    long += &format!(" It deletes {} there.", p.gone.join(" and "));
                } else if p.deletes && p.gone.is_empty() {
                    long += " It can also delete branches there.";
                }
                if unsure {
                    long += " The card cannot tell all that it does: it could also overwrite or delete there.";
                } else if !p.force && !p.deletes {
                    long += " The command has no sign of force.";
                }
                let more = if p.deletes { ", with deletions" } else if unsure && !p.force { ", perhaps with force" } else { "" };
                act(if p.force || p.deletes || unsure { 2 } else { 5 }, format!("{} {place}{more}", if p.force { "force push" } else { "push" }), long)
            }
            ("gh", "repo", "delete") => {
                let its = its(&[]).or(told).unwrap_or("?");
                act(0, format!("delete the repository {its}"), format!("Deletes the repository {its}. That cannot be taken back."))
            }
            ("gh", "repo", "create") => {
                let how = if flag("--public") { "public " } else { "" };
                let its = its(&["-d", "--description", "-h", "--homepage", "-g", "--gitignore", "-l", "--license", "-p", "--template", "-r", "--remote", "-s", "--source", "-t", "--team"]).or(told).unwrap_or("?");
                act(1, format!("create the {how}repository {its}"), format!("Creates the {how}repository {its}{}.", if flag("--push") { " and pushes to it" } else { "" }))
            }
            ("gh", "repo", "edit") if flag("--visibility") => {
                let how = w.iter().find_map(|w| w.strip_prefix("--visibility=")).or(w.iter().position(|w| *w == "--visibility").and_then(|i| w.get(i + 1)).copied()).unwrap_or("?");
                let its = its(&["--visibility", "-d", "--description", "-h", "--homepage", "--default-branch", "--add-topic", "--remove-topic"]).or(told).unwrap_or("?");
                act(1, format!("make {its} {how}"), format!("Makes the repository {its} {how}.{}", if how == "public" { " What is public can be copied, and that cannot be taken back." } else { "" }))
            }
            ("gh", "release", "create") => {
                let its = its(&["-t", "--title", "-n", "--notes", "-F", "--notes-file", "--notes-start-tag", "--target", "--discussion-category"]).unwrap_or("?");
                act(3, format!("release {its}{there}"), format!("Makes the release {its}{there}, for all to see."))
            }
            ("gh", "pr", "merge") => {
                let its = its(&["-t", "--subject", "-b", "--body", "-F", "--body-file", "-A", "--author-email", "--match-head-commit"]).unwrap_or("of its branch");
                act(4, format!("merge pull request {its}{there}"), format!("Merges pull request {its}{there}{}.", if flag("--delete-branch") || w.iter().any(|w| w.starts_with('-') && !w.starts_with("--") && w.contains('d')) { " and deletes its branch" } else { "" }))
            }
            ("gh", "api", _) => match api(&w[2..]) {
                (_, Some(false)) => Vec::new(),
                (path, Some(true)) => act(3, "change something on GitHub".into(), format!("Changes something on GitHub, by {}.", code(path))),
                (path, None) => act(3, "perhaps change something on GitHub".into(), format!("Can change something on GitHub, by {}. The card cannot tell whether it does.", code(path))),
            },
            ("cargo" | "npm" | "pnpm" | "yarn", "publish", _) => {
                let to = if first == "cargo" { "crates.io" } else { "npm" };
                act(3, format!("publish on {to}"), format!("Publishes on {to}, for all to use. A version that is out cannot be taken back."))
            }
            ("rm", ..) => {
                let what = w[1..].iter().filter(|w| !w.starts_with('-')).copied().collect::<Vec<_>>().join(", ");
                if what.is_empty() { Vec::new() } else { act(6, format!("delete {what}"), format!("Deletes {}.", code(&what))) }
            }
            _ => Vec::new(),
        }
    }
}

/// The name of a program without its folder.
fn last(w: &str) -> &str {
    w.rsplit('/').next().unwrap_or(w)
}

fn code(w: &str) -> String {
    format!("`{}`", w.replace('`', "'"))
}

/// Whether the shell can make something else of a word, also an option.
fn open(w: &str) -> bool {
    w.contains(['$', '`']) || w.contains('{') && w.contains(',')
}

fn on_github(to: &str) -> bool {
    let host = to.split("://").last().unwrap_or(to).split('/').next().unwrap_or("");
    host.rsplit('@').next().unwrap_or("").split(':').next().is_some_and(|h| ["github.com", "www.github.com", "ssh.github.com"].contains(&h))
}

/// Words without the arrows of the shell and the files behind them.
fn no_arrows<'a>(w: &[&'a str]) -> Vec<&'a str> {
    let arrow = |w: &str| w.trim_start_matches(|c: char| c.is_ascii_digit() || c == '&').starts_with(['>', '<']);
    let file = |i: usize| i > 0 && arrow(w[i - 1]) && w[i - 1].ends_with(['>', '<', '|']);
    (0..w.len()).filter(|&i| !arrow(w[i]) && !file(i)).map(|i| w[i]).collect()
}

/// The words of git from its own command on, and whether something before it can change what that does.
fn git<'a>(w: &[&'a str]) -> (Vec<&'a str>, bool) {
    let (mut at, mut sets) = (1, false);
    while let Some(a) = w.get(at).filter(|a| a.starts_with('-')) {
        sets |= !["-C", "-p", "-P", "--paginate", "--no-pager", "--git-dir", "--work-tree", "--namespace"].contains(&a.split('=').next().unwrap_or(a));
        at += if ["-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"].contains(a) { 2 } else { 1 };
    }
    (w.get(at..).unwrap_or(&[]).to_vec(), sets)
}

/// The words of gh without the repository that it is told, which can stand anywhere. Those of another program as they are.
fn gh(w: Vec<&str>) -> Vec<&str> {
    if w.first().map(|f| last(f)) != Some("gh") {
        return w;
    }
    let told = |i: usize| w[i].starts_with("-R") || w[i] == "--repo" || w[i].starts_with("--repo=");
    let its = |i: usize| i > 0 && ["-R", "--repo"].contains(&w[i - 1]);
    (0..w.len()).filter(|&i| !told(i) && !its(i)).map(|i| w[i]).collect()
}

/// The repository that a command of gh is told.
fn told(words: &[String]) -> Option<&str> {
    words.iter().enumerate().find_map(|(i, w)| match w.as_str() {
        "-R" | "--repo" => words.get(i + 1).map(|w| w.as_str()),
        w => w.strip_prefix("--repo=").or(w.strip_prefix("GH_REPO=")).or(w.strip_prefix("-R").map(|r| r.trim_start_matches('='))),
    })
}

/// What a push says of itself. An option that is not known here makes it unsure.
#[derive(Default)]
struct Push<'a> {
    to: &'a str,
    what: Vec<String>,
    gone: Vec<String>,
    all: bool,
    force: bool,
    deletes: bool,
    unsure: bool,
}

fn push<'a>(w: &[&'a str]) -> Push<'a> {
    let (mut p, mut args, mut delete, mut ended) = (Push::default(), Vec::new(), false, false);
    let w = no_arrows(w);
    let mut words = w.iter().map(|w| w.trim_end_matches([')', '}']));
    while let Some(a) = words.next() {
        p.unsure |= open(a);
        if ended || !a.starts_with('-') {
            args.extend(Some(a).filter(|a| !a.is_empty()));
        } else if let Some(long) = a.strip_prefix("--") {
            let (name, value) = long.split_once('=').map_or((long, None), |(n, v)| (n, Some(v)));
            match name {
                "" => ended = true,
                "force" | "force-with-lease" | "force-if-includes" => p.force = true,
                "delete" => delete = true,
                "prune" => p.deletes = true,
                "mirror" => (p.force, p.deletes, p.all) = (true, true, true),
                "all" | "branches" | "tags" => p.all = true,
                "set-upstream" | "follow-tags" | "atomic" | "no-verify" | "dry-run" | "quiet" | "verbose" | "progress" | "porcelain" => {}
                "repo" => p.to = value.or_else(|| words.next()).unwrap_or(""),
                "push-option" => p.unsure |= value.or_else(|| words.next()).is_some_and(open),
                _ => p.unsure = true,
            }
        } else {
            for (i, c) in a.char_indices().skip(1) {
                match c {
                    'f' => p.force = true,
                    'd' => delete = true,
                    'u' | 'n' | 'q' | 'v' | '4' | '6' => {}
                    // Its value is the rest of the word, or the next one.
                    'o' => {
                        if i + 1 == a.len() {
                            p.unsure |= words.next().is_some_and(open);
                        }
                        break;
                    }
                    _ => p.unsure = true,
                }
            }
        }
    }
    let mut args = args.into_iter();
    p.to = args.next().or(Some(p.to).filter(|t| !t.is_empty())).unwrap_or("its usual place");
    for a in args {
        let its = a.trim_start_matches('+');
        p.force |= its != a;
        match its.split_once(':') {
            _ if delete => p.gone.push(code(its)),
            Some(("", "")) => p.what.push("all branches that are there too".into()),
            Some(("", there)) => p.gone.push(code(there)),
            Some((here, there)) if here != there && !there.is_empty() => p.what.push(format!("{} as {}", code(here), code(there))),
            _ => p.what.push(code(its.trim_end_matches(':').split(':').next().unwrap_or(its))),
        }
    }
    p.deletes |= delete || !p.gone.is_empty();
    p
}

/// Where a call of gh api goes, and whether it changes something there. None is what cannot be told: only a clear GET is no change.
fn api<'a>(w: &[&'a str]) -> (&'a str, Option<bool>) {
    let (mut path, mut how, mut sends, mut clear) = ("?", None, false, true);
    let w = no_arrows(w);
    let mut words = w.iter().copied();
    while let Some(a) = words.next() {
        if !a.starts_with('-') {
            clear &= !open(a);
            path = if path == "?" || path.starts_with('$') { a } else { path };
            continue;
        }
        let (name, value) = if a.starts_with("--") { a.split_once('=').map_or((a, None), |(n, v)| (n, Some(v))) } else { a.split_at_checked(2).map_or((a, None), |(n, v)| (n, Some(v).filter(|v| !v.is_empty()))) };
        if ["--include", "--paginate", "--slurp", "--silent", "--verbose"].contains(&name) || a == "-i" {
            continue;
        }
        let value = value.map(|v| v.trim_start_matches('=')).or_else(|| words.next()).unwrap_or("");
        clear &= !value.contains(['$', '`']);
        match name {
            "-X" | "--method" => how = Some(value.to_uppercase()),
            "-f" | "-F" | "--field" | "--raw-field" | "--input" => sends = true,
            "-q" | "--jq" | "-t" | "--template" | "-p" | "--preview" | "--cache" | "--hostname" => {}
            "-H" | "--header" => clear &= ["accept:", "x-github-api-version:"].iter().any(|h| value.to_lowercase().starts_with(h)),
            _ => clear = false,
        }
    }
    clear &= !path.split('?').next().unwrap_or("").trim_end_matches('/').ends_with("graphql");
    let change = match how.as_deref() {
        Some("DELETE" | "PUT" | "PATCH") => Some(true),
        _ if !clear => None,
        Some("POST") => Some(true),
        Some("GET") => Some(false),
        Some(_) => None,
        None => Some(sends),
    };
    (path, change)
}

/// All that matters in these commands, the weightiest first.
pub fn acts(all: &[Cmd]) -> Vec<Act> {
    let mut acts: Vec<Act> = all.iter().flat_map(Cmd::act).collect();
    acts.sort_by_key(|a| a.weight);
    acts
}

/// Commands that can neither write nor start another program, whatever their words are. Many that mostly read are not among them:
/// awk, sed, find, sort, less and git can do both.
const READS: &str = " echo printf cd ls cat grep head tail wc true false test [ pwd sleep ";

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
            let Some((_, file)) = w.split_once('>').filter(|(n, _)| n.chars().all(|c| c.is_ascii_digit()) || ["&", "<"].contains(n)) else { continue };
            // 2>&1 and >&- lead to what is open already, and >( to another command.
            let on = file.strip_prefix('&').is_some_and(|n| n == "-" || !n.is_empty() && n.chars().all(|c| c.is_ascii_digit()));
            let file = file.trim_start_matches(['>', '|', '&']);
            let file = if file.is_empty() { self.words.get(i + 1).map_or("", |w| w) } else { file };
            if !on && !file.is_empty() && !file.starts_with('(') && file != "/dev/null" {
                to.push(file);
            }
        }
        to
    }
    /// Whether another command stands inside its words.
    fn runs(&self) -> bool {
        self.words.iter().any(|w| ["$(", "`", "<(", ">(", "=("].iter().any(|a| w.contains(a)))
    }
    /// Whether it is one of those that only read. By its first word, since a name that is set before a command can change which program that is.
    fn known(&self) -> bool {
        READS.contains(&format!(" {} ", self.words.first().map_or("", |w| w.trim_start_matches(['(', '{']))))
    }
    fn only_reads(&self) -> bool {
        self.writes().is_empty() && self.act().is_empty() && !self.runs() && self.known()
    }
    /// Whether it is a line within a line, of which only what matters is named.
    fn line(&self) -> bool {
        self.bare().first().is_some_and(|w| ["bash", "sh", "zsh", "eval"].contains(&last(w)))
    }
    /// Whether a name can be another program after it.
    fn renames(&self) -> bool {
        let first = self.words.first().map_or("", |w| w);
        ["alias", "source", ".", "eval", "function", "enable", "hash"].contains(&first) || self.words.iter().any(|w| w.ends_with("()")) || (first == "export" || self.bare().is_empty()) && self.words.iter().any(|w| w.to_lowercase().starts_with("path="))
    }
}

/// Step by step what they do, as points of a page. What it cannot know, it says so.
pub fn steps(all: &[Cmd]) -> Vec<String> {
    let (mut out, mut runs, mut reads): (Vec<String>, Vec<String>, Vec<String>) = Default::default();
    let once = |list: &mut Vec<String>, name: String| if !name.is_empty() && !list.contains(&name) { list.push(name) };
    let same = !all.iter().any(Cmd::renames);
    for c in all {
        let acts = c.act();
        out.extend(acts.iter().map(|a| a.long.clone()));
        out.extend(c.writes().iter().map(|f| format!("Writes {}.", code(&brief(f)))));
        if same && c.only_reads() {
            once(&mut reads, c.name());
        } else if c.runs() || c.line() || acts.is_empty() && (c.writes().is_empty() || !same || !c.known()) {
            // A name that is set has no program, but what is set can come from one.
            let name = if acts.is_empty() || !c.line() { c.name() } else { last(c.bare()[0]).into() };
            let name = if name.is_empty() && c.runs() { c.words[0].clone() } else { name };
            once(&mut runs, if name.is_empty() { name } else { code(&name) });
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

/// The commands in short, a row for each that can do more than read or that feeds one that can, with a word behind what matters. One that can run another
/// program stands there to its end.
pub fn short(all: &[Cmd]) -> String {
    let (mut rows, mut left): (Vec<(String, &str)>, usize) = (Vec::new(), 0);
    let same = !all.iter().any(Cmd::renames);
    let mut stands: Vec<bool> = all.iter().map(|c| !same || !c.only_reads() || c.name() == "cd").collect();
    for i in (1..all.len()).rev() {
        stands[i - 1] |= all[i - 1].pipes && stands[i];
    }
    for (c, stands) in all.iter().zip(stands) {
        let mark = c.act().first().map_or("", |a| match a.weight {
            0 | 6 => "deletes",
            2 => "overwrites",
            _ => "public",
        });
        if !stands {
            left += 1;
            continue;
        }
        let mut row = c.words.iter().map(|w| if !c.runs() { brief(w) } else if w.contains(' ') { format!("\"{w}\"") } else { w.clone() }).collect::<Vec<_>>().join(" ");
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

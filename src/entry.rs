// The page of an entry: all its parts in one Markdown file, which md-editor's reader shows. The reader moves, comments,
// searches and follows links. Comments come and go in its own form of file, and here each finds its part and line again.
use crate::board::{Entry, Note, now};
use md_editor::comments::Comments;
use md_editor::{Reader, Size, With};
use std::hash::{Hash, Hasher};
use std::path::{Path, PathBuf};

/// The last line of each page. A comment on it is one on the whole entry.
const WHOLE: &str = "On the whole entry: a comment here is about all of it.";
/// What the reader puts before a comment that was cut off while it was typed.
const UNFINISHED: &str = "(unfinished) ";

pub struct Open {
    pub e: usize,
    pub id: String,
    pub text: String,
    pub r: Reader,
    pub size: Size,
    /// It was closed by a key of its own, as :q.
    pub closed: bool,
    /// The line of the page on which each part begins, and the one for the whole entry.
    pub starts: Vec<usize>,
    pub whole: usize,
    /// The question that stands above the page, and which part it was.
    pub asks: Option<(usize, String)>,
    /// How many rows of what stands above the page have gone out at the top.
    pub up: i64,
    page: PathBuf,
    notes: PathBuf,
    /// The comments as we know them.
    known: String,
    /// Those that are in the file still, and that another Floor has sent or taken away. The page is made anew without them when it is next opened.
    pub gone: Vec<(String, String)>,
    /// When those were written that were on their way as the page was opened.
    away: Vec<f64>,
    /// Which file the page is and when it was last changed at all, as the disk has it. It is the file that is checked by that, and not what the reader has drawn.
    made: Option<(u64, i64, i64)>,
}

fn as_made(file: &Path) -> Option<(u64, i64, i64)> {
    use std::os::unix::fs::MetadataExt;
    file.metadata().ok().map(|m| (m.ino(), m.ctime(), m.ctime_nsec()))
}

/// Links lead from the folder of the part, and the page is in another one. A picture is copied beside the page, since the
/// reader shows only those that are there without being asked.
fn absolute(source: &str, dir: &Path, pages: &Path) -> String {
    let mut code = false;
    let line = |l: &str| {
        code ^= l.trim_start().starts_with("```");
        let mut out = String::new();
        let mut rest = l;
        while let Some(at) = rest.find("](").filter(|_| !code) {
            let to = &rest[at + 2..];
            out += &rest[..at + 2];
            let leads = &to[..to.find([')', ' ']).unwrap_or(to.len())];
            rest = to;
            if leads.is_empty() || leads.starts_with(['#', '<']) || leads.contains(':') {
                continue;
            }
            let whole = dir.join(leads.replace("%20", " "));
            let picture = out.trim_end_matches("](").rfind('[').is_some_and(|i| out[..i].ends_with('!'));
            match picture.then(|| beside(&whole, pages)).flatten() {
                Some(name) => out += &name,
                None => out += &whole.display().to_string().replace(' ', "%20"),
            }
            rest = &to[leads.len()..];
        }
        out + rest
    };
    let all: Vec<String> = source.lines().map(line).collect();
    // A block of code that nobody closed would swallow the parts after it.
    all.join("\n") + if code { "\n```" } else { "" }
}

/// A copy of a picture in the folder of the pages: its name there.
fn beside(picture: &Path, pages: &Path) -> Option<String> {
    let known = picture.extension()?.to_str()?.to_lowercase();
    let from = picture.metadata().ok().filter(|m| m.is_file() && ["png", "jpg", "jpeg", "gif", "webp", "heic"].contains(&known.as_str()))?;
    let mut h = std::collections::hash_map::DefaultHasher::new();
    (picture, from.modified().ok()?, from.len()).hash(&mut h);
    let name = format!("{:x}.{known}", h.finish());
    if !pages.join(&name).exists() {
        std::fs::copy(picture, pages.join(&name)).ok()?;
    }
    Some(name)
}

/// The question of a card, if a part holds only that: it stands above the page, and is not said again in it. The part's
/// place among the others stays. One with a comment on it stays a part.
fn question(entry: &Entry, dir: &Path) -> Option<(usize, String)> {
    let i = entry.parts.iter().position(|p| p.0 == "The question").filter(|i| *i > 0 && entry.can_say())?;
    let text = std::fs::read_to_string(dir.join(&entry.parts[i].1)).ok()?.trim().to_string();
    let plain = !text.is_empty() && text.chars().count() <= 300 && !text.contains('\n') && !text.contains("](") && !text.starts_with(['#', '-', '|', '>', '`']);
    (plain && !entry.notes.iter().any(|n| n.part == entry.parts[i].1)).then(|| (i, text.replace("**", "").replace('`', "")))
}

/// All parts of an entry as one text, the line on which each begins, and the line for the whole entry.
fn page(entry: &Entry, dir: &Path) -> (String, Vec<usize>, usize) {
    if !entry.text.is_empty() {
        let text = format!("{}\n\n---\n\n", entry.text.trim_end());
        let whole = text.lines().count() + 1;
        return (text + WHOLE + "\n", vec![1], whole);
    }
    let (pages, mut text, mut starts) = (dir.join(".pages"), String::new(), Vec::new());
    let above = question(entry, dir).map(|q| q.0);
    // The head may have to cut the title. Where no question stands above the page, the page has all of it, unless its text
    // begins with one of its own.
    let own = entry.parts.first().and_then(|p| std::fs::read_to_string(dir.join(&p.1)).ok()).is_some_and(|t| t.trim_start().starts_with('#'));
    if !own && !entry.can_say() {
        text += &format!("# {}\n\n", entry.title);
    }
    for (i, (name, file)) in entry.parts.iter().enumerate() {
        if above == Some(i) {
            starts.push(text.lines().count() + 1);
            continue;
        }
        if entry.parts.len() > 1 {
            text += &format!("###### {name}\n\n");
        }
        let file = dir.join(file);
        starts.push(text.lines().count() + 1);
        // A picture is a part of its own, without a page around it.
        text += &beside(&file, &pages).map(|p| format!("![{}]({p})", name.replace(['[', ']'], ""))).unwrap_or_else(|| {
            let source = std::fs::read_to_string(&file).unwrap_or_else(|e| format!("This part cannot be read: {e}"));
            absolute(&source, file.parent().unwrap_or(dir), &pages)
        });
        text += "\n\n";
    }
    text += "---\n\n";
    let whole = text.lines().count() + 1;
    (text + WHOLE + "\n", starts, whole)
}

/// One comment in the form of the reader's file.
fn written(page: &str, line: usize, text: &str, quote: &str) -> String {
    format!("{page}:{line}: {}\n    > {}\n", text.trim().replace('\n', "\n    "), quote.replace('\n', "\n    > "))
}

/// The comments in such a file: the page, the line, the text, and the words it is about.
fn read(file: &str) -> Vec<(String, usize, String, String)> {
    let mut all: Vec<(String, usize, String, String)> = Vec::new();
    for l in file.lines() {
        if let Some(more) = l.strip_prefix("    ") {
            let Some(c) = all.last_mut() else { continue };
            let (to, more) = more.strip_prefix('>').map_or((&mut c.2, more), |q| (&mut c.3, q.strip_prefix(' ').unwrap_or(q)));
            if !to.is_empty() {
                to.push('\n');
            }
            to.push_str(more);
        } else if let Some((page, line, text)) = l.match_indices(':').find_map(|(i, _)| {
            let (n, text) = l[i + 1..].split_once(": ")?;
            Some((&l[..i], n.parse().ok()?, text))
        }) {
            all.push((page.into(), line, text.strip_prefix(UNFINISHED).unwrap_or(text).into(), String::new()));
        }
    }
    all
}

impl Open {
    pub fn new(e: usize, entry: &Entry, dir: &Path, size: Size, line: Option<usize>) -> Result<Open, String> {
        Open::made_in(&dir.join(".pages"), e, entry, dir, size, line)
    }
    /// The same with its files in another folder, so that the page that is open stays the one they have read.
    pub fn made_in(pages: &Path, e: usize, entry: &Entry, dir: &Path, size: Size, line: Option<usize>) -> Result<Open, String> {
        std::fs::create_dir_all(pages).map_err(|e| format!("{}: {e}", pages.display()))?;
        let (text, starts, whole) = page(entry, dir);
        let page = pages.join(format!("{}.md", entry.id));
        let (notes, sent) = (page.with_extension("notes.txt"), page.with_extension("sent.txt"));
        let name = page.display().to_string();
        let above = question(entry, dir).map(|q| q.0);
        let file = |sent: bool| -> String {
            let parts = entry.notes.iter().filter(|c| c.sent.is_some() == sent).map(|c| match entry.parts.iter().position(|p| p.1 == c.part) {
                // The reader looks for the words from this line on. Where they are gone, it stays in its part, which may be shorter now.
                Some(p) => {
                    // Its last line with words: the reader goes on from an empty one to the next heading. The next part has a heading over it, but not the
                    // question that stands above the page.
                    let end = starts.get(p + 1).map_or(whole - 4, |next| next - if above == Some(p + 1) { 2 } else { 4 });
                    // One on the heading of the part is kept on its line 1.
                    let heading = entry.parts.len() > 1 && c.line <= 1 && c.quote == entry.parts[p].0;
                    written(&name, if heading { starts[p] - 2 } else { (starts[p] + c.line.max(1) - 1).min(end.max(starts[p])) }, &c.text, &c.quote)
                }
                None => written(&c.part, c.line, &c.text, &c.quote),
            });
            parts.chain(entry.whole.iter().filter(|c| c.sent.is_some() == sent).map(|c| written(&name, whole, &c.text, WHOLE))).collect()
        };
        let known = file(false);
        for (f, s) in [(&page, &text), (&notes, &known), (&sent, &file(true))] {
            // One that is right stays as it is: another floor may show it.
            if std::fs::read_to_string(f).ok().as_ref() != Some(s) {
                std::fs::write(f, s).map_err(|e| format!("{}: {e}", f.display()))?;
            }
        }
        // The reader finds the words again and writes down the line where they stand by now. place_words() takes it from there.
        if !known.is_empty() {
            Comments::new(&page, Some(notes.clone()), &text).write()?;
        }
        // First when, then what: a change after that has another time.
        let made = as_made(&page).filter(|_| std::fs::read_to_string(&page).is_ok_and(|t| t == text));
        // The reader names these keys at its foot. The board takes them before it, and Tab too, so Down goes to the next link.
        let ends = [("o", "send"), ("O", "and next")];
        let with = With {
            sent: Some(sent),
            ends: ends.into_iter().map(|(k, w)| (k.into(), w.into())).collect(),
            other: Some(String::new()),
            switches: Some(if entry.asks() { "Tab yes, no" } else { "Tab next" }.into()),
            closes: Some(("Backspace".into(), "back".into())),
            ..With::default()
        };
        let r = Reader::open(page.clone(), Some(notes.clone()), line.unwrap_or(1), size, with)?;
        let away = entry.notes.iter().chain(&entry.whole).filter(|n| n.sent.is_some()).map(|n| n.at).collect();
        Ok(Open { e, id: entry.id.clone(), text, r, size, closed: false, starts, whole, asks: question(entry, dir), up: if line.unwrap_or(1) > 1 { i64::MAX } else { 0 }, page, notes, known, gone: Vec::new(), away, made })
    }

    /// The words of the reader's last row, without its colours, which may change within a word.
    pub fn foot(&self) -> String {
        let mut parts = self.r.foot().0.split('\x1b');
        let first = parts.next().unwrap_or_default().to_string();
        parts.fold(first, |all, p| all + p.split_once('m').map_or("", |p| p.1))
    }

    /// The reader is on the page of the entry, and not on one that a link led to. Its foot has the name.
    pub fn at_home(&self) -> bool {
        self.foot().contains(&format!("{}.md", self.id))
    }

    /// A comment or a search is typed, so each key is a letter.
    pub fn typing(&self) -> bool {
        self.r.foot().1.is_some() || self.leads() == Some("Enter")
    }

    /// The key that comes before a y, an n or a Tab of the board: while a comment or a search is typed, or something is
    /// selected, they are letters or the reader's. None when they count at once.
    pub fn leads(&self) -> Option<&'static str> {
        let (foot, typed) = (self.foot(), self.r.foot().1);
        if foot.contains(" COMMENT") {
            return Some("Enter");
        }
        (typed.is_some() || foot.contains(" VISUAL") || foot.contains(" V-")).then_some("Escape")
    }

    /// No comment, search or command is half typed, and nothing is selected. The reader itself says so only while one reads. In normal mode
    /// its foot has what is typed of a command right behind the name of the file, and else blanks or, where there is no room, its first hint.
    pub fn rests(&self) -> bool {
        let foot = self.foot();
        let half = foot.strip_prefix(" NORMAL  ").and_then(|f| f.split_once("  ")).and_then(|f| f.1.split(' ').next());
        self.r.reading("j") || self.leads().is_none() && !foot.contains(" again deletes ") && half.is_some_and(|h| ["", "Enter", "Escape", "Backspace", "comment", "]l", "]c"].contains(&h))
    }

    /// A number for each row of the page as it is on the screen.
    pub fn signs(&self) -> Vec<u64> {
        (0..self.r.rows()).map(|y| self.r.sign(y, 1)).collect()
    }

    /// Back to reading, from normal mode or from half a command.
    pub fn calm(&mut self) -> bool {
        for _ in 0..3 {
            if self.r.reading("y") {
                break;
            }
            self.r.key("\x1b");
        }
        self.r.reading("y")
    }

    /// Whether the page is still the file that was made here, and nobody has written to it since.
    pub fn as_made(&self) -> bool {
        self.made.is_some() && self.made == as_made(&self.page)
    }

    /// Whether the entry has another text by now.
    pub fn stale(&self, entry: &Entry, dir: &Path) -> bool {
        page(entry, dir).0 != self.text
    }

    /// The part that a line of the page is in, and the line there. None for the one about the whole entry.
    pub fn place(&self, line: usize) -> Option<(usize, usize)> {
        if line >= self.whole {
            return None;
        }
        // A part begins with its heading, 2 lines above its text. What stands above the page has no lines in it.
        let begins = |p: usize| if p == 0 { 0 } else { self.starts[p] - 2 };
        let p = (0..self.starts.len()).rfind(|p| self.asks.as_ref().is_none_or(|a| a.0 != *p) && begins(*p) <= line).unwrap_or(0);
        Some((p, (line + 1).saturating_sub(self.starts[p]).max(1)))
    }

    /// The sections of the entry as its head counts them, each with its part. What is asked is the first one and has none. Where it is one
    /// question the summary belongs to it, and what stands above the page is no section of its own.
    pub fn sections(&self, entry: &Entry) -> Vec<(String, Option<usize>)> {
        let asked = entry.can_say().then(|| (if entry.each.is_empty() { "Question" } else { "Questions" }.to_string(), None));
        let with = asked.is_some() && !entry.apart();
        let own = |i: usize| !(with && i == 0) && self.asks.as_ref().is_none_or(|a| a.0 != i);
        asked.into_iter().chain(entry.parts.iter().enumerate().filter(|(i, _)| own(*i)).map(|(i, p)| (p.0.clone(), Some(i)))).collect()
    }

    /// The number of the section that a part is in.
    pub fn section(&self, entry: &Entry, part: usize) -> usize {
        self.sections(entry).iter().position(|s| s.1 == Some(part)).map_or(1, |i| i + 1)
    }

    /// Each comment gets the line where the reader has found its words on this page. Nothing else of it changes.
    pub fn place_words(&mut self, entry: &mut Entry) {
        let file = std::fs::read_to_string(&self.notes).unwrap_or_default();
        if file == self.known {
            return;
        }
        let bare = |s: &str| s.split_whitespace().collect::<String>();
        let mut found: Vec<_> = read(&file).into_iter().filter(|f| self.page.ends_with(&f.0)).filter_map(|(_, line, text, quote)| Some((self.place(line)?, bare(&text), bare(&quote)))).collect();
        // The file has them from the top down. So where 2 say the same on the same words, the upper one stays the upper one.
        let parts = &entry.parts;
        let mut notes: Vec<_> = entry.notes.iter_mut().filter(|n| n.sent.is_none()).filter_map(|n| Some((parts.iter().position(|p| p.1 == n.part)?, n))).collect();
        notes.sort_by_key(|(p, n)| (*p, n.line));
        for (_, n) in notes {
            if let Some(i) = found.iter().position(|f| f.1 == bare(&n.text) && f.2 == bare(&n.quote)) {
                let (p, line) = found.remove(i).0;
                (n.part, n.line) = (parts[p].1.clone(), line);
            }
        }
        self.known = file;
    }

    /// The part and the own words of a comment in the file: by them 2 Floors know it.
    fn word(&self, entry: &Entry, page: &str, line: usize, text: &str) -> (String, String) {
        let part = if self.page.ends_with(page) { self.place(line).map_or("", |(p, _)| &entry.parts[p].1) } else { page };
        (part.into(), crate::board::own_words(text).into())
    }

    /// Take over what was written since. HERE is that a key of this Floor did it. Says whether there was something.
    pub fn hear(&mut self, entry: &mut Entry, here: bool) -> bool {
        let file = std::fs::read_to_string(&self.notes).unwrap_or_default();
        if file == self.known {
            return false;
        }
        // Another Floor makes the file anew with what is not sent. So what is missing there is what was gone, and the same words that still stand there are the new ones.
        if !here && !self.gone.is_empty() {
            let words = |file: &str| -> Vec<_> { read(file).iter().map(|(page, line, text, _)| self.word(entry, page, *line, text)).collect() };
            let (mut less, now) = (words(&self.known), words(&file));
            now.iter().for_each(|w| drop(less.iter().position(|l| l == w).map(|i| less.remove(i))));
            self.gone.retain(|g| less.iter().position(|l| l == g).map(|i| less.remove(i)).is_none());
        }
        let (was, was_whole) = (std::mem::take(&mut entry.notes), std::mem::take(&mut entry.whole));
        // The same words typed once more are another comment than those that ph has refused.
        let time = |of: &[Note], part: &str, text: &str| of.iter().find(|n| n.sent.is_none() && !self.away.contains(&n.at) && n.part == part && n.text == text).map_or(now(), |n| n.at);
        // What was gone is no new comment as long as it stands there. Once it is out of the file, the same words are one.
        let mut gone = std::mem::take(&mut self.gone);
        for (page, line, text, quote) in read(&file) {
            // As the reader does it: the path may be a shorter one.
            let place = if self.page.ends_with(&page) { self.place(line).map(|(p, l)| (entry.parts[p].1.clone(), l)) } else { Some((page, line)) };
            let word = (place.as_ref().map_or(String::new(), |p| p.0.clone()), crate::board::own_words(&text).to_string());
            if let Some(i) = gone.iter().position(|g| *g == word) {
                self.gone.push(gone.remove(i));
                continue;
            }
            match place {
                Some((part, line)) => {
                    // What a tab shows goes nowhere, also not as the line that a comment is on.
                    let quote = if entry.menu_since > 0.0 && !entry.message.contains(quote.trim_start_matches("> ").trim()) { String::new() } else { quote };
                    entry.notes.push(Note { at: time(&was, &part, &text), part, line, quote, text, sent: None })
                }
                None => entry.whole.push(Note { at: time(&was_whole, "", &text), part: String::new(), line: 0, quote: String::new(), text, sent: None }),
            }
        }
        // One that was on its way when the page was opened is not in its file, also when ph has refused it since.
        let stays = |n: &Note| n.sent.is_some() || self.away.contains(&n.at);
        entry.notes.extend(was.into_iter().filter(stays));
        entry.whole.extend(was_whole.into_iter().filter(stays));
        self.known = file;
        true
    }
}

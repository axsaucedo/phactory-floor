//! What a session asks at a menu in its own tab. ph says that it stands at one, and only then its screen is read. What stands there is foreign text: of
//! it only the question and its numbered lines are taken, and they are on the entry and its page alone, in no message and no other file. ph has no key for it here.
use super::{FRESH, asks};
use crate::json::J;
use std::sync::{Mutex, atomic::Ordering::Relaxed};

#[derive(Clone, PartialEq)]
pub(super) struct Menu {
    /// The agent, if it is a known one.
    who: Option<&'static str>,
    pub ask: String,
    /// Each number with its words.
    lines: Vec<(usize, String)>,
}

/// The tab, since when it stands at that menu, and the menu if it could be read.
pub(super) type Read = Vec<(String, f64, Option<Menu>)>;
static READ: Mutex<Read> = Mutex::new(Vec::new());

pub(super) fn all() -> Read {
    READ.lock().unwrap().clone()
}

/// The sessions that stand at a menu, by what ph says: as store.py takes them (waits). Those whose question ph has given to the floor are not read.
fn at(ls: &J, waiting: &J) -> Vec<(String, f64)> {
    let theirs = std::env::var_os("PH_ASKS").and_then(|f| std::fs::read_to_string(f).ok()).and_then(|t| crate::json::parse(&t));
    let one = |w: &J| (w.get("pane").str().to_string(), w.get("waiting_since").num().unwrap_or(0.0));
    let menu = |w: &&J| w.get("group").str() == "holds" && !["phantom", "needs", "page"].contains(&w.get("kind").str()) && !["working", "gone"].contains(&w.get("state").str());
    // The last one counts, as in store.py.
    let mut out: Vec<(String, f64)> = Vec::new();
    for w in waiting.arr().iter().filter(menu).chain(ls.arr().iter().filter(|p| p.get("state").str() == "blocked" && p.get("kind").str() == "permission" && !waiting.arr().iter().any(|w| menu(&w) && w.get("pane").str() == p.get("pane").str()))).map(one) {
        out.retain(|o| o.0 != w.0);
        out.push(w);
    }
    out.retain(|o| !o.0.is_empty() && !theirs.as_ref().is_some_and(|t| t.arr().iter().any(|a| a.get("pane").str() == o.0)));
    out
}

/// Each time the floor hears ph. A menu counts only if two looks are the same and ph has the same one before and after: a key of the one before would be
/// the worst thing to say.
pub(super) fn look(ls: &J, waiting: &J, again: impl Fn() -> Option<(J, J)>, screen: impl Fn(&str) -> Option<String>) {
    let who = |pane: &str| {
        // Its command is often the shell that it was started from.
        match ls.arr().iter().find(|p| p.get("pane").str() == pane)?.get("program").str() {
            "claude" => Some("Claude Code"),
            "codex" => Some("Codex"),
            "copilot" => Some("Copilot"),
            _ => None,
        }
    };
    let read = |all: &[(String, f64)]| all.iter().map(|(p, _)| screen(p).and_then(|t| of(&t)).map(|(ask, lines)| Menu { who: who(p), ask, lines })).collect::<Vec<_>>();
    let there = at(ls, waiting);
    let mut one = read(&there);
    if one.iter().any(Option::is_some) {
        let then = again().map_or(Vec::new(), |(ls, waiting)| at(&ls, &waiting));
        let two = read(&there);
        for (i, m) in one.iter_mut().enumerate() {
            *m = m.take().filter(|m| two[i].as_ref() == Some(m) && then.contains(&there[i]));
        }
    }
    let new: Read = there.into_iter().zip(one).map(|((p, t), m)| (p, t, m)).collect();
    let mut old = READ.lock().unwrap();
    if *old != new {
        *old = new;
        FRESH.store(true, Relaxed);
    }
}

/// So much of a question and of a line is shown.
fn short(text: &str, most: usize) -> String {
    let text = asks::flat(text);
    if text.chars().count() > most { format!("{}\u{2026}", text.chars().take(most - 1).collect::<String>().trim_end()) } else { text }
}

/// A row that says which keys there are.
fn keys(row: &str) -> bool {
    ["esc", "enter", "tab", "ctrl", "\u{2191}"].iter().any(|k| row.to_lowercase().contains(k))
}

/// The menu at the end of a screen: numbers from 1 up without a gap, one of them marked, a question right above, and below only which keys there are.
/// Whatever is otherwise is none: then nobody is told a key.
fn of(screen: &str) -> Option<(String, Vec<(usize, String)>)> {
    if screen.contains(|c: char| c.is_control() && !matches!(c, '\n' | '\r' | '\t')) {
        return None;
    }
    // Below the frame of Copilot can be the status line of the host user, in one row.
    let screen = screen.trim_end();
    let screen = screen.rsplit_once('\n').filter(|(above, r)| above.trim_end().lines().last().is_some_and(|l| l.trim_start().starts_with('\u{2570}')) && !keys(r)).map_or(screen, |s| s.0);
    let rows: Vec<&str> = screen.lines().map(|r| r.trim_matches(|c: char| c.is_whitespace() || ('\u{2500}'..='\u{259f}').contains(&c))).collect();
    let line = |r: &str| {
        let own = r.trim_start_matches(['\u{276f}', '\u{203a}', '>']);
        let (n, words) = own.trim_start().split_once(['.', ')'])?;
        Some((n.parse::<usize>().ok().filter(|n| (1..=9).contains(n))?, words.strip_prefix(' ')?.trim().to_string(), own != r))
    };
    let last = rows.iter().rposition(|r| line(r).is_some())?;
    let mut below = last + 1;
    // The words of the last line can go on in the next row.
    let mut rest = String::new();
    while rows.get(below).is_some_and(|r| !r.is_empty() && !keys(r)) && below < last + 3 {
        rest += &format!(" {}", rows[below]);
        below += 1;
    }
    let hints: Vec<&&str> = rows[below..].iter().filter(|r| !r.is_empty()).collect();
    if hints.is_empty() || hints.len() > 3 || !hints.iter().all(|r| keys(r)) {
        return None;
    }
    let (mut lines, mut marked, mut i): (Vec<(usize, String)>, usize, usize) = (Vec::new(), 0, last + 1);
    loop {
        i = i.checked_sub(1)?;
        let Some((n, words, mark)) = line(rows[i]) else {
            if rows[i].is_empty() || rest.len() > 400 {
                return None;
            }
            rest = format!(" {}{rest}", rows[i]);
            continue;
        };
        if lines.last().is_some_and(|l| l.0 != n + 1) {
            return None;
        }
        lines.push((n, short(&(words + &std::mem::take(&mut rest)), 80)));
        marked += mark as usize;
        if n == 1 {
            break;
        }
    }
    lines.reverse();
    let end = rows[..i].iter().rposition(|r| !r.is_empty())?;
    if lines.len() < 2 || marked != 1 || !rows[end].ends_with('?') {
        return None;
    }
    // It can be longer than a row. Where it begins must be sure, since a command can stand above it.
    let begins = |r: &str| ["Do ", "Would ", "Allow ", "Is ", "Are ", "Trust ", "Should ", "May ", "Can ", "What ", "Which ", "How "].iter().any(|w| r.starts_with(w));
    let from = (end.saturating_sub(3)..=end).rev().take_while(|n| !rows[*n].is_empty()).find(|n| begins(rows[*n])).or((end == 0 || rows[end - 1].is_empty()).then_some(end))?;
    Some((short(&rows[from..=end].join(" "), 180), lines))
}

/// Between our quotes: with one of its own a line could look like more lines.
fn inside(text: &str) -> String {
    text.replace('"', "'")
}

/// The lines of a menu, and none is better than another. ph itself goes to one with the arrows and Enter in all three programs, and none of them says on
/// its screen that a number takes a line, so no key is named for one.
pub(super) fn lines<'a>(lines: impl Iterator<Item = (usize, &'a str)>, known: bool) -> String {
    let all: Vec<String> = lines.map(|(n, w)| if ["Yes", "No"].contains(&w) { format!("{n} is {w}") } else { format!("{n} is \"{}\"", inside(w)) }).collect();
    format!("{}. Choose it there{}.", all.join(", "), if known { " with the arrows and Enter" } else { "" })
}

/// The first line of an entry that only its tab can answer.
pub(super) fn first(pane: &str, menu: Option<&Menu>) -> String {
    let pane = asks::flat(pane);
    let Some(m) = menu else { return format!("The tab {pane} asks something. t goes to it.") };
    let who = m.who.map_or(format!("The tab {pane} asks"), |w| format!("{w} asks in the tab {pane}"));
    format!("{who}: \"{}\" {} t goes to it.", inside(&m.ask), lines(m.lines.iter().map(|(n, w)| (*n, w.as_str())), m.who.is_some()))
}

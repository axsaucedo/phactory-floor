// The one order of all work: a file for each piece of work, in the folder of its workstream, and work/priority.md with the order of all that are open.
use super::*;

/// The names of its headings, and the place up to which each goes.
const LEVELS: [(&str, usize); 3] = [("Curated", 30), ("Rough", 60), ("Piled", usize::MAX)];
/// So many days a file stays in work/done.
const KEPT: i64 = 7;
/// It stood over the first lists, and goes with the next writing.
const INTRO: [&str; 2] = ["# The order of all open work", "The higher a line stands, the earlier it goes. `ph work` writes the numbers and the headings, and lines may be moved by hand."];

pub fn folder() -> PathBuf {
    set("PH_WORK").map_or_else(|| ph_dir().join("phantom/work"), PathBuf::from).components().collect()
}

/// The fields at the top of a file, up to the first empty line.
fn head(path: &Path) -> Out<HashMap<String, String>> {
    let all = loose(path)?;
    Ok(all.split("\n\n").next().unwrap_or("").split('\n').filter_map(|l| l.split_once(": ")).map(|(k, v)| (k.into(), v.into())).collect())
}
fn of<'a>(h: &'a HashMap<String, String>, k: &str) -> &'a str {
    h.get(k).map_or("", String::as_str)
}
fn stem(p: &Path) -> String {
    p.file_stem().unwrap_or_default().to_string_lossy().into()
}
fn tag_of(p: &Path) -> String {
    p.parent().and_then(Path::file_name).unwrap_or_default().to_string_lossy().into()
}
/// All below a folder that is no folder itself, and the folders, the deepest last.
fn below(dir: &Path) -> (Vec<PathBuf>, Vec<PathBuf>) {
    let (mut files, mut dirs) = (Vec::new(), Vec::new());
    for p in names_in(dir).iter().map(|n| dir.join(n)) {
        if p.is_dir() && !p.is_symlink() {
            let (f, d) = below(&p);
            dirs.push(p);
            files.extend(f);
            dirs.extend(d);
        } else {
            files.push(p);
        }
    }
    (files, dirs)
}

type Files = BTreeMap<String, PathBuf>;
struct Order {
    work: PathBuf,
    list: PathBuf,
    done: PathBuf,
}

impl Order {
    fn at(work: &Path) -> Order {
        Order { work: work.into(), list: work.join("priority.md"), done: work.join("done") }
    }
    /// Every open piece: its ID and its file. One right in work keeps its place too, and is named (command).
    fn files(&self) -> Out<Files> {
        let mut out = Files::new();
        let dirs = names_in(&self.work).iter().map(|n| self.work.join(n)).filter(|d| d.is_dir() && *d != self.done).collect::<Vec<_>>();
        for dir in dirs.iter().chain([&self.work]) {
            for p in names_in(dir).iter().filter(|n| n.strip_suffix(".md").is_some_and(is_short)).map(|n| dir.join(n)) {
                if *dir == self.work && !of(&head(&p)?, "ended").is_empty() {
                    continue;
                }
                if let Some(was) = out.get(&stem(&p)) {
                    return Err(format!("{} is there twice: {} and {}. Put one of them away by hand", stem(&p), was.display(), p.display()));
                }
                out.insert(stem(&p), p);
            }
        }
        Ok(out)
    }
    fn ended(&self, all: &Files) -> HashSet<String> {
        store::ever(&self.work).into_iter().filter(|i| !all.contains_key(i)).collect()
    }
    /// Those that git keeps on this Mac. The list and the weeks go to GitHub, so they say nothing of such a piece. Where git gives no answer nothing is written.
    fn private<'a>(&self, paths: impl IntoIterator<Item = &'a PathBuf>) -> Out<HashSet<PathBuf>> {
        let paths: Vec<String> = paths.into_iter().map(|p| p.to_string_lossy().into()).collect();
        let r = git(&self.work, &["check-ignore", "--no-index", "-z", "--stdin"], &paths.join("\0"))?;
        if !matches!(r.code, 0 | 1) && !r.err.contains("not a git repository") {
            return Err(format!("git does not say which pages stay on this Mac: {}", cut(&one_line(&r.err), 200)));
        }
        Ok(r.out.split('\0').filter(|p| !p.is_empty()).map(PathBuf::from).collect())
    }
    /// The folders of the cards. After the change of its name the old one is a link, and git says nothing of what is behind a link.
    fn floors(&self) -> Vec<PathBuf> {
        ["board", "floor"].iter().map(|x| self.work.with_file_name(x)).filter(|p| !p.is_symlink()).collect()
    }
    /// The line for git comes before the file, since what is there may be on GitHub within seconds. The Floor makes a copy of each page in its own folder, which goes there too.
    fn keep_here(&self, id: &str) -> Out<()> {
        let top = git(&self.work, &["rev-parse", "--show-toplevel"], "")?.out.trim().to_string();
        let f = Path::new(or(&top, "/nowhere")).join(".gitignore");
        if top.is_empty() || !f.exists() {
            return Err(format!("there is no .gitignore above {} that could keep it on this Mac", self.work.display()));
        }
        let real = |p: &Path| fs::canonicalize(p).map_err(disk(p));
        let (work, top) = (real(&self.work)?, real(Path::new(&top))?);
        let at = work.strip_prefix(&top).map_err(|e| e.to_string())?;
        let all = strict(&f)?;
        let mut l: Vec<String> = all.split('\n').map(String::from).collect();
        let begin = format!("/{}/**/", at.display());
        let n = l.iter().rposition(|x| x.starts_with(&begin)).unwrap_or(l.len() - 1);
        let floors = ["board", "floor"].iter().map(|x| format!("/{}/**/work-{id}.*", at.with_file_name(x).display()));
        l.splice(n + 1..n + 1, std::iter::once(format!("{begin}{id}.md")).chain(floors));
        put(&f, &l.join("\n"))
    }
    fn words(&self, id: &str, path: &Path, here: &HashSet<PathBuf>) -> Out<String> {
        if here.contains(path) {
            return Ok(format!("{id} on this Mac"));
        }
        let h = head(path)?;
        Ok(format!("{id} {} #{}", one_line(h.get("title").map_or("no title", String::as_str)), tag_of(path)))
    }
    /// The IDs as they stand in the list, then those that it doesn't name. A line that says nothing we know stops all writing: somebody meant something by it.
    fn order(&self, all: &Files) -> Out<Vec<String>> {
        let (mut ids, was): (Vec<String>, String) = (Vec::new(), if self.list.exists() { strict(&self.list)? } else { String::new() });
        let ended = OnceCell::new();
        for (n, l) in (1..).zip(was.split('\n')) {
            if l.trim_matches(space).is_empty() || LEVELS.iter().any(|h| l.strip_prefix("## ") == Some(h.0)) || INTRO.contains(&l) {
                continue;
            }
            let rest = l.split_once('.').filter(|p| digits(p.0)).map(|p| p.1).or(l.strip_prefix('-')).unwrap_or(l).trim_start_matches(space);
            let id = rest.get(..3).filter(|i| is_short(i) && is_over(&rest[3..]));
            match id {
                Some(i) if all.contains_key(i) => {
                    if !ids.iter().any(|x| x == i) {
                        ids.push(i.into());
                    }
                }
                Some(i) if ended.get_or_init(|| self.ended(all)).contains(i) => {}
                _ => return Err(format!("line {n} of {} names no open piece: {}. Take it out, or put its file back", self.list.display(), cut(l, 70))),
            }
        }
        let new: Vec<String> = all.keys().filter(|i| !ids.contains(i)).cloned().collect();
        ids.extend(new);
        Ok(ids)
    }
    /// HERE are those that git keeps on this Mac.
    fn write(&self, ids: &[String], all: &Files, here: &HashSet<PathBuf>) -> Out<()> {
        let (mut out, mut n) = (String::new(), 0);
        for (name, upto) in LEVELS {
            if n > 0 {
                if n >= ids.len() {
                    break;
                }
                out += &format!("\n## {name}\n\n");
            }
            for (k, i) in ids.iter().enumerate().take(upto).skip(n) {
                out += &format!("{}. {}\n", k + 1, self.words(i, &all[i], here)?);
            }
            n = upto;
        }
        put(&self.list, &out)
    }
    /// Where a new piece stands: in the top 10 those and its neighbours in its workstream, else its neighbours in the whole order. Nothing is looked up, so it is there at once.
    fn around(&self, ids: &[String], all: &Files, id: &str, here: &HashSet<PathBuf>) -> Out<String> {
        let (n, tag) = (place_of(ids, id), tag_of(&all[id]));
        let line = |i: &String| -> Out<String> {
            let words = self.words(i, &all[i], here)?;
            let l = format!("{}. {}", place_of(ids, i) + 1, words.strip_suffix(&format!(" #{}", tag_of(&all[i]))).unwrap_or(&words));
            Ok(if i == id { format!("**{l}**") } else { l })
        };
        let near = |l: Vec<&String>| {
            let k = l.iter().position(|i| *i == id).unwrap_or(0);
            l.into_iter().skip(k.max(2) - 2).take(k.min(2) + 3).map(line).collect::<Out<Vec<String>>>()
        };
        if n >= 10 {
            return Ok(near(ids.iter().collect())?.join("\n"));
        }
        let mut out = vec!["Top 10".to_string()];
        out.extend(ids.iter().take(10).map(line).collect::<Out<Vec<String>>>()?);
        out.extend([String::new(), format!("#{tag}")]);
        out.extend(near(ids.iter().filter(|i| all[*i].parent() == all[id].parent()).collect())?);
        Ok(out.join("\n"))
    }

    fn show(&self, ids: &[String], all: &Files, only: &str, here: &HashSet<PathBuf>) -> Out<()> {
        if ids.is_empty() {
            line("No work yet. Tell the phantom what you want, and it gets a place here.");
            return Ok(());
        }
        let rows: Vec<(usize, &String)> = (1..).zip(ids).filter(|(n, i)| match only {
            "" | "cards" => *n <= 30,
            "all" => true,
            tag => tag_of(&all[*i]) == tag,
        }).collect();
        // Where each one stands is looked up for the Floor in the same way, so that the list and the Floor never say two things.
        let (w, store) = (Work::at(board()), Store::at(&board()));
        let every = w.all_work();
        let those: Vec<String> = rows.iter().map(|r| r.1.clone()).collect();
        let stands: Vec<J> = w.rows(Some(&those), &every).into_iter().chain(w.unread_rows()).collect();
        let floor = w.cards();
        let lost = every.iter().filter(|p| w.lost(p, &floor)).count();
        if lost > 0 {
            line(format!("Nobody has {lost} of the pieces that have begun. ph work all says which"));
        }
        let cards = if only == "cards" { store.all_of_them() } else { Vec::new() };
        for (n, i) in &rows {
            let says = stands.iter().rfind(|r| r.get("id").str() == *i).map_or("Stopped, its page cannot be read", |r| r.get("says").str());
            line(format!("{n:3} {} \u{b7} {says}", self.words(i, &all[*i], here)?));
            if only == "cards" {
                for (c, title, says) in store.its_cards(i, of(&head(&all[*i])?, "cards"), &cards) {
                    line(format!("      card {c}{}, {says}", if here.contains(&all[*i]) { String::new() } else { format!(" {}", one_line(&title)) }));
                }
            }
        }
        if rows.len() < ids.len() {
            line(format!("{} of {}. ph work all prints every piece", rows.len(), ids.len()));
        }
        Ok(())
    }

    fn end(&self, ids: &mut Vec<String>, all: &mut Files, id: &str, what: &str, who: &str) -> Out<()> {
        let p = all.get(id).cloned().ok_or_else(|| format!("there is no open piece {id}"))?;
        let (what, who) = (one_line(what), one_line(who));
        if let Some(why) = proof(&what)? {
            return Err(why);
        }
        if who.is_empty() || who == of(&head(&p)?, "session") {
            return Err("WHO has looked at it, and is not the session that did it".into());
        }
        let page = strict(&p).map_err(|e| format!("the page of {id} cannot be read: {e}. No program changes it, so put {} right by hand", p.display()))?;
        let left: Vec<&str> = page.split('\n').filter_map(|l| l.strip_prefix("- [ ] ")).collect();
        if !what.starts_with("no: ") && !left.is_empty() {
            return Err(format!("{} of its checks are open, first: {}", left.len(), cut(left[0], 70)));
        }
        let w = Work::at(board());
        w.load(id)?;
        if let Some(why) = w.not_in_use(&what)? {
            return Err(why);
        }
        let (now, day) = (stamp(crate::board::now()), self.done.join(cut(&stamp(crate::board::now()), 10)));
        fs::create_dir_all(&day).map_err(disk(&day))?;
        let (top, gap, rest) = page.split_once("\n\n").map_or((page.as_str(), "", ""), |(t, r)| (t, "\n\n", r));
        put(&p, &format!("{top}\nworkstream: {}\nended: {now}\nproof: {what}\nseen by: {who}{gap}{rest}", tag_of(&p)))?;
        let to = day.join(format!("{id}.md"));
        fs::rename(&p, &to).map_err(disk(&p))?;
        ids.retain(|i| i != id);
        all.remove(id);
        self.write(ids, all, &self.private(all.values())?)?;
        line(format!("{id} has ended, and its file is {}", to.display()));
        Ok(())
    }
    /// A day goes only when GitHub's main has each of its files as it is here. The lines are written first, so a stop in between loses nothing.
    fn clean(&self) -> Out<()> {
        let today = date(&stamp(crate::board::now())).unwrap_or(0);
        let days: Vec<(String, i64)> = names_in(&self.done).into_iter().filter_map(|n| date(&n).filter(|d| n.len() == 10 && *d < today - KEPT).map(|d| (n, d))).filter(|d| self.done.join(&d.0).is_dir()).collect();
        if days.is_empty() {
            line(format!("nothing in {} is over {KEPT} days old", self.done.display()));
            return Ok(());
        }
        let r = git(&self.work, &["fetch", "-q", "origin", "main"], "")?;
        if r.code != 0 {
            return Err(format!("GitHub does not answer, so nothing goes: {}", cut(&one_line(&r.err), 200)));
        }
        for (name, at) in days {
            let d = self.done.join(&name);
            let (files, mut dirs) = below(&d);
            let stay = self.private(&files)?;
            let its: Vec<&PathBuf> = files.iter().filter(|p| !stay.contains(*p)).collect();
            let mut far = Vec::new();
            for p in &its {
                let rel = p.strip_prefix(&self.work).unwrap_or(p).to_string_lossy();
                let there = git(&self.work, &["rev-parse", "-q", "--verify", &format!("FETCH_HEAD:./{rel}")], "")?.out;
                if p.is_symlink() || there.trim().is_empty() || there != git(&self.work, &["hash-object", "--no-filters", &p.to_string_lossy()], "")?.out {
                    far.push(p.file_name().unwrap_or_default().to_string_lossy());
                }
            }
            if let Some(first) = far.first() {
                warn(&format!("{name} stays: GitHub does not have {} of its {} files as they are here, first {first}", far.len(), its.len()));
                continue;
            }
            // The year and the week are those of its Thursday. 1 January 1970 was one.
            let thursday = (at + 3).div_euclid(7) * 7;
            let y: i64 = cut(&stamp(thursday as f64 * 86400.0), 4).parse().unwrap_or(0);
            let w = (thursday - crate::py::days(y, 1, 1)) / 7 + 1;
            let week = self.done.join(format!("{y}-w{w:02}.md"));
            let mut had = if week.exists() { strict(&week)? } else { format!("# Ended in week {w} of {y}\n\n") };
            for p in its.iter().filter(|p| is_short(&stem(p))) {
                if had.split('\n').any(|l| l.starts_with(&format!("- {} ", stem(p)))) {
                    continue;
                }
                let h = head(p)?;
                had += &format!("- {} {} #{} \u{b7} {name} \u{b7} yes: {} ({}) \u{b7} {}\n", stem(p), one_line(of(&h, "title")), of(&h, "workstream"), cut(&one_line(of(&h, "yes")), 120), of(&h, "source"), of(&h, "proof"));
            }
            put(&week, &had)?;
            for p in &its {
                fs::remove_file(p).map_err(disk(p))?;
            }
            // Only those that are empty now: no other can be removed like this.
            dirs.insert(0, d);
            dirs.iter().rev().for_each(|x| drop(fs::remove_dir(x)));
            if !its.is_empty() {
                line(format!("{name}: {} files went, and their lines stand in {}", its.len(), week.file_name().unwrap_or_default().to_string_lossy()));
            }
        }
        Ok(())
    }
}

/// The folder of the cards, which the list asks about.
fn board() -> PathBuf {
    set("BOARD_DIR").map_or_else(|| floor_of(&ph_dir().join("phantom")), PathBuf::from).components().collect()
}
fn place_of(ids: &[String], id: &str) -> usize {
    ids.iter().position(|i| i == id).unwrap_or(0)
}
/// A day as a number, if this begins with one.
fn date(s: &str) -> Option<i64> {
    let day = s.get(..10).filter(|d| shaped(d, "0000-00-00"))?;
    when(&format!("{day} 00:00")).map(|t| t as i64 / 86400)
}
/// Why this is no proof, or nothing. It can also say that there is none, with the reason.
fn proof(s: &str) -> Out<Option<String>> {
    if let Some((repo, sha)) = commit(s).filter(|c| !c.0.contains(space)) {
        for main in ["main", "master", "origin/main", "origin/master"] {
            if git(Path::new(&repo), &["merge-base", "--is-ancestor", sha, main], "")?.code == 0 {
                return Ok(None);
            }
        }
        return Ok(Some(format!("{sha} is not in main of {repo}")));
    }
    if let Some(f) = s.strip_prefix("file ").filter(|f| f.len() > 1 && f.starts_with(['/', '~'])) {
        return Ok((!home(f).exists()).then(|| format!("{f} is not there")));
    }
    let is_no = s.strip_prefix("no: ").is_some_and(|r| !r.trim_matches(space).is_empty());
    Ok((!is_no && !is_page(s)).then(|| "a proof is as: commit REPO SHA, file /WHOLE/PATH, page ADDRESS, or no: REASON".into()))
}
fn at(place: &str) -> Out<usize> {
    if digits(place) && !place.starts_with('0') { Ok(place.parse::<usize>().unwrap_or(usize::MAX) - 1) } else { Err("a place is a number, 1 or more".into()) }
}
fn told(ids: &[String], id: &str) -> String {
    let n = place_of(ids, id);
    format!("{id} is at place {} of {}{}", n + 1, ids.len(), ids.get(n + 1).map_or(", the last one".into(), |next| format!(", before {next}")))
}

/// The runs that wait, each as its session and what it is, and who started which session. Both may take long, so they are asked before anything is locked.
type Queue = (Vec<(String, String)>, HashMap<String, String>);
fn queued(file: Option<&String>) -> Out<Queue> {
    let its = if let Some(f) = file {
        let all = strict(Path::new(f)).map_err(|e| format!("{e}: {f}"))?;
        let rows = json::whole(&all).ok().filter(|q| matches!(q, J::Arr(_)) && q.arr().iter().all(|x| !x.arr().is_empty()));
        let rows = rows.ok_or_else(|| format!("{f} is no list of [SESSION, MINUTES, WHAT]"))?;
        rows.arr().iter().map(|x| (say(&x.arr()[0]), x.arr().get(2).map_or(String::new(), say))).collect()
    } else {
        let all = std::io::read_to_string(std::io::stdin()).map_err(|e| format!("stdin: {}", why(&e)))?;
        let one = |l: &str| l.trim_start_matches(space).split_once(space).map_or((l.trim_matches(space).to_string(), String::new()), |(s, w)| (s.into(), w.trim_start_matches(space).into()));
        lines(&all).filter(|l| !l.trim_matches(space).is_empty()).map(one).collect()
    };
    let said = ph(&["ls", "--json"], 20).ok().and_then(|r| json::whole(&r.out).ok());
    if said.is_none() {
        warn("ph does not answer, so the runs of workers whose session has the piece stand last");
    }
    Ok((its, said.unwrap_or(J::Null).arr().iter().map(|p| (say(p.get("pane")), or_nothing(p.get("parent")))).collect()))
}
/// A run goes by the piece that it names, else by that of its session, else of the one that started the session. Of several pieces the lowest counts, so that nobody
/// gets ahead by not saying which. Among the runs of one piece the older one is first, and a run without a piece is last.
fn runs(ids: &[String], all: &Files, (its, parent): &Queue) -> Out<()> {
    let mut has: HashMap<String, Vec<usize>> = HashMap::new();
    for (n, i) in ids.iter().enumerate() {
        has.entry(of(&head(&all[i])?, "session").into()).or_default().push(n);
    }
    let piece = |who: &str, what: &str| {
        if let Some(n) = ids.iter().rposition(|i| stands(what, i)) {
            return (Some(n), String::new());
        }
        let (mut seen, mut who) = (HashSet::new(), who);
        while !who.is_empty() && seen.insert(who) {
            if let Some(mine) = has.get(who) {
                return (mine.last().copied(), if mine.len() > 1 { format!(" ({who} has {} pieces, and the run names none)", mine.len()) } else { String::new() });
            }
            who = parent.get(who).map_or("", String::as_str);
        }
        (None, " (no piece)".into())
    };
    let mut rows: Vec<_> = its.iter().map(|(who, what)| (piece(who, what), who, what)).collect();
    rows.sort_by_key(|r| r.0.0.unwrap_or(ids.len()));
    for ((n, note), who, what) in rows {
        let (place, id) = n.map_or(("-".into(), "---"), |n| ((n + 1).to_string(), ids[n].as_str()));
        line(format!("{place:>3} {id} {who}: {}{note}", one_line(what)));
    }
    Ok(())
}

/// The order with these words.
pub fn command(words: &[String]) -> Out<()> {
    let (cmd, v) = words.split_first().map_or(("", &[][..]), |(c, v)| (c.as_str(), v));
    if matches!(cmd, "help" | "--help" | "-h") {
        line(include_str!("order.txt").trim_end());
        return Ok(());
    }
    let asked = if cmd == "runs" { Some(queued(v.first())?) } else { None };
    let o = Order::at(&folder());
    let lock = lock(&o.work)?;
    let mut all = o.files()?;
    let mut ids = o.order(&all)?;
    let astray: Vec<String> = all.values().filter(|p| p.parent() == Some(&o.work)).map(|p| format!("{}.md", stem(p))).collect();
    if o.list.exists() && !astray.is_empty() {
        warn(&format!("{} in {} belongs into the folder of a workstream", astray.join(", "), o.work.display()));
    }
    if matches!(cmd, "add" | "move" | "end" | "clean") && std::env::var("PH_PANE").is_ok_and(|p| p != "phantom") {
        return Err("only the phantom changes the order. ph tell phantom \"TEXT\" reaches it".into());
    }
    match (cmd, v) {
        ("add", _) if v.iter().any(|w| w == "-h" || w == "--help") => line(include_str!("order.txt").trim_end()),
        ("add", _) => {
            let a = args(v, &[("--at", 1, false), ("--here", 0, false)], &["title", "tag"])?;
            let [title, tag] = a.all("") else { return Err("add takes a TITLE and a TAG".into()) };
            let (tag, here) = (tag.strip_prefix('#').unwrap_or(tag), a.has("--here"));
            let n = if a.has("--at") { at(a.one("--at"))? } else { ids.len() };
            let tags: Vec<String> = names_in(&o.work).into_iter().filter(|d| !d.starts_with('.') && d != "done" && o.work.join(d).is_dir()).collect();
            if !tags.iter().any(|t| t == tag) {
                return Err(format!("there is no workstream {tag}. There are: {}. A new one is a folder in {}, made by hand", or(&tags.join(", "), "none"), o.work.display()));
            }
            let title = one_line(title);
            if title.is_empty() {
                return Err("a piece needs a title".into());
            }
            let mut taken = Store::at(&board()).taken();
            taken.extend(all.keys().cloned().chain(o.ended(&all)));
            let id = store::a_new_one(&mut taken);
            if id.is_empty() {
                return Err("no ID is left".into());
            }
            let f = o.work.join(tag).join(format!("{id}.md"));
            if here {
                o.keep_here(&id)?;
            }
            let its: Vec<PathBuf> = std::iter::once(f.clone()).chain(o.floors().iter().map(|x| x.join(format!(".pages/work-{id}.md")))).collect();
            if o.private(&its)?.len() != if here { its.len() } else { 0 } {
                return Err(format!("git does not keep {id} as it should, so nothing was made"));
            }
            put(&f, &format!("id: {id}\ntitle: {title}\n\n## Pieces, each with its check\n\n## Reports\n\n"))?;
            all.insert(id.clone(), f.clone());
            ids.insert(n.min(ids.len()), id.clone());
            let here = o.private(all.values())?;
            o.write(&ids, &all, &here)?;
            line(format!("{}. Its file: {}\n\n{}", told(&ids, &id), f.display(), o.around(&ids, &all, &id, &here)?));
        }
        ("move", [id, place]) if all.contains_key(id) => {
            let n = at(place)?;
            ids.retain(|i| i != id);
            ids.insert(n.min(ids.len()), id.clone());
            o.write(&ids, &all, &o.private(all.values())?)?;
            line(told(&ids, id));
        }
        ("move", _) => return Err("move takes the ID of an open piece and its PLACE".into()),
        ("end", [id, what, who]) => o.end(&mut ids, &mut all, id, what, who)?,
        ("end", _) => return Err("end takes the ID, its PROOF and WHO has looked at it".into()),
        ("clean", _) => o.clean()?,
        ("runs", _) => runs(&ids, &all, &asked.unwrap_or_default())?,
        _ if all.contains_key(cmd) => line(format!("{}. {}\n\n{}", told(&ids, cmd), all[cmd].display(), loose(&all[cmd])?.trim_end_matches(space))),
        _ if matches!(cmd, "" | "all" | "cards") || cmd != "done" && o.work.join(cmd).is_dir() => {
            let here = o.private(all.values())?;
            o.write(&ids, &all, &here)?;
            drop(lock);
            o.show(&ids, &all, cmd, &here)?;
        }
        _ => return Err(format!("there is no piece, workstream or command {cmd}. ph work help lists them")),
    }
    Ok(())
}
/// A piece that a yes has just made gets its line in the list, if there is one. What is wrong with the list holds up no yes.
pub fn takes_its_line(work: &Path) {
    let o = Order::at(work);
    let done = || {
        let all = o.files()?;
        o.write(&o.order(&all)?, &all, &o.private(all.values())?)
    };
    if o.list.exists() && let Err(e) = done() {
        line(format!("it has no line in {} yet, since that has to be put right first: {e}", o.list.display()));
    }
}

//! ph as the board knows it: a socket that takes answers and a file that says what became of each. By ph's own docs/protocol.md and src/core/answers.rs:
//! an answer has an ID from the board and comes once. If it comes again, ph says how far the first one is, and does nothing.
//!
//! Not here: whether the board's own process asks and whether a key was pressed there just now (`NoProof` plays that), what ph checks on a screen, and
//! that it says by itself after 40 s that nothing came of an answer. A check says that with `becomes`. Not here either, so only the long suites have it:
//! a session that is at work and gets its answer next, an answer to a session that is not in its pane any more, a C-a that is pressed twice and so goes
//! to the board, and that ph keeps only its last 50 answers in the list.
use crate::json::{self, J, quote};
use md_editor::term::b64;
use std::path::{Path, PathBuf};

/// What ph says of an answer to the phantom that is read, when it has not seen a key for it.
pub const NO_PROOF: &str = "without proof that you typed it";
const NO_KEY: &str = "ph has seen no key of the host user on the Phactory Floor just now";

/// What ph does with an answer.
#[derive(Clone, Debug, PartialEq)]
pub enum How {
    Takes,
    /// It takes it, and its reply does not come.
    Silent,
    /// Nothing comes to ph, and so no reply.
    Lost,
    /// Neither now, but ph takes it later (`goes_on`).
    Late,
    /// It types it into the session, and cannot say whether it went in.
    Unsure(String),
    /// ph has seen no key: the phantom gets it all the same, and it is no yes there. A session does not get it.
    NoProof,
    Refuses(String),
}

struct Answer {
    id: String,
    /// The session that it is for, or nothing for the phantom.
    pane: String,
    /// The code of the question that it answers.
    ask: String,
    words: String,
    state: String,
    why: String,
    /// Whether it has seen their key for it.
    typed: bool,
}

pub struct Ph {
    at: PathBuf,
    pub told: Vec<String>,
    /// And for how many more answers.
    pub how: (How, usize),
    /// Those that the board answers by after a C-a.
    pub letters: String,
    /// It says whose an answer is. One from before does not, and says only later that it had no proof.
    pub says_whose: bool,
    /// It knows IDs and takes letters.
    new: bool,
    answers: Vec<Answer>,
    late: Vec<J>,
}

impl Ph {
    pub fn new(at: &Path) -> Ph {
        Ph { at: at.into(), told: Vec::new(), how: (How::Takes, 0), letters: String::new(), says_whose: true, new: true, answers: Vec::new(), late: Vec::new() }
    }
    /// For the next board, as after a start.
    pub fn begins(&mut self, new: bool) {
        *self = Ph { new, ..Ph::new(&self.at) };
        self.write();
    }

    /// One request, and the reply to it in JSON. None where it says nothing.
    pub fn hears(&mut self, request: &str) -> Option<String> {
        let r = json::parse(request).unwrap_or(J::Null);
        if r.get("op").str() == "whose" {
            return Some(self.whose(r.get("id").str(), r.get("text").str().trim_end()));
        }
        self.told.push(request.into());
        let said = match (r.get("op").str(), r.get("text").str()) {
            ("answer", "ready") => {
                self.letters = if self.new { letters(r.get("data").str()) } else { String::new() };
                Ok(self.letters.clone())
            }
            ("floor" | "enter" | "answer", text) if text != "ready" => {
                let how = if self.how.1 > 0 { self.how.0.clone() } else { How::Takes };
                self.how.1 = self.how.1.saturating_sub(1);
                match how {
                    How::Lost => return None,
                    How::Late => {
                        self.late.push(r);
                        return None;
                    }
                    How::Silent => {
                        let _ = self.takes(&r, &How::Takes);
                        return None;
                    }
                    _ => self.takes(&r, &how),
                }
            }
            _ => Ok(String::new()),
        };
        Some(match said {
            Ok(t) => format!("{{\"ok\":true,\"text\":{}}}", quote(&t)),
            Err(e) => format!("{{\"ok\":false,\"err\":{}}}", quote(&e)),
        })
    }

    /// Whether they typed this message, for the store and ph work. It is a question and no answer, so it is not in what ph was told.
    fn whose(&self, id: &str, text: &str) -> String {
        if !self.new || !self.says_whose {
            return "{\"ok\":false,\"err\":\"unknown op whose\"}".into();
        }
        let is = self.answers.iter().find(|a| a.id == id && a.pane.is_empty() && a.words == text).map_or("not known", |a| if a.typed { "typed" } else { "not typed" });
        format!("{{\"ok\":true,\"text\":{}}}", quote(is))
    }

    fn takes(&mut self, r: &J, how: &How) -> Result<String, String> {
        let s = |k: &str| r.get(k).str();
        let (op, id, text) = (s("op"), s("id"), s("text").trim_end());
        let nothing = match op {
            "floor" => "nothing was sent",
            "enter" => "nothing was typed",
            _ => "nothing was answered",
        };
        let one = !text.is_empty() && !text.starts_with(char::is_whitespace) && text.split('\n').skip(1).all(|l| l.starts_with(char::is_whitespace));
        if op == "floor" && !one {
            return Err(format!("an answer is one message: its first line is not set in, and all others are; {nothing}"));
        }
        if id.len() > 64 || !id.chars().all(|c| c.is_ascii_alphanumeric() || "-_.".contains(c)) {
            return Err(format!("an id has up to 64 letters, digits and - _ .; {nothing}"));
        }
        let question = self.questions().into_iter().find(|q| q.get("code").str() == s("name")).unwrap_or(J::Null);
        let (pane, words) = match op {
            "floor" => (String::new(), text.to_string()),
            "enter" => (s("pane").to_string(), format!("{text} {} {}", s("name"), s("data"))),
            _ => (question.get("pane").str().to_string(), format!("{text} {} {}", s("name"), s("data"))),
        };
        if let Some(a) = self.answers.iter().find(|a| a.id == id && !id.is_empty()) {
            // Of a question that has gone from the list only the answer itself still says whose it was.
            if a.words != words || op != "answer" && a.pane != pane {
                return Err(format!("the id {id} stands for another answer already; {nothing}"));
            }
            return Ok(if a.why.is_empty() { a.state.clone() } else { format!("{}: {}", a.state, a.why) });
        }
        let refused = match how {
            How::Refuses(why) => Some(why.clone()),
            How::NoProof if op != "floor" => Some(NO_KEY.into()),
            _ if op == "enter" && s("data").is_empty() => Some("the answer is empty, begins with / ! # or &, or has signs that do not show".into()),
            _ if op == "answer" && question == J::Null => Some("this question is over".into()),
            _ if op == "answer" && b64(question.get("text").str()) != s("data") => Some("the card does not say letter by letter what is asked".into()),
            _ => None,
        };
        let state = match (op, &refused) {
            // What did not come into the phantom's file was never there, and the same ID can be used again.
            ("floor", Some(why)) => return Err(format!("{why}; {nothing}")),
            (_, Some(_)) => "not entered",
            ("floor", None) => "arrived",
            ("enter", None) if matches!(how, How::Unsure(_)) => "not known",
            ("enter", None) => "entered",
            _ => "pressed",
        };
        if !id.is_empty() {
            let why = if let How::Unsure(why) = how { why.clone() } else { refused.clone().unwrap_or_default() };
            self.answers.push(Answer { id: id.into(), ask: s("name").into(), words, state: state.into(), why, pane: pane.clone(), typed: *how != How::NoProof });
        }
        if let Some(why) = refused {
            self.write();
            return Err(format!("{why}; {nothing}"));
        }
        if op == "floor" {
            use std::io::Write;
            std::fs::OpenOptions::new().create(true).append(true).open(self.at.join("notes")).and_then(|mut f| f.write_all(format!("{text}\n").as_bytes())).unwrap();
        }
        // The hook that asked has its answer, and the question is over. A dialog stays until its screen is another one.
        if op == "answer" && question.get("kind").str() != "dialog" {
            let left: Vec<String> = self.questions().iter().filter(|q| q.get("code").str() != s("name")).map(written).collect();
            std::fs::write(self.at.join("asks.json"), format!("[{}]", left.join(","))).unwrap();
            self.looks();
        }
        self.write();
        Ok(match (op, how) {
            ("floor", How::NoProof) => "not typed".into(),
            ("floor", _) => "typed".into(),
            ("enter", How::Unsure(why)) => format!("not known: {why}"),
            ("enter", _) => "taken".into(),
            _ => format!("{pane} has the {text}"),
        })
    }

    pub fn goes_on(&mut self) {
        for r in std::mem::take(&mut self.late) {
            let _ = self.takes(&r, &How::Takes);
        }
    }

    pub fn becomes(&mut self, state: &str, why: &str) {
        let phantom = ["arrived", "read"].contains(&state);
        let a = self.answers.iter_mut().rfind(|a| a.pane.is_empty() == phantom).expect("the check itself: ph has no such answer yet");
        (a.state, a.why) = (state.into(), why.into());
        self.write();
    }

    fn questions(&self) -> Vec<J> {
        std::fs::read_to_string(self.at.join("asks.json")).ok().and_then(|t| json::parse(&t)).map_or(Vec::new(), |j| j.arr().to_vec())
    }
    /// What it pressed for a question that is gone by now has come to something.
    pub fn looks(&mut self) {
        let there = self.questions();
        for a in self.answers.iter_mut().filter(|a| a.state == "pressed" && !there.iter().any(|q| q.get("code").str() == a.ask)) {
            (a.state, a.why) = ("done".into(), "the question has left its screen".into());
        }
        self.write();
    }

    /// The file as the board reads it, never half of it.
    fn write(&self) {
        if !self.new {
            return;
        }
        let waits = |a: &&Answer| a.pane.is_empty() && a.state == "arrived";
        let all: Vec<String> = self.answers.iter().enumerate().map(|(i, a)| {
            let before = if waits(&a) { self.answers[..i].iter().filter(waits).count() } else { 0 };
            format!("{{\"id\":{},\"pane\":{},\"ask\":{},\"state\":{},\"why\":{},\"before\":{before}}}", quote(&a.id), quote(&a.pane), quote(&a.ask), quote(&a.state), quote(&a.why))
        }).collect();
        let (new, f) = (self.at.join("answers.new"), self.at.join("answers.json"));
        std::fs::write(&new, format!("{{\"phantom\":{{\"does\":\"rest\",\"since\":1}},\"answers\":[{}]}}", all.join(","))).unwrap();
        std::fs::rename(new, f).unwrap();
    }
}

/// Of the letters that the board can name, those in this Base64.
fn letters(data: &str) -> String {
    ["", "yn\r"].into_iter().find(|l| b64(l) == data).expect("the board names other letters now, and this has to know them").into()
}

/// JSON as it was read.
fn written(j: &J) -> String {
    match j {
        J::Null => "null".into(),
        J::Bool(b) => b.to_string(),
        J::Int(n) => n.clone(),
        J::Num(n) => n.to_string(),
        J::Str(s) => quote(s),
        J::Arr(a) => format!("[{}]", a.iter().map(written).collect::<Vec<_>>().join(",")),
        J::Obj(o) => format!("{{{}}}", o.iter().map(|(k, v)| format!("{}:{}", quote(k), written(v))).collect::<Vec<_>>().join(",")),
    }
}

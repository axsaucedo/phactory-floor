// JSON, as much of it as floor.py writes and reads: no crate for it is on this machine for sure, and it is 80 lines.
#[derive(Clone, PartialEq)]
pub enum J {
    Null,
    Bool(bool),
    Num(f64),
    Str(String),
    Arr(Vec<J>),
    Obj(Vec<(String, J)>),
}

static NULL: J = J::Null;

impl J {
    pub fn get(&self, k: &str) -> &J {
        match self {
            J::Obj(o) => o.iter().find(|p| p.0 == k).map_or(&NULL, |p| &p.1),
            _ => &NULL,
        }
    }
    pub fn str(&self) -> &str {
        if let J::Str(s) = self { s } else { "" }
    }
    pub fn num(&self) -> Option<f64> {
        if let J::Num(n) = self { Some(*n) } else { None }
    }
    pub fn arr(&self) -> &[J] {
        if let J::Arr(a) = self { a } else { &[] }
    }
    pub fn yes(&self) -> bool {
        !matches!(self, J::Null | J::Bool(false))
    }
}

pub fn parse(s: &str) -> Option<J> {
    let b: Vec<char> = s.chars().collect();
    value(&b, &mut 0)
}

fn skip(b: &[char], i: &mut usize) {
    while b.get(*i).is_some_and(|c| c.is_whitespace() || *c == ',' || *c == ':') {
        *i += 1;
    }
}

fn value(b: &[char], i: &mut usize) -> Option<J> {
    skip(b, i);
    let c = *b.get(*i)?;
    *i += 1;
    Some(match c {
        '{' => {
            let mut o = Vec::new();
            loop {
                skip(b, i);
                if *b.get(*i)? == '}' {
                    *i += 1;
                    break J::Obj(o);
                }
                let J::Str(k) = value(b, i)? else { return None };
                o.push((k, value(b, i)?));
            }
        }
        '[' => {
            let mut a = Vec::new();
            loop {
                skip(b, i);
                if *b.get(*i)? == ']' {
                    *i += 1;
                    break J::Arr(a);
                }
                a.push(value(b, i)?);
            }
        }
        '"' => {
            let mut s = String::new();
            let hex = |at: usize| u32::from_str_radix(&b.get(at..at + 4)?.iter().collect::<String>(), 16).ok();
            loop {
                let c = *b.get(*i)?;
                *i += 1;
                match c {
                    '"' => break J::Str(s),
                    '\\' => {
                        let e = *b.get(*i)?;
                        *i += 1;
                        match e {
                            'n' => s.push('\n'),
                            't' => s.push('\t'),
                            'r' => s.push('\r'),
                            'b' => s.push('\u{8}'),
                            'f' => s.push('\u{c}'),
                            'u' => {
                                let mut n = hex(*i)?;
                                *i += 4;
                                // Two halves of one character.
                                if (0xd800..0xdc00).contains(&n) && b.get(*i) == Some(&'\\') {
                                    n = 0x10000 + ((n - 0xd800) << 10) + (hex(*i + 2)?.saturating_sub(0xdc00));
                                    *i += 6;
                                }
                                s.push(char::from_u32(n).unwrap_or('?'));
                            }
                            o => s.push(o),
                        }
                    }
                    c => s.push(c),
                }
            }
        }
        't' => {
            *i += 3;
            J::Bool(true)
        }
        'f' => {
            *i += 4;
            J::Bool(false)
        }
        'n' => {
            *i += 3;
            J::Null
        }
        _ => {
            let from = *i - 1;
            while b.get(*i).is_some_and(|c| "+-.eE0123456789".contains(*c)) {
                *i += 1;
            }
            J::Num(b[from..*i].iter().collect::<String>().parse().ok()?)
        }
    })
}

pub fn quote(s: &str) -> String {
    let mut o = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => o += "\\\"",
            '\\' => o += "\\\\",
            '\n' => o += "\\n",
            c if (c as u32) < 32 => o += &format!("\\u{:04x}", c as u32),
            c => o.push(c),
        }
    }
    o + "\""
}

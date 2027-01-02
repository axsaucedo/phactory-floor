// JSON as Python writes and reads it: the files of the cards were written by it, so the order of the fields, the form of each number and each sign stay as they are.
#[derive(Clone)]
pub enum J {
    Null,
    Bool(bool),
    /// A whole number, by its digits.
    Int(String),
    Num(f64),
    Str(String),
    Arr(Vec<J>),
    Obj(Vec<(String, J)>),
}

/// 1 and 1.0 are the same number.
impl PartialEq for J {
    fn eq(&self, o: &J) -> bool {
        match (self, o) {
            (J::Null, J::Null) => true,
            (J::Bool(a), J::Bool(b)) => a == b,
            (J::Int(a), J::Int(b)) | (J::Str(a), J::Str(b)) => a == b,
            (J::Int(_) | J::Num(_), J::Int(_) | J::Num(_)) => self.num() == o.num(),
            (J::Arr(a), J::Arr(b)) => a == b,
            (J::Obj(a), J::Obj(b)) => a == b,
            _ => false,
        }
    }
}

static NULL: J = J::Null;
/// Deeper than this nothing is read, so that a file cannot use up the stack.
const DEEP: usize = 200;

impl J {
    pub fn get(&self, k: &str) -> &J {
        self.field(k).unwrap_or(&NULL)
    }
    pub fn field(&self, k: &str) -> Option<&J> {
        if let J::Obj(o) = self { o.iter().find(|p| p.0 == k).map(|p| &p.1) } else { None }
    }
    /// A field that is there keeps its place, and a new one comes last.
    pub fn set(&mut self, k: &str, v: J) {
        if let J::Obj(o) = self {
            match o.iter_mut().find(|p| p.0 == k) {
                Some(p) => p.1 = v,
                None => o.push((k.into(), v)),
            }
        }
    }
    pub fn str(&self) -> &str {
        if let J::Str(s) = self { s } else { "" }
    }
    pub fn num(&self) -> Option<f64> {
        match self {
            J::Num(n) => Some(*n),
            J::Int(n) => n.parse().ok(),
            _ => None,
        }
    }
    pub fn arr(&self) -> &[J] {
        if let J::Arr(a) = self { a } else { &[] }
    }
    pub fn yes(&self) -> bool {
        !matches!(self, J::Null | J::Bool(false))
    }
    /// What Python takes for true: nothing that is empty or 0.
    pub fn full(&self) -> bool {
        match self {
            J::Null => false,
            J::Bool(b) => *b,
            J::Int(_) | J::Num(_) => self.num() != Some(0.0),
            J::Str(s) => !s.is_empty(),
            J::Arr(a) => !a.is_empty(),
            J::Obj(o) => !o.is_empty(),
        }
    }
    /// In one line, as json.dumps(..., ensure_ascii=False).
    pub fn line(&self) -> String {
        self.text(false, None)
    }
    /// In one line and only with signs of ASCII, as json.dumps(...).
    pub fn ascii(&self) -> String {
        self.text(true, None)
    }
    /// As a file, as json.dumps(..., ensure_ascii=False, indent=1).
    pub fn page(&self) -> String {
        self.text(false, Some(0))
    }
    fn text(&self, ascii: bool, level: Option<usize>) -> String {
        let mut o = String::new();
        self.write(&mut o, ascii, level);
        o
    }
    fn write(&self, o: &mut String, ascii: bool, level: Option<usize>) {
        let inner = level.map(|l| l + 1);
        let row = |o: &mut String, level: Option<usize>| {
            if let Some(l) = level {
                o.push('\n');
                o.extend(std::iter::repeat_n(' ', l));
            }
        };
        let between = |o: &mut String, n: usize| {
            if n > 0 {
                *o += if level.is_some() { "," } else { ", " };
            }
            row(o, inner);
        };
        match self {
            J::Null => *o += "null",
            J::Bool(b) => *o += if *b { "true" } else { "false" },
            J::Int(n) => *o += n,
            J::Num(n) => *o += &float(*n),
            J::Str(s) => sign(o, s, ascii),
            J::Arr(a) if a.is_empty() => *o += "[]",
            J::Obj(p) if p.is_empty() => *o += "{}",
            J::Arr(a) => {
                o.push('[');
                for (n, v) in a.iter().enumerate() {
                    between(o, n);
                    v.write(o, ascii, inner);
                }
                row(o, level);
                o.push(']');
            }
            J::Obj(p) => {
                o.push('{');
                for (n, (k, v)) in p.iter().enumerate() {
                    between(o, n);
                    sign(o, k, ascii);
                    *o += ": ";
                    v.write(o, ascii, inner);
                }
                row(o, level);
                o.push('}');
            }
        }
    }
}

/// A number as Python writes it: the fewest digits that give it again, always with a point or an exponent, which it has below 0.0001 and from 1e16 on.
fn float(n: f64) -> String {
    if !n.is_finite() {
        return if n.is_nan() { "NaN" } else if n > 0.0 { "Infinity" } else { "-Infinity" }.into();
    }
    if n == 0.0 || (1e-4..1e16).contains(&n.abs()) {
        let s = n.to_string();
        return if s.contains('.') { s } else { s + ".0" };
    }
    let all = format!("{n:e}");
    let (digits, exp) = all.split_once('e').unwrap_or((&all, "0"));
    let exp: i32 = exp.parse().unwrap_or(0);
    format!("{digits}e{}{:02}", if exp < 0 { '-' } else { '+' }, exp.abs())
}

fn sign(o: &mut String, s: &str, ascii: bool) {
    o.push('"');
    for c in s.chars() {
        match c {
            '"' => *o += "\\\"",
            '\\' => *o += "\\\\",
            '\n' => *o += "\\n",
            '\r' => *o += "\\r",
            '\t' => *o += "\\t",
            '\u{8}' => *o += "\\b",
            '\u{c}' => *o += "\\f",
            c if c < ' ' || ascii && c > '~' => c.encode_utf16(&mut [0; 2]).iter().for_each(|u| *o += &format!("\\u{u:04x}")),
            c => o.push(c),
        }
    }
    o.push('"');
}

pub fn quote(s: &str) -> String {
    let mut o = String::new();
    sign(&mut o, s, false);
    o
}

/// What another program said. What stands behind it does not matter, and half of a letter is a "?".
pub fn parse(s: &str) -> Option<J> {
    let mut r = Reader { s, i: 0, half: false };
    r.space();
    r.value(0).ok()
}

/// A file, as strictly as Python takes it. If it is wrong, this is the line, or 0 where no line is wrong and it still cannot be kept as it is.
pub fn whole(s: &str) -> Result<J, usize> {
    let mut r = Reader { s, i: 0, half: false };
    r.space();
    let got = r.value(0).and_then(|j| {
        r.space();
        if r.i < s.len() { Err(Some(r.i)) } else { Ok(j) }
    });
    match got {
        Ok(j) if !r.half => Ok(j),
        Err(Some(at)) => Err(1 + s.bytes().take(at).filter(|b| *b == b'\n').count()),
        _ => Err(0),
    }
}

struct Reader<'a> {
    s: &'a str,
    i: usize,
    /// There was half of a letter, as \ud83d alone, which no text can hold.
    half: bool,
}

/// Where it is wrong, or nothing if it is only too deep.
type Read<T> = Result<T, Option<usize>>;

impl Reader<'_> {
    fn at(&self) -> Option<u8> {
        self.s.as_bytes().get(self.i).copied()
    }
    fn space(&mut self) {
        while matches!(self.at(), Some(b' ' | b'\t' | b'\n' | b'\r')) {
            self.i += 1;
        }
    }
    /// Goes on if this comes next.
    fn next(&mut self, what: &str) -> bool {
        let is = self.s.as_bytes()[self.i..].starts_with(what.as_bytes());
        self.i += if is { what.len() } else { 0 };
        is
    }
    fn value(&mut self, deep: usize) -> Read<J> {
        if deep > DEEP {
            return Err(None);
        }
        if self.next("{") {
            return self.object(deep);
        }
        if self.next("[") {
            return self.list(deep);
        }
        if self.next("\"") {
            return self.string().map(J::Str);
        }
        for (word, j) in [("null", J::Null), ("true", J::Bool(true)), ("false", J::Bool(false)), ("NaN", J::Num(f64::NAN)), ("Infinity", J::Num(f64::INFINITY)), ("-Infinity", J::Num(f64::NEG_INFINITY))] {
            if self.next(word) {
                return Ok(j);
            }
        }
        self.number()
    }
    fn object(&mut self, deep: usize) -> Read<J> {
        let mut o = J::Obj(Vec::new());
        self.space();
        if self.next("}") {
            return Ok(o);
        }
        loop {
            if !self.next("\"") {
                return Err(Some(self.i));
            }
            let k = self.string()?;
            self.space();
            if !self.next(":") {
                return Err(Some(self.i));
            }
            self.space();
            let v = self.value(deep + 1)?;
            // Of several with one name the last one counts, at the place of the first.
            o.set(&k, v);
            if self.ends("}")? {
                return Ok(o);
            }
        }
    }
    fn list(&mut self, deep: usize) -> Read<J> {
        let mut a = Vec::new();
        self.space();
        if self.next("]") {
            return Ok(J::Arr(a));
        }
        loop {
            a.push(self.value(deep + 1)?);
            if self.ends("]")? {
                return Ok(J::Arr(a));
            }
        }
    }
    /// Behind a value: the end, or a comma and one more. A comma right before the end is wrong, and that is where it is.
    fn ends(&mut self, end: &str) -> Read<bool> {
        self.space();
        if self.next(end) {
            return Ok(true);
        }
        let comma = self.i;
        if !self.next(",") {
            return Err(Some(comma));
        }
        self.space();
        if self.next(end) { Err(Some(comma)) } else { Ok(false) }
    }
    /// The rest of a text, after its first quote. No line ends in it, so whatever is wrong is in the line where it begins.
    fn string(&mut self) -> Read<String> {
        let (from, mut o) = (self.i, String::new());
        loop {
            let begin = self.i;
            while self.at().is_some_and(|b| b != b'"' && b != b'\\' && b >= b' ') {
                self.i += 1;
            }
            o += &self.s[begin..self.i];
            if self.next("\"") {
                return Ok(o);
            }
            if !self.next("\\") {
                return Err(Some(from));
            }
            let e = self.at().ok_or(Some(from))?;
            if !b"\"\\/bfnrtu".contains(&e) {
                return Err(Some(from));
            }
            self.i += 1;
            o.push(match e {
                b'b' => '\u{8}',
                b'f' => '\u{c}',
                b'n' => '\n',
                b'r' => '\r',
                b't' => '\t',
                b'u' => self.letter().ok_or(Some(from))?,
                e => e as char,
            });
        }
    }
    fn hex(&mut self) -> Option<u32> {
        let h = self.s.get(self.i..self.i + 4).filter(|h| h.bytes().all(|b| b.is_ascii_hexdigit()))?;
        self.i += 4;
        u32::from_str_radix(h, 16).ok()
    }
    /// The letter behind \u. One above 0xffff is written as two halves.
    fn letter(&mut self) -> Option<char> {
        let n = self.hex()?;
        if (0xd800..0xdc00).contains(&n) {
            let behind = self.i;
            if self.next("\\u") {
                let low = self.hex()?;
                if (0xdc00..0xe000).contains(&low) {
                    return char::from_u32(0x10000 + ((n - 0xd800) << 10) + (low - 0xdc00));
                }
                self.i = behind;
            }
        }
        Some(char::from_u32(n).unwrap_or_else(|| {
            self.half = true;
            '?'
        }))
    }
    fn digits(&mut self) -> bool {
        let from = self.i;
        while self.at().is_some_and(|b| b.is_ascii_digit()) {
            self.i += 1;
        }
        self.i > from
    }
    fn number(&mut self) -> Read<J> {
        let from = self.i;
        self.next("-");
        if !self.next("0") && !self.digits() {
            return Err(Some(from));
        }
        let (mut is_whole, mut end) = (true, self.i);
        if self.next(".") && self.digits() {
            (is_whole, end) = (false, self.i);
        }
        self.i = end;
        if self.next("e") || self.next("E") {
            let _ = self.next("+") || self.next("-");
            if self.digits() {
                (is_whole, end) = (false, self.i);
            }
        }
        self.i = end;
        let text = &self.s[from..end];
        if is_whole { Ok(J::Int(if text == "-0" { "0" } else { text }.into())) } else { text.parse().map(J::Num).map_err(|_| Some(from)) }
    }
}

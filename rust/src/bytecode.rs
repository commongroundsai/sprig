//! The bytecode: what a Code object is, the one check that every Code object passes when it is made, and its
//! text. After `bytecode.sprig`.
use crate::sha256;
use crate::values::{constant, text, End, Machine, Prim, Value};
use std::cell::OnceCell;
use std::rc::Rc;

pub enum Row {
    Const(u64, Value),
    Copy(u64, u64),
    SelfCode(u64),
    Do(u64, Prim, Vec<u64>),
    Call(u64, u64, Vec<u64>),
    Jump(usize),
    Branch(u64, usize, usize),
    Return(u64),
}

pub struct Code {
    pub args: u64,
    pub registers: u64,
    pub rows: Vec<Row>,
    address: OnceCell<String>,
}

impl Code {
    /// Worked out once, when it is first asked for, after those inside it have theirs.
    pub fn address(&self) -> &str {
        self.address.get_or_init(|| sha256::address(&write(self)))
    }
}

/// r a register, v a value, p a primitive, t a line, * any more registers. "" if there is no such instruction.
fn shape(op: &str) -> &'static str {
    match op {
        "const" => "rv",
        "copy" => "rr",
        "self" | "return" => "r",
        "do" => "rp*",
        "call" => "rr*",
        "jump" => "t",
        "branch" => "rtt",
        _ => "",
    }
}

fn refuse(m: &mut Machine, why: &str) -> Option<Rc<Code>> {
    if m.ended.is_none() {
        m.ended = Some(End::Error);
        m.why = vec![text("not a Code"), text(why)];
    }
    None
}

fn later(m: &mut Machine, why: &str) -> Option<Rc<Code>> {
    m.stop(End::NotYet, why);
    None
}

fn word(v: &Value) -> Option<String> {
    match v {
        Value::Text(t) => Some(t.iter().collect()),
        _ => None,
    }
}

/// The Code object of these rows, each a list of values. `None` if the run ended.
pub fn make(m: &mut Machine, args: &Value, registers: &Value, rows: &[Vec<Value>]) -> Option<Rc<Code>> {
    let (args, registers) = match (args, registers) {
        (Value::Int(a), Value::Int(r)) if 0 <= *a && a <= r => (*a as u64, *r as u64),
        _ => return refuse(m, "arguments and registers"),
    };
    let mut built = Vec::with_capacity(rows.len());
    for row in rows {
        let Some(op) = row.first().and_then(word) else { return later(m, "an instruction with no name") };
        let kinds = shape(&op).as_bytes();
        if kinds.is_empty() {
            return later(m, "this instruction");
        }
        let more = kinds[kinds.len() - 1] == b'*';
        let fixed = if more { kinds.len() - 1 } else { kinds.len() };
        if row.len() - 1 < fixed || (fixed < row.len() - 1 && !more) {
            return refuse(m, "operands");
        }
        let (mut numbers, mut value, mut prim) = (Vec::new(), None, None);
        for (i, x) in row[1..].iter().enumerate() {
            match if i < fixed { kinds[i] } else { b'r' } {
                b'v' => {
                    if let Value::Endpoint(_) = x {
                        return later(m, "an endpoint as a constant");
                    }
                    if let Value::Float(_) = x {
                        return later(m, "a float as a constant");
                    }
                    if !constant(x) {
                        return refuse(m, "a constant that can change");
                    }
                    value = Some(x.clone());
                }
                b'p' => match word(x).and_then(|name| Prim::named(&name)) {
                    Some(p) => prim = Some(p),
                    None => return later(m, "this primitive"),
                },
                kind => {
                    let top = if kind == b't' { rows.len() as u64 } else { registers };
                    match x {
                        Value::Int(n) if 0 <= *n && (*n as u64) < top => numbers.push(*n as u64),
                        _ => return refuse(m, "a register or a line"),
                    }
                }
            }
        }
        built.push(match op.as_str() {
            "const" => Row::Const(numbers[0], value.unwrap_or(Value::None)),
            "copy" => Row::Copy(numbers[0], numbers[1]),
            "self" => Row::SelfCode(numbers[0]),
            "do" => Row::Do(numbers[0], prim.unwrap_or(Prim::Fail), numbers[1..].to_vec()),
            "call" => Row::Call(numbers[0], numbers[1], numbers[2..].to_vec()),
            "jump" => Row::Jump(numbers[0] as usize),
            "branch" => Row::Branch(numbers[0], numbers[1] as usize, numbers[2] as usize),
            _ => Row::Return(numbers[0]),
        });
    }
    match built.last() {
        Some(Row::Jump(_)) | Some(Row::Branch(..)) | Some(Row::Return(_)) => {}
        _ => return refuse(m, "it runs off the end"),
    }
    Some(Rc::new(Code { args, registers, rows: built, address: OnceCell::new() }))
}

/// The primitive `code.new`: arguments, registers, and a list of rows.
pub fn new_code(m: &mut Machine, x: &[Value]) -> Value {
    let Value::List(given) = &x[2] else { return m.stop(End::NotYet, "a list was needed") };
    let mut rows = Vec::new();
    for row in &m.store[*given] {
        match row {
            Value::List(r) => rows.push(m.store[*r].clone()),
            _ => {
                rows.clear();
                return m.stop(End::NotYet, "a list was needed");
            }
        }
    }
    match make(m, &x[0], &x[1], &rows) {
        Some(code) => Value::Code(code),
        None => Value::None,
    }
}

// --- the text of a Code object ---

/// Printable ASCII as itself, but for the quote and the backslash.
pub fn quote(text: &[char]) -> String {
    let mut out = String::from("\"");
    for &c in text {
        if (' '..='~').contains(&c) && c != '"' && c != '\\' {
            out.push(c);
        } else {
            out.push_str(&format!("\\u{{{:x}}}", c as u32));
        }
    }
    out.push('"');
    out
}

/// A constant, as it stands in the text of a Code object.
pub fn written(v: &Value) -> String {
    match v {
        Value::None => "None".to_string(),
        Value::Bool(true) => "True".to_string(),
        Value::Bool(false) => "False".to_string(),
        Value::Int(n) => format!("int {}", n),
        Value::Float(f) => format!("float {:016x}", if f.is_nan() { 0x7ff8000000000000 } else { f.to_bits() }),
        Value::Text(t) => format!("text {}", quote(t)),
        Value::Code(c) => format!("code {}", c.address()),
        Value::Endpoint(n) => format!("endpoint {}", n),
        Value::List(_) => "a list".to_string(),
        Value::Empty => "nothing".to_string(),
    }
}

/// The one text of a Code object.
pub fn write(code: &Code) -> String {
    let mut text = format!("sprig code 1\nargs {}\nregisters {}\n", code.args, code.registers);
    let registers = |rs: &[u64]| rs.iter().map(|r| format!(" r{}", r)).collect::<String>();
    for (at, row) in code.rows.iter().enumerate() {
        let line = match row {
            Row::Const(r, v) => format!("const r{} {}", r, written(v)),
            Row::Copy(r, s) => format!("copy r{} r{}", r, s),
            Row::SelfCode(r) => format!("self r{}", r),
            Row::Do(r, p, rest) => format!("do r{} {}{}", r, p.name(), registers(rest)),
            Row::Call(r, f, rest) => format!("call r{} r{}{}", r, f, registers(rest)),
            Row::Jump(t) => format!("jump {}", t),
            Row::Branch(r, t, u) => format!("branch r{} {} {}", r, t, u),
            Row::Return(r) => format!("return r{}", r),
        };
        text.push_str(&format!("{} {}\n", at, line));
    }
    text
}

pub enum Number {
    Is(i64),
    NotOne,
    Past,
}

/// A whole number in base 10 or 16, from `start` to the end of the word.
pub fn whole_number(word: &[char], start: usize, base: i64) -> Number {
    let mut at = start;
    if at < word.len() && word[at] == '-' {
        at += 1;
    }
    if word.len() <= at {
        return Number::NotOne;
    }
    let (mut value, mut past) = (0i64, false);
    while at < word.len() {
        let c = word[at];
        let d = if c.is_ascii_digit() {
            c as i64 - 48
        } else if base == 16 && ('a'..='f').contains(&c) {
            c as i64 - 87
        } else {
            return Number::NotOne;
        };
        if !past && (i64::MAX - d) / base < value {
            past = true;
        }
        if !past {
            value = value * base + d;
        }
        at += 1;
    }
    if past {
        Number::Past
    } else if word[start] == '-' {
        Number::Is(-value)
    } else {
        Number::Is(value)
    }
}

pub fn unquote(word: &[char]) -> Option<Vec<char>> {
    if word.len() < 2 || word[0] != '"' || word[word.len() - 1] != '"' {
        return None;
    }
    let mut out = Vec::new();
    let mut at = 1;
    while at < word.len() - 1 {
        if word[at] != '\\' {
            out.push(word[at]);
            at += 1;
            continue;
        }
        if word.len() - 1 < at + 3 {
            return None;
        }
        let mut end = at + 3;
        while end < word.len() - 1 && word[end] != '}' {
            end += 1;
        }
        if word[at + 1] != 'u' || word[at + 2] != '{' || end == word.len() - 1 || 9 < end - at {
            return None;
        }
        match whole_number(&word[at + 3..end], 0, 16) {
            Number::Is(n) if 0 <= n && n <= 1114111 => out.push(char::from_u32(n as u32)?),
            _ => return None,
        }
        at = end + 1;
    }
    Some(out)
}

/// The pieces between marks. After `most` pieces the rest is one.
fn split(text: &[char], mark: char, most: usize) -> Vec<&[char]> {
    let mut pieces = Vec::new();
    let mut start = 0;
    for at in 0..text.len() {
        if text[at] == mark && pieces.len() + 1 < most {
            pieces.push(&text[start..at]);
            start = at + 1;
        }
    }
    pieces.push(&text[start..]);
    pieces
}

/// r7 or 7, as a value. `Empty` if it is neither.
fn operand(word: &[char]) -> Value {
    let start = if !word.is_empty() && word[0] == 'r' { 1 } else { 0 };
    match whole_number(word, start, 10) {
        Number::Is(n) => Value::Int(n),
        _ => Value::Empty,
    }
}

fn starts(text: &[char], prefix: &str) -> bool {
    let prefix: Vec<char> = prefix.chars().collect();
    prefix.len() <= text.len() && text[..prefix.len()] == prefix[..]
}

fn is(text: &[char], word: &str) -> bool {
    text.iter().copied().eq(word.chars())
}

/// One Code object from its text. `known` are those it may name by their addresses. `None` if the run ended.
///
/// What cannot be read is an error. But an instruction or a kind of constant that this version does not know is
/// not yet, whatever stands after it: a later version may have it, and an error has to stay an error.
pub fn read(m: &mut Machine, source: &str, known: &[Rc<Code>]) -> Option<Rc<Code>> {
    let all: Vec<char> = source.chars().collect();
    if all.is_empty() || all[all.len() - 1] != '\n' {
        return refuse(m, "it cannot be read");
    }
    let lines = split(&all[..all.len() - 1], '\n', usize::MAX);
    if lines.len() < 3 {
        return refuse(m, "it cannot be read");
    }
    if !is(lines[0], "sprig code 1") {
        return later(m, "this kind of file");
    }
    let args = whole_number(lines[1], 5, 10);
    let registers = whole_number(lines[2], 10, 10);
    let mut rows = Vec::new();
    for line in &lines[3..] {
        let mut parts = split(line, ' ', 2);
        if parts.len() < 2 {
            parts.push(&[]);
        }
        let mut words = split(parts[1], ' ', usize::MAX);
        let op: String = words[0].iter().collect();
        if shape(&op).is_empty() {
            return later(m, "this instruction");
        }
        if op == "const" {
            words = split(parts[1], ' ', 3);
            if words.len() < 3 {
                return refuse(m, "it cannot be read");
            }
            let mut value = split(words[2], ' ', 2);
            if value.len() == 1 {
                value.push(&[]);
            }
            let kind: String = value[0].iter().collect();
            let found = match kind.as_str() {
                "None" => Value::None,
                "True" => Value::Bool(true),
                "False" => Value::Bool(false),
                "int" => match whole_number(value[1], 0, 10) {
                    Number::Past => return later(m, "an integer past 64 bits"),
                    Number::Is(n) => Value::Int(n),
                    Number::NotOne => Value::Empty,
                },
                "text" => match unquote(value[1]) {
                    Some(t) => Value::Text(Rc::new(t)),
                    None => Value::Empty,
                },
                "code" => {
                    let wanted: String = value[1].iter().collect();
                    match known.iter().find(|c| c.address() == wanted) {
                        Some(c) => Value::Code(c.clone()),
                        None => Value::Empty,
                    }
                }
                _ => return later(m, "this kind of constant"),
            };
            let to = operand(words[1]);
            if matches!(found, Value::Empty) || matches!(to, Value::Empty) {
                return refuse(m, "it cannot be read");
            }
            rows.push(vec![text("const"), to, found]);
        } else {
            if op == "do" && 2 < words.len() && Prim::named(&words[2].iter().collect::<String>()).is_none() {
                return later(m, "this primitive");
            }
            let mut row = vec![text(&op)];
            for (i, word) in words.iter().enumerate().skip(1) {
                if i == 2 && op == "do" {
                    row.push(Value::Text(Rc::new(word.to_vec())));
                } else {
                    let found = operand(word);
                    if matches!(found, Value::Empty) {
                        return refuse(m, "it cannot be read");
                    }
                    row.push(found);
                }
            }
            rows.push(row);
        }
    }
    let (args, registers) = match (args, registers) {
        _ if !starts(lines[1], "args ") || !starts(lines[2], "registers ") => return refuse(m, "it cannot be read"),
        (Number::NotOne, _) | (_, Number::NotOne) => return refuse(m, "it cannot be read"),
        (Number::Past, _) | (_, Number::Past) => return later(m, "more registers than a number can count"),
        (Number::Is(a), Number::Is(r)) => (a, r),
    };
    let code = make(m, &Value::Int(args), &Value::Int(registers), &rows)?;
    if write(&code) != source {
        return refuse(m, "it is not written in the one way");
    }
    Some(code)
}

/// A Code object with every Code object it uses, each once, the used before the user.
pub fn write_bundle(code: &Rc<Code>) -> String {
    fn gather(code: &Rc<Code>, seen: &mut Vec<String>, texts: &mut Vec<String>) {
        if seen.iter().any(|a| a == code.address()) {
            return;
        }
        for row in &code.rows {
            if let Row::Const(_, Value::Code(inside)) = row {
                gather(inside, seen, texts);
            }
        }
        if !seen.iter().any(|a| a == code.address()) {
            seen.push(code.address().to_string());
            texts.push(write(code));
        }
    }
    let (mut seen, mut texts) = (Vec::new(), Vec::new());
    gather(code, &mut seen, &mut texts);
    texts.join("\n")
}

/// A file of several Code objects, each after the ones it uses, with a blank line between. The last is the program.
pub fn read_bundle(m: &mut Machine, source: &str) -> Option<Rc<Code>> {
    let mut known: Vec<Rc<Code>> = Vec::new();
    for part in source.split("\n\n") {
        let one = format!("{}\n", part.strip_suffix('\n').unwrap_or(part));
        let code = read(m, &one, &known)?;
        known.push(code);
    }
    known.pop()
}

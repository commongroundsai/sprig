//! What stays outside the three parts, for a command or a page: the compiler, which is a Code object that ships
//! here as text; what is given on a command line; and how a value and a message are shown.
use crate::bytecode::{quote, read_bundle, Code};
use crate::execution::run;
use crate::values::{text, End, Machine, Value, CONFIG};
use std::rc::Rc;

/// Sprig's compiler, compiled by itself.
pub const COMPILER: &str = include_str!("../../python/src/sprigrun/compiler.code");

fn plainly(v: &Value) -> String {
    match v {
        Value::None => "None".to_string(),
        Value::Bool(true) => "True".to_string(),
        Value::Bool(false) => "False".to_string(),
        Value::Int(n) => n.to_string(),
        Value::Text(t) => t.iter().collect(),
        Value::Code(c) => format!("code {}", c.address()),
        _ => String::new(),
    }
}

fn why(m: &Machine) -> String {
    m.why.iter().map(plainly).collect::<Vec<String>>().join(" ")
}

/// A value as a result: a text in quotes, so that it cannot be taken for anything else.
pub fn show(v: &Value) -> String {
    match v {
        Value::Text(t) => quote(t),
        other => plainly(other),
    }
}

/// A message as it is printed. Invisible characters are written as escapes, since the program may be a stranger's.
pub fn visible(message: &str) -> String {
    let mut out = String::new();
    for c in message.chars() {
        let n = c as u32;
        let hidden = n < 32 && c != '\t' && c != '\n' || 126 < n && n < 160 || [173, 1564, 8206, 8207, 65279].contains(&n) || 8231 < n && n < 8239 || 8293 < n && n < 8298;
        if hidden {
            out.push_str(&format!("\\u{{{:x}}}", n));
        } else {
            out.push(c);
        }
    }
    out
}

/// The Code object of the last function in a source, or of a single expression.
pub fn compile(source: &str, single: bool) -> Result<Rc<Code>, String> {
    let mut quiet = |_: usize, _: &Value| {};
    let compiler = {
        let mut m = Machine::new(0, 0, CONFIG, &mut quiet);
        read_bundle(&mut m, COMPILER).ok_or("the compiler that ships here cannot be read")?
    };
    let m = run(compiler, vec![text(source), Value::Bool(single)], CONFIG, 1_000_000_000, 100_000_000, &mut quiet);
    match (m.ended, &m.value) {
        (Some(End::Value), Value::Code(code)) => Ok(code.clone()),
        (Some(End::Error), _) if m.said && matches!(m.why.last(), Some(Value::Int(_))) => {
            let Some(Value::Int(at)) = m.why.last() else { return Err(String::new()) };
            let before: Vec<char> = source.chars().take(*at as usize).collect();
            let line = before.iter().filter(|c| **c == '\n').count() + 1;
            let column = before.iter().rev().take_while(|c| **c != '\n').count() + 1;
            let words: Vec<String> = m.why[..m.why.len() - 1].iter().map(plainly).collect();
            Err(format!("not Sprig yet: {} (line {}, column {})", words.join(" "), line, column))
        }
        (kind, _) => Err(format!("not Sprig yet: {}: {}", kind.map(End::name).unwrap_or(""), why(&m))),
    }
}

/// A Code object from either of its two forms: Sprig source, or the text of a Code object.
pub fn load(source: &str) -> Result<Rc<Code>, String> {
    if !source.starts_with("sprig code 1\n") {
        return compile(source, false);
    }
    let mut quiet = |_: usize, _: &Value| {};
    let mut m = Machine::new(0, 0, CONFIG, &mut quiet);
    match read_bundle(&mut m, source) {
        Some(code) => Ok(code),
        None => Err(format!("the program stopped: {}: {}", m.ended.map(End::name).unwrap_or(""), why(&m))),
    }
}

/// A word from a command line: a decimal integer is an integer, and the rest is text.
fn given(word: &str) -> Result<Value, String> {
    let digits = word.strip_prefix('-').unwrap_or(word);
    let whole = !digits.is_empty() && digits.bytes().all(|b| b.is_ascii_digit()) && (digits == "0" || !digits.starts_with('0'));
    if !whole {
        return Ok(text(word));
    }
    match word.parse::<i64>() {
        Ok(n) if n != i64::MIN => Ok(Value::Int(n)),
        _ => Err("the program stopped: not yet: an integer past 64 bits".to_string()),
    }
}

/// Run a program on what a command line gives it, after `print` if it takes one more. Its value is shown, unless
/// it is None.
pub fn run_program(code: Rc<Code>, words: &[String], fuel: i128, space: i128, print: &mut dyn FnMut(&str)) -> Result<Option<String>, String> {
    let mut arguments = Vec::new();
    for word in words {
        arguments.push(given(word)?);
    }
    if code.args == arguments.len() as u64 + 1 {
        arguments.insert(0, Value::Endpoint(0));
    }
    let mut out = |_: usize, value: &Value| print(&format!("{}\n", visible(&plainly(value))));
    let m = run(code, arguments, CONFIG, fuel, space, &mut out);
    match (m.ended, &m.value) {
        (Some(End::Value), Value::None) => Ok(None),
        (Some(End::Value), value) => Ok(Some(show(value))),
        (kind, _) => {
            let said = why(&m);
            Err(format!("the program stopped: {}{}{}", kind.map(End::name).unwrap_or(""), if said.is_empty() { "" } else { ": " }, said))
        }
    }
}

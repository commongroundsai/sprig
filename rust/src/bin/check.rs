//! Reads cases from a file and says how each one ends, a line for each. `tests/compare.py` writes the cases and
//! holds the lines against what the definition says.
//!
//!     codes <bytes>            the Code objects that the next cases may name, as a bundle
//!     run <fuel> <space> <n>   then n lines, an argument on each, and: program <address>
//!     read <bytes>             a text that may or may not be a Code object
use sprig_runtime::bytecode::{read, unquote, whole_number, written, Code, Number};
use sprig_runtime::execution::run;
use sprig_runtime::values::{End, Machine, Value, CONFIG};
use std::rc::Rc;

fn why(m: &Machine) -> String {
    let words: Vec<String> = m
        .why
        .iter()
        .map(|w| match w {
            Value::Text(t) if !m.said => t.iter().collect(),
            other => written(other),
        })
        .collect();
    format!("{}{}", if m.said { "fail " } else { "" }, words.join(" "))
}

fn argument(line: &str, known: &[Rc<Code>]) -> Value {
    let (kind, rest) = line.split_once(' ').unwrap_or((line, ""));
    let word: Vec<char> = rest.chars().collect();
    match kind {
        "None" => Value::None,
        "True" => Value::Bool(true),
        "False" => Value::Bool(false),
        "int" => match whole_number(&word, 0, 10) {
            Number::Is(n) => Value::Int(n),
            _ => panic!("an argument that is not a number: {}", line),
        },
        "float" => Value::Float(f64::from_bits(u64::from_str_radix(rest, 16).expect("the bits of a float"))),
        "text" => Value::Text(Rc::new(unquote(&word).expect("a text"))),
        "endpoint" => Value::Endpoint(rest.parse().expect("a number")),
        _ => Value::Code(known.iter().find(|c| c.address() == rest).expect("a known Code object").clone()),
    }
}

fn main() {
    let path = std::env::args().nth(1).expect("a file of cases");
    let data = std::fs::read(path).expect("a file that can be read");
    let mut at = 0;
    let line = |at: &mut usize| -> Option<String> {
        if *at >= data.len() {
            return None;
        }
        let end = data[*at..].iter().position(|b| *b == b'\n').map(|n| *at + n).unwrap_or(data.len());
        let found = String::from_utf8(data[*at..end].to_vec()).expect("text");
        *at = end + 1;
        Some(found)
    };
    let mut known: Vec<Rc<Code>> = Vec::new();
    let mut quiet = |_: usize, _: &Value| {};
    let mut out = String::new();
    while let Some(head) = line(&mut at) {
        let words: Vec<&str> = head.split(' ').collect();
        match words[0] {
            "codes" | "read" => {
                let size: usize = words[1].parse().expect("a size");
                let text = std::str::from_utf8(&data[at..at + size]).expect("text").to_string();
                at += size + 1;
                let mut m = Machine::new(0, 0, CONFIG, &mut quiet);
                if words[0] == "codes" {
                    known.clear();
                    for part in text.split("\n\n").filter(|p| !p.is_empty()) {
                        let one = format!("{}\n", part.strip_suffix('\n').unwrap_or(part));
                        known.push(read(&mut m, &one, &known).expect("a bundle that can be read"));
                    }
                } else {
                    match read(&mut m, &text, &known) {
                        Some(code) => out.push_str(&format!("value\t{}\n", code.address())),
                        None => out.push_str(&format!("{}\t{}\n", m.ended.unwrap_or(End::Error).name(), why(&m))),
                    }
                }
            }
            "run" => {
                let (fuel, space): (i128, i128) = (words[1].parse().expect("fuel"), words[2].parse().expect("space"));
                let count: usize = words[3].parse().expect("a count");
                let arguments: Vec<Value> = (0..count).map(|_| argument(&line(&mut at).expect("an argument"), &known)).collect();
                let program = line(&mut at).expect("a program");
                let address = program.strip_prefix("program ").expect("program");
                let code = known.iter().find(|c| c.address() == address).expect("a known program").clone();
                let mut sent: Vec<String> = Vec::new();
                let mut hear = |way: usize, value: &Value| sent.push(format!("{}:{}", way, written(value)));
                let m = run(code, arguments, CONFIG, fuel, space, &mut hear);
                let kind = m.ended.unwrap_or(End::Error);
                let value = if kind == End::Value { written(&m.value) } else { String::new() };
                let (spent, left, said) = (fuel - m.fuel, m.space, why(&m));
                drop(m);
                out.push_str(&format!("{}\t{}\t{}\t{}\t{}\t{}\n", kind.name(), value, spent, left, sent.join("|"), said));
            }
            other => panic!("not a case: {}", other),
        }
    }
    print!("{}", out);
}

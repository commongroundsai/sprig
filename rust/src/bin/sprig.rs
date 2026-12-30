//! `sprig FILE [arguments]` runs a program: Sprig source, or the text of a Code object.
//! `sprig --compile FILE` writes its Code objects, and `sprig -e EXPRESSION` works out one expression.
use sprig_runtime::bytecode::write_bundle;
use sprig_runtime::host::{compile, load, run_program};
use std::io::Write;

fn main() {
    let mut words: Vec<String> = std::env::args().skip(1).collect();
    let (mut fuel, mut space) = (100_000_000i128, 10_000_000i128);
    while words.len() >= 2 && (words[0] == "--fuel" || words[0] == "--space") {
        let amount: i128 = words[1].parse().unwrap_or(0);
        if words[0] == "--fuel" { fuel = amount } else { space = amount }
        words.drain(..2);
    }
    let Some(first) = words.first().cloned() else {
        eprintln!("usage: sprig [--fuel N] [--space N] FILE [arguments]\n       sprig --compile FILE\n       sprig -e EXPRESSION");
        std::process::exit(2);
    };
    if first == "-e" || first == "--eval" {
        if words.len() != 2 {
            eprintln!("sprig: -e takes one expression, in quotes");
            std::process::exit(2);
        }
    } else if (first == "eval" || first == "compile") && words.len() >= 2 && !std::path::Path::new(&first).exists() {
        // These were commands in 0.1.0a1.
        eprintln!("sprig: the word {} has become {}", first, if first == "eval" { "-e" } else { "--compile" });
        std::process::exit(2);
    }
    let file = |path: &str| std::fs::read_to_string(path).map_err(|_| "file or connection operation failed (output files must be new)".to_string());
    let stdout = std::io::stdout();
    let mut print = |message: &str| {
        let _ = stdout.lock().write_all(message.as_bytes());
    };
    let done = match (first.as_str(), words.len()) {
        ("--compile", 2) => file(&words[1]).and_then(|source| load(&source)).map(|code| Some(write_bundle(&code).trim_end_matches('\n').to_string())),
        ("-e", 2) | ("--eval", 2) => compile(&words[1], true).and_then(|code| run_program(code, &[], fuel, space, &mut print)),
        _ => file(&first).and_then(|source| load(&source)).and_then(|code| run_program(code, &words[1..], fuel, space, &mut print)),
    };
    match done {
        Ok(Some(value)) => println!("{}", value),
        Ok(None) => {}
        Err(message) => {
            eprintln!("sprig: {}", message);
            std::process::exit(1);
        }
    }
}

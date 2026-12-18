//! The doorway for a page: a request goes in as text, and what a terminal would show comes out as text.
//!
//! A request is lines: `run`, `eval` or `compile`; the fuel; the space; how many arguments; an argument on each of
//! that many lines; and then the source, which is everything after. The answer is `ok` or `error` on its first
//! line, and then what was printed, with the value or the reason last.
//!
//! As WebAssembly this asks nothing of its host: no imports. The host writes the request into memory that
//! `sprig_alloc` gave it, calls `sprig_answer`, and reads four bytes of length and then the answer.
use crate::bytecode::write_bundle;
use crate::host::{compile, load, run_program};

pub fn answer(request: &str) -> String {
    let mut lines = request.splitn(5, '\n');
    let kind = lines.next().unwrap_or("");
    let fuel: i128 = lines.next().and_then(|n| n.parse().ok()).unwrap_or(0);
    let space: i128 = lines.next().and_then(|n| n.parse().ok()).unwrap_or(0);
    let count: usize = lines.next().and_then(|n| n.parse().ok()).unwrap_or(0);
    let mut rest = lines.next().unwrap_or("");
    let mut words = Vec::new();
    for _ in 0..count {
        let (word, after) = rest.split_once('\n').unwrap_or((rest, ""));
        words.push(word.to_string());
        rest = after;
    }
    let mut printed = String::new();
    let mut print = |message: &str| printed.push_str(message);
    let done = match kind {
        "compile" => load(rest).map(|code| Some(write_bundle(&code).trim_end_matches('\n').to_string())),
        "eval" => compile(rest, true).and_then(|code| run_program(code, &[], fuel, space, &mut print)),
        "run" => load(rest).and_then(|code| run_program(code, &words, fuel, space, &mut print)),
        _ => Err("a request begins with run, eval or compile".to_string()),
    };
    match done {
        Ok(Some(value)) => format!("ok\n{}{}\n", printed, value),
        Ok(None) => format!("ok\n{}", printed),
        Err(message) => format!("error\n{}sprig: {}\n", printed, message),
    }
}

#[no_mangle]
pub extern "C" fn sprig_alloc(size: usize) -> *mut u8 {
    let mut room = Vec::<u8>::with_capacity(size.max(1));
    let at = room.as_mut_ptr();
    std::mem::forget(room);
    at
}

/// # Safety
/// `at` and `size` must be what `sprig_alloc` was asked for and gave, or what `sprig_answer` gave, and not freed before.
#[no_mangle]
pub unsafe extern "C" fn sprig_free(at: *mut u8, size: usize) {
    drop(Vec::from_raw_parts(at, 0, size.max(1)));
}

/// The answer to the request in these bytes: four bytes that say how long it is, the smallest first, and then the
/// answer. To be freed with its whole length, the four bytes included.
///
/// # Safety
/// `at` must point to `size` bytes that can be read.
#[no_mangle]
pub unsafe extern "C" fn sprig_answer(at: *const u8, size: usize) -> *mut u8 {
    let request = String::from_utf8_lossy(std::slice::from_raw_parts(at, size)).into_owned();
    let text = answer(&request);
    let mut out = Vec::with_capacity(4 + text.len());
    out.extend_from_slice(&(text.len() as u32).to_le_bytes());
    out.extend_from_slice(text.as_bytes());
    out.shrink_to_fit();
    let place = out.as_mut_ptr();
    std::mem::forget(out);
    place
}

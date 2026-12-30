//! Reads the bits of floats, one in hexadecimal on each line, and writes each float as a result is shown.
use std::io::Read;
fn main() {
    let mut all = String::new();
    std::io::stdin().read_to_string(&mut all).expect("lines");
    let mut out = String::new();
    for line in all.lines() {
        out.push_str(&sprig_runtime::host::float(f64::from_bits(u64::from_str_radix(line, 16).expect("bits"))));
        out.push('\n');
    }
    print!("{}", out);
}

//! The seed of Sprig, in Rust.
//!
//! What a Code object is and does is defined in Sprig, in `values.sprig`, `bytecode.sprig` and
//! `execution.sprig`. The three modules here follow those three files part for part: the same checks in the
//! same order, and the same prices at the same moments. Where the two differ, this one is wrong.
pub mod bytecode;
pub mod execution;
pub mod host;
pub mod page;
pub mod sha256;
pub mod values;

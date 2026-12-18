# The Rust runtime

A second runtime for the seed of Sprig. The first is the definition itself, written in Sprig and run by Python
([`values.sprig`, `bytecode.sprig`, `execution.sprig`](../python/src/sprigrun/)). This one follows those three files part
for part, in [`values.rs`](src/values.rs), [`bytecode.rs`](src/bytecode.rs) and [`execution.rs`](src/execution.rs): the
same checks in the same order, and the same prices at the same moments. It has no dependencies.

It has no compiler of its own and needs none: Sprig's compiler is a Code object, and this runs it.

```sh
cargo build --release
python tests/compare.py 1 20000
```

`compare.py` makes random Code objects, programs and damaged texts, and holds this runtime against the definition on how
each run ends, what it gives and sends, **the fuel it spent and the space it had left**, and the reason it gives. The last
case is the compiler compiling itself, which takes about a third of a second here and five seconds in the definition.

Where the two differ, this one is wrong.

Not here yet: a command to run a program, and WebAssembly.

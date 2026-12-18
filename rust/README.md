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

## The command

```sh
target/release/sprig ../python/examples/hello.sprig you
target/release/sprig eval "2 * (3 + 4)"
target/release/sprig compile ../python/examples/hello.sprig
```

`tests/command.py` runs the same commands through `sprigrun` in Python, and the output has to be the same, to the wording of
every refusal. The compiler is inside the program, as the text of its Code objects.

## WebAssembly

```sh
cargo build --release --target wasm32-unknown-unknown --lib
python tests/page.py
```

About 180 KB, with the compiler inside, and no imports: it asks nothing of its host. A request goes in as text and what a
terminal would show comes out as text ([`page.rs`](src/page.rs)). `tests/page.py` has Node run it and holds its answers
against `sprigrun`.

The page that uses it is in [`../web`](../web).

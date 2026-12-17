# Sprig

Sprig is a small language with Python's syntax, made to be a safe place to run code from people and models you have not met. This repository is the part of it we are ready to stand behind, and it grows as more becomes ready.

Today that is **the seed**: a small runtime, and a compiler for a small part of Sprig, written in that same part of Sprig. It compiles itself.

```python
def hello(print, name):
    print("hello")
    print(name)
```

```sh
python3 -m venv .venv
.venv/bin/python -m pip install ./python
.venv/bin/sprigrun python/examples/hello.sprig you
.venv/bin/sprigrun eval "2 * (3 + 4)"
.venv/bin/sprigrun --fuzz python/examples/claims.sprig
```

A program can reach outside only through what it is given. `hello` is given a way to print, and has no other.

## What ran still runs

Until 6 February 2027 this is an alpha, and anything may change. From then on, a compiled program goes on doing exactly what it does, every released compiler is kept, and a program that Sprig refuses today may work later. [The promise](spec/seed.md#the-promise) says it in full.

## What is here

| | |
| --- | --- |
| [spec/seed.md](spec/seed.md) | the language and its promise, in a few pages |
| [compiler.sprig](python/src/sprigrun/compiler.sprig) | Sprig's compiler, in Sprig. It is also Python, and means the same there |
| [runtime.py](python/src/sprigrun/runtime.py) | reads, checks and runs a Code object |
| [spec/lean](spec/lean/Seed.lean) | what a Code object does, defined in Lean |
| [python/](python/) | `sprigrun`, the command-line tool, which also fetches programs by hash |

The full language, with isolated domains that send each other messages, is being built elsewhere and will arrive here in pieces.

## Neighbours, and when to use them

Sprig is for programs that stay: that are shared by hash, go on meaning the same, and can have things proved about them. It is young and small. For other needs, these are better today.

| If you want | Look at |
| --- | --- |
| to run Python that a model has just written, safely and at once | [Monty](https://github.com/pydantic/monty): much more of Python, in a sandbox written in Rust. It can also pause a program and resume it elsewhere |
| all of Python, or packages such as NumPy, behind a wall | a container, [Pyodide](https://pyodide.org/), or CPython on [Wasmtime](https://wasmtime.dev/). Monty's [comparison](https://github.com/pydantic/monty/blob/main/docs/alternatives.md) goes into these |
| a small, deterministic language for configuration, with Python's syntax | [Starlark](https://github.com/bazelbuild/starlark), in use for years and implemented in Java, Go and Rust |
| to find inputs that break your Python | [Hypothesis](https://hypothesis.readthedocs.io/) and [CrossHair](https://crosshair.readthedocs.io/) |

We have learned from them. That an error may become a value later is also Starlark's reason for having no exceptions. That the first assertions of a function say what it needs is how CrossHair reads them. Naming code by its hash, and built-in operations by name, is how [Unison](https://www.unison-lang.org/) does it.

## License

[MIT](LICENSE-MIT) or [Apache 2.0](LICENSE-APACHE), at your option.

Sprig is a project of [Common Grounds AI](https://commongrounds.ai/).

# Sprig

Sprig is a small language with Python's syntax, made to be a safe place to run code from people and models you have not met. This repository is the part of it we are ready to stand behind, and it grows as more becomes ready.

Today that is **the seed**: a small runtime, and a compiler for a small part of Sprig, written in that same part of Sprig. It compiles itself.

```python
def hello(print, name):
    print("hello")
    print(name)
```

```sh
python3 -m pip install sprigrun
sprigrun -e "2 * (3 + 4)"
```

That installs the released alpha from [PyPI](https://pypi.org/project/sprigrun/) and prints `14`. To run what is in this repository instead:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install ./python
.venv/bin/sprigrun python/examples/hello.sprig you
.venv/bin/sprigrun --fuzz python/examples/claims.sprig
```

The last of these tries every function in the file on many inputs. One claim in that file is false on purpose, so it ends with a line that begins `FAILS`.

A program can reach outside only through what it is given. `hello` is given a way to print, and has no other.

## What ran still runs

Until 6 February 2027 this is an alpha, and anything may change. From then on, a compiled program goes on doing exactly what it does, every released compiler is kept, and a program that Sprig refuses today may work later. [The promise](spec/seed.md#the-promise) says it in full.

## What is here

| | |
| --- | --- |
| [spec/seed.md](spec/seed.md) | the language and its promise, in a few pages |
| [compiler.sprig](python/src/sprigrun/compiler.sprig) | Sprig's compiler, in Sprig. It is also Python, and means the same there |
| [values.sprig](python/src/sprigrun/values.sprig), [bytecode.sprig](python/src/sprigrun/bytecode.sprig), [execution.sprig](python/src/sprigrun/execution.sprig) | the runtime, in Sprig: what a value is, what a Code object is, and how one runs |
| [runtime.py](python/src/sprigrun/runtime.py) | has Python run those three, and passes values in and out |
| [sha256.sprig](python/src/sprigrun/sha256.sprig) | what the address of a Code object means, in arithmetic. Python's own SHA-256 is used for speed |
| [spec/lean](spec/lean/Seed.lean) | what a Code object does, defined in Lean |
| [python/](python/) | `sprigrun`, the command-line tool, which also fetches programs by hash |

The full language, with isolated domains that send each other messages, is being built elsewhere and will arrive here in pieces.

## License

[MIT](LICENSE-MIT) or [Apache 2.0](LICENSE-APACHE), at your option.

Sprig is a project of [Common Grounds AI](https://commongrounds.ai/).

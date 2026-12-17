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
.venv/bin/sprigrun run python/examples/hello.sprig you
.venv/bin/sprigrun eval "2 * (3 + 4)"
```

A program can reach outside only through what it is given. `hello` is given a way to print, and has no other.

## What ran still runs

Once 0.1.0 is released, if it gives a program a value, every later version gives it the same one, after sending the same messages. A program it refuses may work later. That is how the language can grow without breaking anyone.

## What is here

| | |
| --- | --- |
| [spec/seed.md](spec/seed.md) | the language and its promise, in a few pages |
| [compiler.sprig](python/src/sprigrun/compiler.sprig) | Sprig's compiler, in Sprig. It is also Python, and means the same there |
| [runtime.py](python/src/sprigrun/runtime.py) | reads, checks and runs a Code |
| [spec/lean](spec/lean/Seed.lean) | what a Code does, defined in Lean |
| [python/](python/) | `sprigrun`, the command-line tool, which also fetches programs by hash |

The full language, with isolated domains that send each other messages, is being built elsewhere and will arrive here in pieces.

## License

[MIT](LICENSE-MIT) or [Apache 2.0](LICENSE-APACHE), at your option.

Sprig is a project of [Common Grounds AI](https://commongrounds.ai/).

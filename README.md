# Sprig

Sprig is a small language with Python's syntax, made to be a safe place to run code from people and models you have not met. This repository is the part of it we are ready to stand behind, and it grows as more becomes ready.

Today that is **Sprig 0.1**: one expression, worked out to one value.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install ./python
.venv/bin/sprigrun eval '"room for " + "another fern" if 1 + 2 == 3 else "winter"'
```

## What ran still runs

Once 0.1.0 is released, if it gives a program a result, every later version gives it the same one. A program it refuses may work later. That is how the language can grow without breaking anyone.

## What is here

| | |
| --- | --- |
| [spec/](spec/) | the language: [in words](spec/0.1.md), as a [Lean definition](spec/lean/Sprig01.lean), and as a [list of programs with results](spec/0.1-cases.json) |
| [python/](python/) | `sprigrun`, a command-line tool that runs it and fetches programs by hash |

The full language, with functions, modules and isolated domains that send each other messages, is being built elsewhere and will arrive here in pieces.

## License

[MIT](LICENSE-MIT) or [Apache 2.0](LICENSE-APACHE), at your option.

Sprig is a project of [Common Grounds AI](https://commongrounds.ai/).

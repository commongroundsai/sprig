# What Sprig is, and what it promises

| File | |
| --- | --- |
| [seed.md](seed.md) | the language, the form of a Code, and the promise, in words |
| [cases.json](cases.json) | programs and what they do; `promised` only ever grows |
| [lean/Seed.lean](lean/Seed.lean) | what a Code does, as a Lean definition, with the promise as a statement |

To compare the definition with the Python runtime on many random Codes, with [elan](https://github.com/leanprover/elan) installed:

```sh
python3 ../python/tests/make_cases.py 1 20000 runs.json
cd lean && lake build && lake exe check ../runs.json
```

What is not proved: that the Python runtime is the Lean definition. They are compared.

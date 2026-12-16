# The definition of Sprig 0.1

| File | |
| --- | --- |
| [0.1.md](0.1.md) | the language and its promise, in words |
| [0.1-cases.json](0.1-cases.json) | programs and results; `promised` only ever grows |
| [lean/Sprig01.lean](lean/Sprig01.lean) | the same as a Lean definition: `run`, the promise `Keeps`, and a proof that every result is within the limits |

To run the cases against the Lean definition, with [elan](https://github.com/leanprover/elan) installed:

```sh
cd lean && lake build && lake exe check ../0.1-cases.json
```

What is not proved: that the Python implementation is the Lean definition. They are compared on the cases.

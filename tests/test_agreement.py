"""Where Sprig 0.1 gives a result, the host Python gives the same one, and without a warning.

Python evaluates only text made here. It is the comparison, never the implementation.
"""
import ast
import random
import unittest
import warnings

from sprigrun import SprigError
from sprigrun.language import evaluate, show

PIECES = ["0", "1", "2", "7", "63", "9223372036854775807", "007", "1_0", "0x1", "1.5", "'a'", '"b"', "''", "'\\n'", "'\\x41'", "'\\u00e9'", "'\\d'", "'\\0'",
          "'\\777'", "'\\''", "'\\'\"'", '"it\'s"', "'é'", "True", "False", "None", "and", "or", "not", "if", "else", "is", "in", "lambda", "x", "r", "b", "f",
          "+", "-", "*", "//", "%", "/", "**", "==", "!=", "<", "<=", ">", ">=", "=", "<<", "->", "(", ")", "(", ")", ",", ":", "#c\n", "\n", "\r\n", "\t", " ", " ", " ", "\\"]


def expression(rng, depth, kind=None):
    """Mostly well-typed, so that most of them finish; now and then not."""
    kind = kind or rng.choice("iisb")
    if rng.random() < 0.02:
        kind = rng.choice("isbn")
    if depth == 0 or rng.random() < 0.15 or kind == "n":
        return rng.choice({"i": ["0", "1", "2", "3", "-5", "-7", "12", "4611686018427387904"], "s": ["'a'", "'bc'", "''", "'é'", "'\\''"],
                           "b": ["True", "False"], "n": ["None"]}[kind])
    def sub(k=None):
        text = expression(rng, depth - 1, k)
        return f"({text})" if rng.random() < 0.6 else text
    if rng.random() < 0.15:
        return f"{sub(kind)} if {sub()} else {sub(kind)}"
    if rng.random() < 0.15:
        return f"{sub(kind)} {rng.choice(['and', 'or'])} {sub(kind)}"
    if kind == "i":
        return rng.choice([f"{sub('i')} {rng.choice(['+', '-', '*', '//', '%'])} {sub('i')}", f"-{sub('i')}"])
    if kind == "s":
        return rng.choice([f"{sub('s')} + {sub('s')}", f"{sub('s')} * {rng.choice('0123')}", f"2 * {sub('s')}"])
    k, order = rng.choice("is"), ["<", "<=", ">", ">=", "==", "!="]
    return rng.choice([f"{sub(k)} {rng.choice(order)} {sub(k)}", f"{sub(k)} {rng.choice(order)} {sub(k)} {rng.choice(order)} {sub(k)}", f"not {sub()}", f"{sub()} == {sub()}"])


class AgreementTests(unittest.TestCase):
    def agree(self, source):
        try:
            result = evaluate(source)
        except SprigError:
            return 0
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            # In parentheses, because Python minds how the line is indented and Sprig 0.1 does not.
            expected = eval("(" + source + "\n)", {"__builtins__": {}})
            try:
                statements = len(ast.parse(source).body)
            except SyntaxError:
                statements = 1
        self.assertEqual(statements, 1, source)         # never one expression here and two lines there
        self.assertEqual((type(result), result), (type(expected), expected), source)
        shown = show(result)
        self.assertEqual((type(evaluate(shown)), evaluate(shown)), (type(result), result), source)
        return 1

    def test_expressions(self):
        rng = random.Random(1)
        finished = sum(self.agree(expression(rng, 4)) for _ in range(6000))
        self.assertGreater(finished, 4000)

    def test_line_breaks(self):
        rng = random.Random(3)
        finished = 0
        for _ in range(6000):
            parts = expression(rng, 3).split(" ")
            at = rng.randrange(len(parts))
            finished += self.agree(" ".join(parts[:at]) + rng.choice(["\n", "\r\n", " # c\n"]) + " ".join(parts[at:]))
        self.assertGreater(finished, 1000)

    def test_arbitrary_text(self):
        rng = random.Random(2)
        finished = sum(self.agree("".join(rng.choice(PIECES) for _ in range(rng.randrange(1, 8)))) for _ in range(60000))
        self.assertGreater(finished, 1500)


if __name__ == "__main__":
    unittest.main()

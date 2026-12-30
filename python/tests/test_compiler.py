"""The compiler makes itself, and where Sprig gives a value, Python gives the same one."""
import keyword
from pathlib import Path
import random
import re
import sys
import unittest
import warnings

from programs import Maker
from sprigrun.runtime import Stop, run, write_bundle
from sprigrun.sprig import Refused, compile as compile_sprig, compiler, show

PACKAGE = Path(sys.modules["sprigrun"].__file__).parent
SOURCE = (PACKAGE / "compiler.sprig").read_text(encoding="ascii")


sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))
from build import in_python  # noqa: E402

PYTHONS = in_python(SOURCE)         # the same compiler run by Python, which is faster; test_python_makes_the_same


def accepts(source):
    try:
        return bool(PYTHONS["compile"](source))
    except Stop:
        return False


def python_accepts(source):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(source, "x", "exec")
        return True
    except (SyntaxError, ValueError):
        return False


class CompilerTests(unittest.TestCase):
    def test_it_makes_itself(self):
        self.assertEqual(write_bundle(compile_sprig(SOURCE)), (PACKAGE / "compiler.code").read_text(encoding="ascii"))

    def test_python_makes_the_same(self):
        self.assertEqual(PYTHONS["sprig"](SOURCE, False), compiler())

    def test_programs_agree_with_python(self):
        rng, values = random.Random(1), 0
        for _ in range(120):
            text, args = Maker(rng).program(), [rng.randrange(-3, 9), rng.randrange(-3, 9)]
            try:
                ours = run(compile_sprig(text), args, 10**6)
            except Stop as stop:
                if stop.kind != "error":
                    continue
                ours = Stop
            names = {}
            exec(text, names)
            try:
                theirs = names["f1"](*args)
            except Exception:
                theirs = Stop
            self.assertEqual((type(ours), ours), (type(theirs), theirs), text)
            values += ours is not Stop
        self.assertGreater(values, 35)

    def test_sums_agree_with_python(self):
        rng, values = random.Random(2), 0

        def expression(depth):
            if depth == 0 or rng.random() < 0.2:
                return rng.choice(["0", "1", "2", "7", "12", "63", "4611686018427387904"])
            a, b, op = expression(depth - 1), expression(depth - 1), rng.choice(["+", "-", "*", "//", "%"])
            return rng.choice([f"{a} {op} {b}", f"({a})", f"-{a}", f"- -{a}", f"({a}){op}({b})"])
        for _ in range(300):
            text = expression(4)
            try:
                ours = run(compile_sprig(text, single=True))
            except Stop:
                continue
            self.assertEqual(ours, eval(text), text)
            values += 1
        self.assertGreater(values, 150)

    def test_what_sprig_accepts_python_accepts(self):
        rng, taken = random.Random(3), 0
        pieces = [*keyword.kwlist, "a", "q", "x", "f0", "0", "1", "'s'", *"()[]:,.=<+-*%\n ", "==", "//", "    ", "append", "#"]
        for _ in range(3000):
            parts = re.findall(r"\w+|'[^']*'|==|!=|<=|>=|//|\s|.", Maker(rng).program())
            for _ in range(rng.randrange(1, 4)):
                i, k = rng.randrange(len(parts)), rng.random()
                if k < 0.4:
                    parts[i] = rng.choice(pieces)
                elif k < 0.6:
                    del parts[i]
                else:
                    parts.insert(i, rng.choice(pieces))
            text = "".join(parts)
            if accepts(text):
                taken += 1
                self.assertTrue(python_accepts(text), text)
        self.assertGreater(taken, 100)

    def test_reserved_words_are_not_names(self):
        for word in keyword.kwlist:
            for text in (f"def f():\n    {word} = 1\n    return 2\n", f"def f({word}):\n    return 1\n", f"def {word}():\n    return 1\n"):
                self.assertFalse(accepts(text), text)

    def test_hidden_characters_are_refused(self):
        for char in "\x00\x0c\r\x7f\x9f\u00ad\u061c\u200e\u2028\u202e\u2066\ufeff":
            for text in (f"def f():\n    return '{char}'\n", f"def f():\n    return 1 # {char}\n", f"# {char}\ndef f():\n    return 1\n", f"{char}def f():\n    return 1\n"):
                self.assertFalse(accepts(text), repr(text))
        self.assertTrue(accepts("def f(): #\ta tab\n    return 'é 苔'\n"))

    def test_assert(self):
        def end(body, *args):
            try:
                return run(compile_sprig(f"def f(a):\n    {body}\n    return a\n"), list(args))
            except Stop as stop:
                return stop.kind, stop.why
        self.assertEqual(end("assert a < 3", 2), 2)
        self.assertEqual(end("assert a < 3", 3), ("error", ("precondition failed",)))
        self.assertEqual(end("assert a < 3, 'too big'", 3), ("error", ("precondition failed", "too big")))
        self.assertEqual(end("assert a < 3, 1 // 0", 2), 2)
        self.assertEqual(end("assert a < 3, 1 // 0", 3)[0], "error")
        self.assertEqual(end("assert a", 1)[0], "not yet")
        self.assertEqual(end("pass\n    assert a < 3", 3), ("error", ("assertion failed",)))
        self.assertEqual(end("if a == 3:\n        assert a < 3", 3), ("error", ("assertion failed",)))
        self.assertFalse(accepts("def f():\n    assert\n"))
        self.assertFalse(accepts("def f():\n    assert (1 < 2, 'always true in Python')\n"))

    def test_a_refusal_says_what_is_missing(self):
        for body, says in (("for i in a:", "no for here yet"), ("a += 1", "no += yet"), ("return 1.5", "with a point"), ("return f'a'", "letters before a text"), ("return 1 if a else 2", "no if here yet"),
                           ("print(a)", "has to be given"), ("return a.upper()", "there is no upper"), ("return 0 < a < 3", "join two with and"), ("a = b = 1", "second = on a line"), ("return 'a", "no closing quote"), ("return nothing", "nothing here called nothing")):
            with self.assertRaises(Refused) as refused:
                compile_sprig(f"def f(a):\n    {body}\n")
            self.assertIn(says, str(refused.exception))
            self.assertIn("(line 2, column", str(refused.exception))

    def test_floats(self):
        source = "def mean(q):\n    sum = 0\n    at = 0\n    while at < len(q):\n        sum = sum + q[at]\n        at = at + 1\n    return sum / len(q)\n\ndef f(a, b, c):\n    return mean([a, b, c, a / b, b * c - a]) / (c - a)\n"
        names = {}
        exec(source, names)
        rng, refused = random.Random(5), 0
        for _ in range(300):
            a, b, c = (rng.choice([rng.randrange(-9, 9), rng.random() * 10 ** rng.randrange(-5, 5), 2**53, 0.1]) for _ in range(3))
            try:
                want = names["f"](a, b, c)
            except ZeroDivisionError:
                want = "error"
            try:
                got = run(compile_sprig(source), [a, b, c])
            except Stop as stop:
                got = stop.kind
            if got == "not yet":                # an integer past 64 bits, or past 2^53 beside a float. Python goes on, and we do not yet
                refused += 1
                continue
            self.assertTrue(got == want and type(got) is type(want) or got != got and want != want, (a, b, c, got, want))
        self.assertLess(refused, 150)
        self.assertEqual(show(run(compile_sprig("def f():\n    return 1 / 10 + 2 / 10\n"))), "0.30000000000000004")

    def test_building_a_text(self):
        source = "def spell(n):\n    digits = '0123456789'\n    text = ''\n    while 0 < n:\n        text = digits[n % 10:n % 10 + 1] + text\n        n = n // 10\n    return text + chr(33) + chr(127807)\n"
        names = {}
        exec(source, names)
        for n in (7, 120, 9223372036854775807):
            self.assertEqual(run(compile_sprig(source), [n]), names["spell"](n))
        for body, kind in (("'a' + 1", "not yet"), ("1 + 'a'", "not yet"), ("chr(55296)", "not yet"), ("chr(1114112)", "error"), ("chr(0 - 1)", "error"), ("chr('a')", "not yet")):
            with self.assertRaises(Stop) as stopped:
                run(compile_sprig(f"def f():\n    return {body}\n"))
            self.assertEqual(stopped.exception.kind, kind, body)

    def test_keywords_in_a_call_are_left_for_later(self):
        for text in ('print("a", end="")', 'x = print("a", budget=5)', "print(budget=5)"):
            self.assertFalse(accepts(f"def f(print):\n    {text}\n"))


if __name__ == "__main__":
    unittest.main()

import random
import unittest

from sprigrun.runtime import LIMIT, PRIMITIVES, Endpoint, Stop, make_code, read, read_bundle, run, write, write_bundle
from sprigrun.sprig import compile as compile_sprig, compiler

ONE = "sprig code 1\nargs 0\nregisters 1\n0 const r0 int 1\n1 return r0\n"


def kind(act):
    try:
        act()
        return "value"
    except Stop as stop:
        return stop.kind


class RuntimeTests(unittest.TestCase):
    def test_one_way_to_write_a_code(self):
        self.assertEqual(run(read(ONE, None)), 1)
        for old, new in (("int 1", "int 01"), ("int 1", "int +1"), ("int 1", "int \u0661"), ("int 1", "int -0"), ("int 1", "int 1_0"), ("1 return", "2 return"), ("1 return", " 1 return"), ("1 return", "01 return"), ("1 return", "return"), ("r0 int", "r0  int"),
                         ("\n1 return", "\nL1:\n1 return"), ("int 1", 'text "\\u{61}"'), ("int 1", 'text "\u00e9"'), ("int 1", 'text "\\u{d800}"'), ("args 0", "args 00"),
                         ("code 1", "code 2"), ("registers 1", "registers 0"), ("return r0", "return r1"), ("1 return r0\n", ""), ("return r0\n", "return r0\n\n")):
            with self.subTest(new=new):
                self.assertNotEqual(kind(lambda: read(ONE.replace(old, new), None)), "value")

    def test_what_a_later_version_may_read_is_not_an_error(self):
        """An error stays an error for ever. So what this version merely does not know must be not yet."""
        for line in ("0 fly r0", "0 fly north by north-west", "0 const r0 float 0x1.8p+0", "0 const r0 bytes 00ff", "0 do r0 no.such r0", "0 const r0 int 99999999999999999999"):
            self.assertEqual(kind(lambda: read(ONE.replace("0 const r0 int 1", line), None)), "not yet", line)
        for line in ("0 const r0", "0 const r0 int x", "0 copy r0 north", "0 const r0 code nowhere"):
            self.assertEqual(kind(lambda: read(ONE.replace("0 const r0 int 1", line), None)), "error", line)

    def test_damaged_files(self):
        rng, parts = random.Random(4), write_bundle(compiler()).split("\n\n")
        for _ in range(120):
            i = rng.randrange(len(parts))
            text, j = parts[i], rng.randrange(len(parts[i]))
            text = text[:j] + rng.choice(["", text[j] * 2, *'0 rL:\n-"\\u{}x']) + text[j + 1:]
            self.assertIn(kind(lambda: read_bundle("\n\n".join(parts[:i] + [text]))), ("value", "error", "not yet"))

    def test_every_primitive_on_odd_operands(self):
        odd = [None, True, 0, -1, LIMIT, "", "ab", Endpoint(lambda v: None)]
        for name in PRIMITIVES:
            for args in ([], *([a] for a in odd), *([a, b] for a in odd for b in odd), *(["abc", a, b] for a in odd for b in odd)):
                n = len(args)
                kind(lambda: run(make_code(n, n + 1, [("do", n, name, *range(n)), ("return", n)]), args))

    def test_fuel_and_space_end_every_run(self):
        self.assertEqual(kind(lambda: run(compile_sprig("def f():\n    while True:\n        1\n"), [], 10**5)), "out of fuel")
        self.assertEqual(kind(lambda: run(compile_sprig("def f(n):\n    return f(n + 1) + 1\n"), [0], 10**6, 10**4)), "out of space")
        self.assertEqual(kind(lambda: run(compile_sprig("def f():\n    q = []\n    while True:\n        q.append(1)\n"), [], 10**6, 10**4)), "out of space")
        vast = read(ONE.replace("registers 1", "registers 99999999999999"), None)     # its registers are paid for before they are made
        self.assertEqual(kind(lambda: run(vast)), "out of fuel")
        self.assertEqual(kind(lambda: run(vast, [], 10**15)), "out of space")
        many = compile_sprig("def f(a):\n    return [a, a, a, a, a, a, a, a]\n")
        self.assertEqual(kind(lambda: run(many, [1], 10**6, 14)), "out of space")
        self.assertEqual(kind(lambda: run(compile_sprig("def f(t):\n    return t + t\n"), ["x" * 640], 10)), "out of fuel")

    def test_the_definition_runs_itself(self):
        """Python forgives what Sprig does not. So the three files are also compiled and run as a Code object, and must agree."""
        from sprigrun.runtime import DEFINITION
        entry = "\ndef inside(text, n, tell):\n    m = ['', 0, 1000000, 1000000, [], [], [4, 1, 1, 1, 64], [], 0]\n    code = read(m, text, [])\n    done = run(code, [['int', n], ['int', 0]], [4, 1, 1, 1, 64], 100000, 1000, [])\n    tell(done[0])\n    tell(done[1][1])\n    tell(100000 - done[2])\n    return 0\n"
        program = compile_sprig("def sum_to(n, total):\n    while 0 < n:\n        total = total + n\n        n = n - 1\n    return total\n")
        told = []
        run(compile_sprig(DEFINITION + entry), [write(program), 20, Endpoint(told.append)], 10**9, 10**8)
        self.assertEqual(told[:2], ["value", run(program, [20, 0])])
        try:
            run(program, [20, 0], told[2] - 1)
        except Stop as stop:
            self.assertEqual((stop.kind, stop.spent), ("out of fuel", told[2] - 1))
        self.assertEqual(run(program, [20, 0], told[2]), 210)

    def test_sha256_in_sprig(self):
        import hashlib
        from importlib.resources import files
        code = compile_sprig(files("sprigrun").joinpath("sha256.sprig").read_text())
        for text in ("", "abc", "\u00e9\U0001f33f" * 20, "x" * 55, "x" * 56, "x" * 64):
            self.assertEqual(run(code, [text], 10**9, 10**8), f"{hashlib.sha256(text.encode()).hexdigest()}_{len(text.encode())}")

    def test_codes_inside_codes(self):
        code = make_code(0, 1, [("const", 0, 1), ("return", 0)])
        for _ in range(2000):
            code = make_code(0, 2, [("const", 0, code), ("const", 1, code), ("return", 0)])
        self.assertEqual(read_bundle(write_bundle(code)), code)

    def test_endpoints(self):
        sent = []
        out = Endpoint(sent.append)
        self.assertEqual(run(compile_sprig("def f(print):\n    print(1)\n    print('two')\n    return print(None)\n"), [out]), None)
        self.assertEqual(sent, [1, "two", None])
        for body in ("print(1, 2)", "print()", "print([1])", "print(print)", "return print", "return print == print", "print(f)"):
            self.assertEqual(kind(lambda: run(compile_sprig(f"def f(print):\n    {body}\n"), [out])), "not yet", body)
        self.assertEqual(kind(lambda: make_code(0, 1, [("const", 0, out), ("return", 0)])), "not yet")
        self.assertEqual(len(sent), 3)


if __name__ == "__main__":
    unittest.main()

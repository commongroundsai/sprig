import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from sprigrun.cli import main
from sprigrun.fuzz import fuzz

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def said(source, **options):
    lines = []
    good = fuzz(source, say=lines.append, **options)
    return good, {line.split("(")[0].split(":")[0].split()[1]: line for line in lines}


class FuzzTests(unittest.TestCase):
    def test_the_example(self):
        good, lines = said((EXAMPLES / "claims.sprig").read_text())
        self.assertFalse(good)
        self.assertIn("FAILS     half_is_smaller(0): assertion failed", lines.values())
        self.assertEqual([name for name, line in lines.items() if line.startswith("held")], ["gap", "gap_is_never_negative", "gaps_add_up"])

    def test_who_is_at_fault(self):
        good, lines = said("def part(a, b):\n    assert b != 0\n    return a // b\n\ndef careless(a, b):\n    return part(a, b)\n\ndef careful(a, b):\n    if b == 0:\n        return 0\n    return part(a, b)\n")
        self.assertTrue(lines["part"].startswith("held"))
        self.assertTrue(lines["careless"].startswith("FAILS") and lines["careless"].endswith("precondition failed"))
        self.assertTrue(lines["careful"].startswith("held"))

    def test_it_looks_where_the_program_looks(self):
        self.assertIn("rare(123456): assertion failed", said("def rare(n):\n    pass\n    assert n != 123456\n")[1]["rare"])
        self.assertIn('("open sesame")', said("def door(t):\n    pass\n    assert t != 'open sesame'\n")[1]["door"])

    def test_lists(self):
        good, lines = said("def total(q):\n    sum = 0\n    at = 0\n    while at < len(q):\n        sum = sum + q[at]\n        at = at + 1\n    return sum\n\ndef first(q):\n    return q[0]\n\ndef grow(q):\n    q.append(1)\n    assert len(q) != 3\n")
        self.assertTrue(lines["total"].startswith("held"))
        self.assertIn('first("")', lines["first"] + lines["first"].replace("[]", '""'))
        self.assertTrue(lines["grow"].startswith("FAILS     grow(["), lines["grow"])

    def test_many_arguments_and_shapes(self):
        source = "def needs(q, a, b, c, flag):\n    assert len(q) == 3\n    if flag:\n        return q[0] + a\n    return b + c\n\ndef wrong(a, b, c, d, flag):\n    assert 0 <= a and a <= 100\n    pass\n    if flag:\n        assert a != 7\n"
        good, lines = said(source)
        self.assertTrue(lines["needs"].startswith("held"), lines["needs"])
        self.assertTrue(lines["wrong"].startswith("FAILS     wrong(7, "), lines["wrong"])

    def test_only_preconditions_claim_nothing(self):
        self.assertIn("claims.", said("def f(a):\n    assert a < 3\n")[1]["f"])

    def test_what_cannot_be_tried_is_said(self):
        self.assertTrue(said("def f(a):\n    return a()\n")[1]["f"].startswith("untried"))
        self.assertTrue(said("def f(a):\n    assert a < a\n    return a\n")[1]["f"].startswith("untried"))

    def test_the_same_seed_says_the_same(self):
        source = (EXAMPLES / "claims.sprig").read_text()
        self.assertEqual(said(source, seed=4), said(source, seed=4))

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.sprig"
            path.write_text("def f(n):\n    return n + 1\n")
            for words, code, out in ((["41"], 0, "42\n"), (["--fuzz"], 0, "held")):
                text = io.StringIO()
                with contextlib.redirect_stdout(text):
                    self.assertEqual(main([str(path), *words]), code)
                self.assertTrue(text.getvalue().startswith(out), text.getvalue())


if __name__ == "__main__":
    unittest.main()

"""The spec has every rule once, its example is true, and the promised programs give what was promised."""
import json
from pathlib import Path
import re
import unittest

from sprigrun.runtime import Endpoint, Stop, read, run, write
from sprigrun.sprig import Refused, compile, load, show

SPEC = Path(__file__).resolve().parent.parent.parent / "spec"
CASES = json.loads((SPEC / "cases.json").read_text(encoding="utf-8"))


def outcome(source, args):
    sent = []
    try:
        value = show(run(load(source), [Endpoint(lambda v: sent.append(show(v))) if a == {"endpoint": True} else a for a in args]))
    except (Refused, Stop):
        value = None
    return sent, value


class SpecTests(unittest.TestCase):
    def test_the_rules_are_all_there(self):
        text = (SPEC / "seed.md").read_text(encoding="utf-8")
        found = re.findall(r"^\[(\d+)\]", text, re.M)
        self.assertEqual(found, [*map(str, range(1, 30))])
        example = "sprig code 1\n" + text.split("```\nsprig code 1\n")[1].split("```")[0]
        self.assertEqual(write(compile("2 * (3 + 4)", single=True)), example)
        self.assertEqual(run(read(example, None)), 14)
        source, sent = text.split("```python\n")[1].split("```")[0], []
        self.assertEqual(run(compile(source), [Endpoint(sent.append), 4]), 4)
        self.assertEqual(sent, [0, 1, 4, 9])

    def test_promised(self):
        """What ran still runs. Never change or remove one of these; add only."""
        self.assertGreater(len(CASES["promised"]), 40)
        for case in CASES["promised"]:
            with self.subTest(source=case["source"][:200]):
                self.assertEqual(outcome(case["source"], case["args"]), (case["sent"], case["value"]))

    def test_not_yet(self):
        """Not promised: a later version may give these a value, and then they move or go."""
        for case in CASES["not_yet"]:
            with self.subTest(source=case["source"][:200]):
                self.assertIsNone(outcome(case["source"], case["args"])[1])


if __name__ == "__main__":
    unittest.main()

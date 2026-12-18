"""Tries every function in a source on many inputs, looking for one that makes it fail.

What is asked of a function is always the same: if its preconditions hold, it never stops with an error. Its
preconditions are the assertions that open it. Holding a thousand times is not a proof.

Nothing says what kinds of argument a function takes, so they are searched for: all combinations for up to three
arguments, and beyond that by changing one at a time while runs get further. Each function gets the same amount of
work, counted in fuel, so that the same seed says the same on every machine.
"""
from copy import deepcopy
from itertools import product
import random
import re

from .runtime import LIMIT, Code, Endpoint, Stop, run
from .sprig import compile, show

KINDS = ("int", "text", "bool", "none", "print", "list")


def functions(source):
    """Each function's name, its own lines, and the source up to its end."""
    starts = [m.start() for m in re.finditer(r"^def ", source, re.M)] + [len(source)]
    for start, end in zip(starts, starts[1:]):
        yield re.match(r"def +(\w+)", source[start:]).group(1), source[start:end], source[:end]


def only_preconditions(text):
    lines = [line.strip() for line in text.splitlines()[1:]]
    return all(re.match(r"assert\b", line) for line in lines if line and not line.startswith("#"))


def constants(code, seen=None):
    """The integers and texts in a Code and in those it uses: where a program looks is worth trying."""
    seen = {} if seen is None else seen
    if code.address not in seen:
        seen[code.address] = [row[2] for row in code.rows if row[0] == "const" and type(row[2]) in (int, str)]
        for row in code.rows:
            if row[0] == "const" and type(row[2]) is Code:
                constants(row[2], seen)
    return [value for found in seen.values() for value in found]


def shown(value):
    return "print" if type(value) is Endpoint else "[" + ", ".join(map(shown, value)) + "]" if type(value) is list else show(value)


class Trial:
    def __init__(self, code, rng, fuel):
        self.code, self.rng, self.fuel, self.left = code, rng, fuel, 40 * fuel    # left: the work one function is worth
        known = constants(code)
        self.ints = [0, 1, -1, 2, 3, 10, LIMIT, -LIMIT] + [n + d for n in known if type(n) is int for d in (-1, 0, 1) if abs(n + d) <= LIMIT]
        self.lengths = sorted({n for n in self.ints if 0 <= n <= 8})
        self.texts = ["", "a", "ab", " ", "\u00e9\U0001f33f"] + [t for t in known if type(t) is str and not t.endswith(" failed")]

    def value(self, kind, deep=0):
        rng = self.rng
        if type(kind) is tuple:
            return [self.value("int") for _ in range(kind[1])]
        if kind == "list":
            inside = rng.choice(("int", "int", "text", "list", "mixed") if deep < 2 else ("int", "text"))
            length = rng.choice(self.lengths) if rng.random() < 0.5 else rng.randrange(6)     # a length the program names is worth trying
            return [self.value(rng.choice(("int", "text", "bool", "none")) if inside == "mixed" else inside, deep + 1) for _ in range(length)]
        if kind == "int":
            return rng.choice(self.ints) if rng.random() < 0.4 else rng.randrange(-50, 51) if rng.random() < 0.8 else rng.randrange(-LIMIT, LIMIT)
        if kind == "text":
            return rng.choice(self.texts) if rng.random() < 0.5 else "".join(rng.choice("ab 01()+-\n") for _ in range(rng.randrange(8)))
        return rng.random() < 0.5 if kind == "bool" else None if kind == "none" else Endpoint(lambda value: None)

    def end(self, args):
        """How a run on these arguments ends, with what it said or, if it did not finish, how far it got."""
        if self.left <= 0:
            return "given up", 0
        try:
            run(self.code, deepcopy(args), min(self.fuel, self.left), lists=True)
            self.left -= 200                        # what a run that ends is taken to cost
            return "held", None
        except Stop as stop:
            self.left -= stop.spent + 50
            if stop.kind == "error" and stop.depth == 1 and type(stop.why) is tuple and stop.why[0] == "precondition failed":
                return "passed over", stop.spent
            return ("fails", stop.why) if stop.kind == "error" else (stop.kind, stop.spent)

    def reach(self, shape, tries=10):
        """How far arguments of these kinds get: (2, ) to an end, (1, fuel used) to its preconditions, (0, fuel used) less far."""
        level = furthest = 0
        for _ in range(tries):
            end, far = self.end([self.value(kind) for kind in shape])
            if end in ("held", "fails"):
                return 2, 0
            if end in ("passed over", "not yet"):
                level, furthest = max(level, end == "passed over"), max(furthest, far)
        return level, furthest

    def shapes(self):
        """The kinds of argument that this function can do something with."""
        count = self.code.args
        if count < 4:
            return [shape for shape in product(KINDS, repeat=count) if self.reach(shape, 6)[0]]
        kinds = list(KINDS) + [("ints", n) for n in self.lengths]      # also lists of the lengths that the program names
        found = set()       # too many to try them all: change one argument at a time, while runs get further before they stop
        for start in [(kind,) * count for kind in ("int", "text", "list")] + [tuple(self.rng.choice(KINDS) for _ in range(count))]:
            shape, best, better = list(start), self.reach(start), True
            while better and best[0] < 2 and self.left > 30 * self.fuel:     # the search may use a quarter of the work
                better = False
                for i in range(count):
                    for kind in kinds:
                        if kind != shape[i] and best[0] < 2 and self.left > 30 * self.fuel:
                            tried = shape[:i] + [kind] + shape[i + 1:]
                            far = self.reach(tried)
                            if (far[0] == 2, far[1]) > (False, best[1]):
                                shape, best, better = tried, far, True
            if best[0] == 2:
                found.add(tuple(shape))
        return sorted(found, key=str)

    def simpler(self, value):
        if type(value) is int:
            return [n for n in (0, 1, -1, value // 2, value - 1 if value > 0 else value + 1) if abs(n) < abs(value)]
        if type(value) in (str, list):
            less = [value[:i] + value[i + 1:] for i in range(len(value))]
            return less if type(value) is str else less + [value[:i] + [v] + value[i + 1:] for i, item in enumerate(value) for v in self.simpler(item)]
        return []

    def shrink(self, args):
        for i, value in enumerate(args):
            for less in self.simpler(value):
                tried = args[:i] + [less] + args[i + 1:]
                if self.end(tried)[0] == "fails":
                    return self.shrink(tried)
        return args


def fuzz(source, tries=1000, seed=0, fuel=10**5, say=print):
    """Says what was found for each function. Gives True if nothing failed."""
    good = True
    for name, text, upto in functions(source):
        if only_preconditions(text):
            say(f"nothing   {name} has only preconditions. Put pass after them, before what it claims.")
            continue
        trial = Trial(compile(upto), random.Random(seed), fuel)
        shapes, seen = trial.shapes(), {}
        for _ in range(tries * 5 if shapes else 0):
            args = [trial.value(kind) for kind in trial.rng.choice(shapes)]
            end, why = trial.end(args)
            if end == "given up":
                break
            seen[end] = seen.get(end, 0) + 1
            if end == "fails":
                args = trial.shrink(args)
                why = trial.end(args)[1]
                given = ", ".join(map(shown, args))
                say(f"FAILS     {name}({given}): " + (" ".join(map(str, why)) if type(why) is tuple else str(why)))
                good = False
                break
            if seen.get("held", 0) == tries or not args:
                break
        if not seen.get("fails") and not seen.get("held"):
            say(f"untried   {name}: no input was found that it could finish with. A claim that makes its own arguments may help.")
        elif not seen.get("fails"):
            rest = ", ".join(f"{count} {end}" for end, count in sorted(seen.items()) if end != "held")
            say(f"held      {name}: {seen['held']} times" + (f" ({rest})" if rest else ""))
    return good

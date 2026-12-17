"""Tries every function in a source on many inputs, looking for one that makes it fail.

What is asked of a function is always the same: if its preconditions hold, it never stops with an error. Its
preconditions are the assertions that open it. Holding a thousand times is not a proof.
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
        self.code, self.rng, self.fuel = code, rng, fuel
        known = constants(code)
        self.ints = [0, 1, -1, 2, 3, 10, LIMIT, -LIMIT] + [n + d for n in known if type(n) is int for d in (-1, 0, 1) if abs(n + d) <= LIMIT]
        self.texts = ["", "a", "ab", " ", "\u00e9\U0001f33f"] + [t for t in known if type(t) is str and not t.endswith(" failed")]

    def value(self, kind, deep=0):
        rng = self.rng
        if kind == "list":
            inside = rng.choice(("int", "int", "text", "list", "mixed") if deep < 2 else ("int", "text"))
            return [self.value(rng.choice(("int", "text", "bool", "none")) if inside == "mixed" else inside, deep + 1) for _ in range(rng.randrange(6))]
        if kind == "int":
            return rng.choice(self.ints) if rng.random() < 0.4 else rng.randrange(-50, 51) if rng.random() < 0.8 else rng.randrange(-LIMIT, LIMIT)
        if kind == "text":
            return rng.choice(self.texts) if rng.random() < 0.5 else "".join(rng.choice("ab 01()+-\n") for _ in range(rng.randrange(8)))
        return rng.random() < 0.5 if kind == "bool" else None if kind == "none" else Endpoint(lambda value: None)

    def end(self, args):
        try:
            run(self.code, deepcopy(args), self.fuel, lists=True)
            return "held", None
        except Stop as stop:
            if stop.kind == "error" and stop.depth == 1 and type(stop.why) is tuple and stop.why[0] == "precondition failed":
                return "passed over", None
            return ("fails" if stop.kind == "error" else stop.kind), stop.why

    def shapes(self):
        """The kinds of argument that this function can do something with."""
        every = list(product(KINDS, repeat=self.code.args)) if self.code.args < 4 else [tuple(self.rng.choice(KINDS) for _ in range(self.code.args)) for _ in range(400)]
        if self.code.args >= 4:
            every += [("int",) * self.code.args, ("text",) * self.code.args]
        return [shape for shape in every if any(self.end([self.value(k) for k in shape])[0] != "not yet" for _ in range(5))]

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
        else:
            if not seen.get("held"):
                say(f"untried   {name}: no input was found that it could finish with")
                continue
        if not seen.get("fails"):
            rest = ", ".join(f"{count} {end}" for end, count in sorted(seen.items()) if end != "held")
            say(f"held      {name}: {seen['held']} times" + (f" ({rest})" if rest else ""))
    return good

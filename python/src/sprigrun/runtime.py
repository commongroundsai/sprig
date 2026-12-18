"""Sprig's runtime: one program at a time. Code in, messages and a value out.

The rules are in spec/seed.md, and what a Code does is defined in spec/lean/Seed.lean.

A Code is immutable: how many arguments it takes, how many registers it needs, and
its instructions. It is written as plain text in exactly one way, and named by the
hash of that text. Everything else a program does is a call to a named primitive.
"""
import hashlib
from dataclasses import dataclass
from functools import cached_property

LIMIT = 2**63 - 1
HEADER = "sprig code 1"


class Stop(Exception):
    """The run is over without a value. kind: "error", "not yet", "out of fuel" or "out of space". `depth`: how many calls it was inside. `spent`: the fuel it had used."""
    depth = spent = 0
    def __init__(self, kind, why): super().__init__(kind, why); self.kind, self.why = kind, why

def error(why): raise Stop("error", why)          # it will always be this error
def not_yet(why): raise Stop("not yet", why)      # a later runtime may give a value


@dataclass(frozen=True, eq=False)
class Code:
    args: int
    registers: int
    rows: tuple
    @cached_property
    def address(self):                            # worked out once: a Code may be inside many others
        data = write(self).encode()
        return f"{hashlib.sha256(data).hexdigest()}_{len(data)}"
    def __eq__(self, other): return type(other) is Code and self.address == other.address
    def __hash__(self): return hash(self.address)


@dataclass(frozen=True, eq=False)
class Endpoint:
    """A way out, which a program can only be given. Calling it sends one message."""
    send: object


# Instructions: what each operand is. r: a register, v: a value, p: a primitive's name, t: a place in the code, *: any more registers.
SHAPE = {"const": "rv", "copy": "rr", "self": "r", "do": "rp*", "call": "rr*", "jump": "t", "branch": "rtt", "return": "r"}

def constant(v):
    return v is None or type(v) in (bool, str, Code) or type(v) is int and abs(v) <= LIMIT

def make_code(args, registers, rows):
    """The one way a Code comes to be. What passes cannot run off its end or name a missing register."""
    def bad(why): error("not a Code: " + why)
    if type(args) is not int or type(registers) is not int or not 0 <= args <= registers: bad("arguments and registers")
    out = []
    for row in rows:
        shape = SHAPE.get(row[0]) if row and type(row[0]) is str else None
        if shape is None: not_yet(f"instruction {row[0] if row else ''!r}")
        rest = list(row[1:]); more = len(rest) - len(shape.rstrip("*"))
        if more < 0 or more and "*" not in shape: bad(f"operands of {row[0]}")
        for kind, x in zip(shape.rstrip("*") + "r" * more, rest):
            if kind == "v":
                if type(x) is int: fit(x)
                if type(x) is Endpoint: not_yet("an endpoint as a constant")
                if not constant(x): bad("a constant that can change")
            elif kind == "p":
                if type(x) is not str or x not in PRIMITIVES: not_yet(f"primitive {x}")
            elif type(x) is not int or not 0 <= x < (registers if kind == "r" else len(rows)): bad(f"{row[0]} {x!r}")
        out.append((row[0], *rest))
    if not out or out[-1][0] not in ("jump", "branch", "return"): bad("it runs off the end")
    code = Code(args, registers, tuple(out)); code.address     # now, while everything inside already has its own
    return code


# --- plain text ---------------------------------------------------------------------------------

def quote(text):
    return '"' + "".join(c if " " <= c <= "~" and c not in '"\\' else "\\u{%x}" % ord(c) for c in text) + '"'

def unquote(word):
    if len(word) < 2 or word[0] != '"' or word[-1] != '"': raise ValueError(word)
    out, i, body = [], 0, word[1:-1]
    while i < len(body):
        if body[i] == "\\":                        # a backslash begins \u{…} and nothing else
            if not body.startswith("\\u{", i): raise ValueError(word)
            end = body.index("}", i); out.append(chr(int(body[i + 3:end], 16))); i = end + 1
        else: out.append(body[i]); i += 1
    "".join(out).encode()                         # half of a surrogate pair is not a character
    return "".join(out)

def write(code):
    def value(v):
        if v is None or type(v) is bool: return str(v)
        if type(v) is int: return f"int {v}"
        if type(v) is str: return f"text {quote(v)}"
        return f"code {address(v)}"
    def operand(kind, x): return value(x) if kind == "v" else str(x) if kind in "tp" else f"r{x}"
    lines = [f"{HEADER}\nargs {code.args}\nregisters {code.registers}"]
    for i, row in enumerate(code.rows):               # each line begins with its number, which is what a jump names
        lines.append(" ".join([str(i), row[0]] + [operand(kind, x) for kind, x in zip(SHAPE[row[0]].replace("*", "r" * len(row)), row[1:])]))
    return "\n".join(lines) + "\n"

def address(code): return code.address

def read(text, find):
    """One Code from its text. `find` gives the Code at an address. Any second spelling is refused."""
    try:
        head, args, registers, *lines = text.removesuffix("\n").split("\n")
        if head != HEADER: not_yet("this kind of file")
        rows = []
        for line in lines:
            body = line.partition(" ")[2]               # its number says nothing new; writing it again checks it
            op, *rest = body.split(" ", 2) if body.startswith("const ") else body.split(" ")
            if op not in SHAPE: not_yet(f"instruction {op!r}")          # a later version may have it, with operands we cannot read
            if op == "const":
                kind, _, word = rest[1].partition(" ")
                if kind not in ("None", "True", "False", "int", "text", "code"): not_yet(f"a constant of the kind {kind!r}")
                v = {"None": lambda: None, "True": lambda: True, "False": lambda: False, "int": lambda: int(word), "text": lambda: unquote(word),
                     "code": lambda: find(word)}[kind]()
                rows.append((op, int(rest[0][1:]), v))
            elif op == "do":
                if len(rest) > 1 and rest[1] not in PRIMITIVES: not_yet(f"primitive {rest[1]}")
                rows.append((op, *(int(x[1:]) for x in rest[:1]), *rest[1:2], *(int(x[1:]) for x in rest[2:])))     # too few is for make_code to say
            else: rows.append((op, *(int(x[1:]) if x.startswith("r") else int(x) for x in rest)))
        args, registers = int(args.removeprefix("args ")), int(registers.removeprefix("registers "))
        if abs(args) > LIMIT or abs(registers) > LIMIT: not_yet("more registers than a number can count")
        code = make_code(args, registers, rows)
    except (ValueError, KeyError, IndexError, OverflowError): error("not a Code: it cannot be read")
    if write(code) != text: error("not a Code: it is not written in the one way")
    return code

def write_bundle(code):
    """A Code with every Code it uses, each once, the used before the user."""
    seen, todo = {}, [(code, False)]
    while todo:                                   # the used before the user, without nesting calls here
        c, ready = todo.pop()
        if ready: seen.setdefault(c.address, write(c))
        elif c.address not in seen:
            todo.append((c, True)); todo += [(row[2], False) for row in reversed(c.rows) if row[0] == "const" and type(row[2]) is Code]
    return "\n".join(seen.values())

def read_bundle(text):
    found, last = {}, None
    for part in text.split("\n\n"):
        last = read(part.removesuffix("\n") + "\n", found.__getitem__); found[address(last)] = last
    return last


# --- primitives ---------------------------------------------------------------------------------

def ints(*xs):
    if any(type(x) is not int for x in xs): not_yet("arithmetic on something that is not an integer")
def fit(n): return n if abs(n) <= LIMIT else not_yet("an integer past 64 bits")
def place(xs, i):
    if type(i) is not int or i < 0: not_yet("a place that is not 0 or more")
    return i if i < len(xs) else error("no such place")
def is_list(x): return x if type(x) is list else not_yet("a list was needed")
def length(x): return len(x) if type(x) in (str, list) else not_yet("the length of this")
def ordinal(t): return ord(t) if type(t) is str and len(t) == 1 else not_yet("the number of something that is not one character")
def part(t, i, j):
    if type(t) is not str or type(i) is not int or type(j) is not int or not 0 <= i <= j <= len(t): not_yet("this part")
    return t[i:j]
def fail(*why): return error(why) if all(map(constant, why)) else not_yet("failing with something that can change")

def plus(a, b):
    if type(a) is str and type(b) is str: return a + b
    ints(a, b); return fit(a + b)
def character(n):
    if type(n) is not int: not_yet("the character of something that is not an integer")
    if not 0 <= n <= 0x10FFFF: error("no such character")
    return chr(n) if not 0xD800 <= n <= 0xDFFF else not_yet("half of a pair, which is not a character")

def divide(a, b):
    ints(a, b); return error("division by zero") if b == 0 else fit(a // b)
def remainder(a, b):
    ints(a, b); return error("division by zero") if b == 0 else a % b
def equal(a, b):
    plain = (int, str, bool, type(None))
    if type(a) not in plain or type(b) not in plain or {type(a), type(b)} == {int, bool}: not_yet("comparing these")
    return type(a) is type(b) and a == b

# Each is named for the Python it comes from, and not for the types it takes today: `+` may meet more than integers later.
PRIMITIVES = {
    "add": plus, "sub": lambda a, b: ints(a, b) or fit(a - b), "mul": lambda a, b: ints(a, b) or fit(a * b),
    "floordiv": divide, "mod": remainder, "neg": lambda a: ints(a) or -a, "lt": lambda a, b: ints(a, b) or a < b, "le": lambda a, b: ints(a, b) or a <= b, "eq": equal,
    "len": length, "getitem": lambda xs, i: xs[place(xs, i)] if length(xs) else place(xs, i), "slice": part, "ord": ordinal, "chr": character,
    "list.new": lambda *xs: list(xs), "append": lambda xs, v: is_list(xs).append(v), "setitem": lambda xs, i, v: is_list(xs).__setitem__(place(xs, i), v),
    "code.new": lambda args, registers, rows: make_code(args, registers, [tuple(is_list(r)) for r in is_list(rows)]),
    "fail": fail,
}


# --- running ------------------------------------------------------------------------------------

EMPTY = object()

FRAME = 4            # what a call takes besides its registers, and a list besides its items

def size(v): return len(v) if type(v) in (str, list) else 0

def run(code, args=(), fuel=10**7, space=10**6, lists=False):
    """Run a Code on its arguments. Returns its value, or raises Stop.

    `fuel` is how much it may do. `space` is how many values it may hold at once: the
    registers of the calls it is in, and everything it has put in lists and texts.
    `lists` lets in lists that nobody outside will look at again (for fuzz).
    """
    def take(n):
        nonlocal space
        space -= n
        if space < 0: raise Stop("out of space", None)
    def enter(c, xs, to):
        if len(xs) != c.args: error("wrong number of arguments")
        take(c.registers + FRAME)                          # before making room for them
        frames.append([c, 0, list(xs) + [EMPTY] * (c.registers - c.args), to])
    if not all(type(x) is Endpoint or constant(x) or lists and type(x) is list for x in args): not_yet("an argument that can change")
    frames, start = [], fuel
    try:
        enter(code, list(args), None)
        while True:
            if fuel <= 0: raise Stop("out of fuel", None)
            fuel -= 1
            frame = frames[-1]; c, at, regs, _ = frame; row = c.rows[at]; op = row[0]; frame[1] = at + 1
            def reg(i):
                if regs[i] is EMPTY: error("an empty register")
                return regs[i]
            if op == "const": regs[row[1]] = row[2]
            elif op == "copy": regs[row[1]] = reg(row[2])
            elif op == "jump": frame[1] = row[1]
            elif op == "branch":
                test = reg(row[1])
                if type(test) is not bool: not_yet("a condition that is not True or False")
                frame[1] = row[2] if test else row[3]
            elif op == "do":
                xs = [reg(i) for i in row[3:]]
                if row[2] == "code.new" and len(xs) == 3 and type(xs[2]) is list:
                    cost = sum(FRAME + size(r) + sum(map(size, r if type(r) is list else ())) for r in xs[2]); fuel -= cost; take(cost)
                elif row[2] == "list.new": take(FRAME + len(xs))
                elif row[2] == "append" or row[2] == "chr": take(1)
                elif row[2] == "add" and len(xs) == 2 and type(xs[0]) is type(xs[1]) is str:
                    part = len(xs[0]) + len(xs[1]); fuel -= part; take(part)
                elif row[2] == "slice" and len(xs) == 3 and type(xs[1]) is type(xs[2]) is int:
                    part = min(size(xs[0]), max(0, xs[2] - xs[1])); fuel -= part; take(part)
                elif row[2] == "eq": fuel -= min(map(size, xs), default=0)
                try: regs[row[1]] = PRIMITIVES[row[2]](*xs)
                except TypeError: error("wrong number of arguments")
            elif op == "self": regs[row[1]] = c
            elif op == "call":
                f, xs = reg(row[2]), [reg(i) for i in row[3:]]
                if type(f) is Endpoint:
                    if len(xs) != 1 or not constant(xs[0]) or type(xs[0]) is Code: not_yet("a message that is not one plain value")
                    fuel -= size(xs[0]); f.send(xs[0]); regs[row[1]] = None
                    continue
                if type(f) is not Code: not_yet("calling this")
                enter(f, xs, row[1])
            else:
                value = reg(row[1]); to = frames.pop()[3]; space += c.registers + FRAME
                if not frames: return value if constant(value) else not_yet("a result that can change")
                frames[-1][2][to] = value
    except Stop as stop:
        stop.depth, stop.spent = len(frames), start - fuel
        raise

"""The runtime.

What a Code object is, and what it does, are written in Sprig: values.sprig, bytecode.sprig and execution.sprig.
Sprig is also Python, so Python runs those three files as they stand. This file is what stays outside them:
Python's values on their way in and out, hashing, and files that hold several Code objects.
"""
from dataclasses import dataclass, field
import hashlib
from importlib.resources import files

LIMIT = 2**63 - 1
HEADER = "sprig code 1"
PARTS = ("values", "bytecode", "execution")
CONFIG = [4, 1, 1, 1, 64]       # what things cost: a call or a list, an instruction, an item, a register; and how many characters of a text for 1
PRIMITIVES = ("add", "sub", "mul", "truediv", "floordiv", "mod", "neg", "eq", "lt", "le", "len", "getitem", "slice", "ord", "chr",
              "list.new", "append", "setitem", "code.new", "fail")

DEFINITION = "".join(files(__package__).joinpath(part + ".sprig").read_text(encoding="utf-8") for part in PARTS)
SPRIG = {}
exec(compile(DEFINITION, "the definition", "exec"), SPRIG)
assert all(SPRIG["arity"](name) != -2 for name in PRIMITIVES)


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
    inner: list = field(repr=False)               # as the definition holds it: [arguments, registers, rows, address]
    @property
    def address(self): return self.inner[3]
    def __eq__(self, other): return type(other) is Code and self.address == other.address
    def __hash__(self): return hash(self.address)


@dataclass(frozen=True, eq=False)
class Endpoint:
    """A way out, which a program can only be given. Calling it sends one message."""
    send: object


# --- between Python's values and the definition's, which are [kind, what it holds] ---------------

KNOWN = {}                                         # every Code object that has come this way, by its address

def machine(fuel=10**15, space=10**15, store=None, ways=None):
    return ["", 0, fuel, space, [] if store is None else store, [], CONFIG, [] if ways is None else ways, 0]

def tag(v, ways=None, store=None):
    if v is None: return ["none", 0]
    if type(v) is bool: return ["bool", v]
    if type(v) is int: return ["int", v] if abs(v) <= LIMIT else not_yet("an integer past 64 bits")
    if type(v) is str: return ["text", v]
    if type(v) is float: return ["float", v]
    if type(v) is Code: return ["code", v.inner]
    if type(v) is Endpoint:
        if ways is not None: ways.append(v.send)
        return ["endpoint", len(ways) - 1 if ways else 0]
    if type(v) is list and store is not None:
        items = [tag(x, ways, store) for x in v]; store.append(items)
        return ["list", len(store) - 1]
    return ["list", -1]                            # nothing that can be a constant, an argument or a message

def untag(v):
    if v[0] == "none": return None
    if v[0] == "code": return adopt(v[1])
    return v[1]

def adopt(inner, text=None):
    """Python's Code for one of the definition's. It gets its address here, after those inside it have theirs."""
    if inner[3] == "":
        for row in inner[2]:
            if row[0] == "const" and row[2][0] == "code": adopt(row[2][1])
        data = (SPRIG["write"](machine(), inner) if text is None else text).encode()
        inner[3] = f"{hashlib.sha256(data).hexdigest()}_{len(data)}"
    if inner[3] not in KNOWN:
        rows = tuple((row[0], row[1], untag(row[2])) if row[0] == "const" else tuple(row) for row in inner[2])
        KNOWN[inner[3]] = Code(inner[0], inner[1], rows, inner)
    return KNOWN[inner[3]]

def stopped(m, fuel=0):
    why = m[1]
    if m[0] == "error" and all(type(w) is list for w in why): why = tuple(map(untag, why))      # what the program itself said, with fail
    else: why = " ".join(map(str, why)) or None
    stop = Stop(m[0], why); stop.depth, stop.spent = m[8], fuel - m[2]
    return stop


# --- what the rest of sprigrun uses ---------------------------------------------------------------

def make_code(args, registers, rows):
    """The one way a Code comes to be. What passes cannot run off its end or name a missing register."""
    m = machine()
    inner = SPRIG["make"](m, tag(args), tag(registers), [[tag(x) for x in row] for row in rows])
    if m[0]: raise stopped(m)
    return adopt(inner)

def quote(text): return SPRIG["quote"](text)
def address(code): return code.address
def write(code): return SPRIG["write"](machine(), code.inner)

def read(text, known=None):
    """One Code from its text. `known` are the Codes it may name by their addresses. Any second spelling is refused."""
    m = machine()
    inner = SPRIG["read"](m, text, [[code.address, code.inner] for code in known or ()])
    if m[0]: raise stopped(m)
    return adopt(inner, text)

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
    found = []
    for part in text.split("\n\n"): found.append(read(part.removesuffix("\n") + "\n", found))
    return found[-1]

def run(code, args=(), fuel=10**7, space=10**6, lists=False):
    """Run a Code on its arguments. Returns its value, or raises Stop.

    `fuel` is how much it may do, and `space` how much it may hold at once. What each thing costs is in CONFIG.
    `lists` lets in lists that nobody outside will look at again (for fuzz); they are put in the store beforehand.
    """
    ways, store = [], [] if lists else None
    values = [tag(a, ways, store) for a in args]
    if lists:
        m = machine(fuel, space, store, ways)
        if SPRIG["enter"](m, code.inner, values, 0):
            while m[0] == "": SPRIG["step"](m)
    else:
        m = SPRIG["run"](code.inner, values, CONFIG, fuel, space, ways)
    if m[0] != "value": raise stopped(m, fuel)
    return untag(m[1])

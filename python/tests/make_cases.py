"""Cases for spec/lean/Check.lean: Codes, arguments, and how the Python runtime ended. make_cases.py <seed> <how many> <file>"""
import itertools, json, random, struct, sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "src")]
from programs import Maker
from sprigrun.runtime import *
from sprigrun.runtime import PRIMITIVES
from sprigrun.sprig import compile, compiler
import sprigrun

codes, number, cases = [], {}, []
sent = []; ENDPOINTS = [Endpoint(lambda v, n=n: sent.append([n, v])) for n in range(2)]
def bits(f): return 0x7ff8000000000000 if f != f else struct.unpack("<Q", struct.pack("<d", f))[0]
def value(v): return {"f": bits(v)} if type(v) is float else {"e": ENDPOINTS.index(v)} if type(v) is Endpoint else {"t": v} if type(v) is str else {"c": code(v)} if type(v) is Code else v
def code(c):
    if c.address not in number:
        rows = [[value(x) for x in row] for row in c.rows]
        number[c.address] = len(codes); codes.append([c.args, c.registers, rows])
    return number[c.address]
def case(c, args, fuel=10**5):
    sent.clear()
    try: end = ["value", run(c, args, fuel)]
    except Stop as s: end = [s.kind]
    if not end[0].startswith("out of"): cases.append([code(c), [value(a) for a in args], [[n, value(v)] for n, v in sent], end[0], *map(value, end[1:])])

def plain(r, made):
    return r.choice([None, True, False, 0, 1, 2, 3, -1, -7, 10, 97, 2**53, 2**53 + 1, -2**53 - 1, 55296, 1114111, 1114112, LIMIT, -LIMIT, LIMIT - 1, 2**40, "", "a", "xyz", "é\U0001f33f", "const", "return", "add", "nothing", r.randrange(-99, 99), *([r.choice(made)] * 3 if made else [])])
FLOATS = [0.5, -0.0, 0.0, 1.0, -2.5, 3.0, 2.0**53, 2.0**53 + 2, 1e308, -1e308, 5e-324, float("inf"), float("-inf"), float("nan"), 1 / 3]
def given(r, made):
    """An argument: as plain, and sometimes a float, which cannot be a constant yet."""
    return r.choice(FLOATS) if r.random() < .2 else plain(r, made)
def random_code(r, made):
    args = r.randrange(3); registers = args + r.randrange(1, 7); n = r.randrange(2, 14); rows = []
    ready = list(range(args)); some = lambda: r.choice(ready) if ready and r.random() < .93 else r.randrange(registers)
    for i in range(n - 1):
        k = r.random(); to = r.randrange(registers)
        if k < .32: row = ("const", to, plain(r, made))
        elif k < .37: row = ("copy", to, some())
        elif k < .39: row = ("self", to)
        elif k < .8:
            p = r.choice([*PRIMITIVES, "list.new", "append", "getitem", "setitem"]); arity = {"neg": 1, "len": 1, "ord": 1, "chr": 1, "slice": 3, "setitem": 3, "code.new": 3, "list.new": r.randrange(5), "fail": r.randrange(3)}.get(p, 2)
            row = ("do", to, p, *(some() for _ in range(arity if r.random() < .97 else r.randrange(5))))
        elif k < .87: row = ("call", to, r.randrange(args) if args and r.random() < .6 else some(), *(some() for _ in range(1 if r.random() < .7 else r.randrange(3))))
        elif k < .9: row = ("jump", r.randrange(n))
        elif k < .97: row = ("branch", some(), r.randrange(n), r.randrange(n))
        else: row = ("return", some())
        rows.append(row)
        if row[0] in ("const", "copy", "self", "do", "call"): ready.append(to)
    return make_code(args, registers, rows + [("return", some())])
def builder(r):
    """A Code that makes another with code.new, often a wrong one."""
    rows, n = [], r.randrange(1, 4); top = 0
    want = []
    for _ in range(n):
        op = r.choice(["const", "copy", "self", "do", "call", "jump", "branch", "return", "return", "fly"]); size = {"const": 2, "copy": 2, "self": 1, "do": 3, "call": 2, "jump": 1, "branch": 3}.get(op, 1)
        row = [op, *(r.choice([0, 0, 1, 2, 5, -1, True, "a", LIMIT]) for _ in range(size if r.random() < .9 else r.randrange(4)))]
        if op == "do" and len(row) > 2: row[2] = r.choice(["add", "len", "list.new", "nothing", 3])
        want.append(row)
    lists = []
    for row in want:
        for x in row: rows.append(("const", top, x)); top += 1
        rows.append(("do", top, "list.new", *range(top - len(row), top))); lists.append(top if r.random() < .97 else 0); top += 1
    for x in (r.choice([0, 0, 1, 2, -1, None]), r.choice([1, 2, 3, 0])): rows.append(("const", top, x)); top += 1
    rows += [("do", top, "list.new", *lists), ("do", top + 1, "code.new", top - 2, top - 1, top), ("return", top + 1)]
    return make_code(0, top + 2, rows)

EDGES = [None, True, False, 0, 1, 2, 3, 4, -1, LIMIT, LIMIT + 1, -LIMIT - 1, LIMIT - 1, -LIMIT, 1 - LIMIT, 2**62, "", "a", "xyz", make_code(0, 1, [("return", 0)]), ENDPOINTS[0]]
def edges():
    """Every primitive on the values where it could go wrong, and on the wrong number of them."""
    for p in PRIMITIVES:
        for n in range(4):
            c = make_code(n, n + 1, [("do", n, p, *range(n)), ("return", n)])
            for i in range(len(EDGES) ** n):
                args = [EDGES[i // len(EDGES) ** k % len(EDGES)] for k in range(n)]
                if n < 3 or type(args[0]) in (str, int) and type(args[1]) is int and type(args[2]) is int: case(c, args)

def talking(r, text):
    """The same program, whose last function also prints here and there."""
    first, last = text.split("def f1(a, b):"); out = []
    for line in last.split("\n"):
        if line.startswith("    ") and not line.endswith(":") and r.random() < .4: out.append(line[:len(line) - len(line.lstrip())] + r.choice(["out(a)", "out('here')", "out(len(q))"]))
        out.append(line)
    return first + "def f1(a, b, out):" + "\n".join(out)

if __name__ == "__main__":
    r = random.Random(int(sys.argv[1])); made = []; edges()
    for args in itertools.product(EDGES, repeat=2): case(make_code(2, 3, [("call", 2, 0, 1), ("return", 2)]), args)
    for n in (0, 2): case(make_code(1, 3, [("const", 1, 1), ("const", 2, 2), ("call", 1, 0, *range(1, n + 1)), ("return", 1)]), [ENDPOINTS[1]])
    for i in range(int(sys.argv[2])):
        c = builder(r) if i % 5 == 0 else random_code(r, made)
        if i % 5: made.append(c); made = made[-40:]
        case(c, [r.choice(ENDPOINTS) if r.random() < .4 else given(r, made) for _ in range(c.args if r.random() < .98 else r.randrange(4))])
    for _ in range(int(sys.argv[2]) // 40):
        text = Maker(r).program()
        case(compile(text), [r.randrange(-3, 9), r.randrange(-3, 9)]); case(compile(talking(r, text)), [r.randrange(-3, 9), r.randrange(-3, 9), ENDPOINTS[0]])
    source = (Path(sprigrun.__file__).parent / "compiler.sprig").read_text()
    case(compiler(), [source, False], 10**9); assert cases[-1][3] == "value"
    json.dump({"codes": codes, "cases": cases}, open(sys.argv[3], "w")); print(len(codes), "Codes,", len(cases), "runs")

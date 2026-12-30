"""The Rust runtime against the definition: how each run ends, what it gives and sends, the fuel it spent, the
space it had left, and what it says of texts that may not be Code objects. compare.py <seed> <how many>"""
import json, random, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "python" / "tests"), str(ROOT / "python" / "src"), str(ROOT / "python" / "tools")]
from make_cases import random_code, builder, plain, given, bits, talking
from programs import Maker
from sprigrun import runtime
from sprigrun.runtime import Code, Endpoint, Stop, quote, read, write, write_bundle
from sprigrun.sprig import load, Refused
from build import in_python
compile = in_python()["compile"]

def written(v):
    return "None" if v is None else str(v) if type(v) is bool else f"int {v}" if type(v) is int else f"float {bits(v):016x}" if type(v) is float else f"text {quote(v)}" if type(v) is str else f"code {v.address}"

def why(stop):
    return "fail " + " ".join(map(written, stop.why)) if type(stop.why) is tuple else stop.why or ""

out, want, seen = [], [], {}

def codes(*needed):
    parts = {}
    for code in needed:
        for part in write_bundle(code).split("\n\n"):
            parts.setdefault(part.rstrip("\n") + "\n")
    text = "\n".join(parts); out.append(f"codes {len(text.encode())}\n{text}\n")

def a_run(code, args, fuel, space):
    try: [written(a) for a in args if type(a) is not Endpoint][0:0]; "".join(a for a in args if type(a) is str).encode()
    except (UnicodeEncodeError, Stop): return
    if any(type(a) is int and abs(a) > runtime.LIMIT for a in args): return
    codes(code, *(a for a in args if type(a) is Code))
    ways, sent, lines = [], [], []
    for a in args:
        if type(a) is Endpoint:
            lines.append(f"endpoint {len(ways)}"); ways.append(lambda v, n=len(ways): sent.append(f"{n}:{written(v)}"))
        else: lines.append(written(a))
    out.append(f"run {fuel} {space} {len(args)}\n" + "".join(l + "\n" for l in lines) + f"program {code.address}\n")
    numbered = iter(range(len(ways)))
    values = [["endpoint", next(numbered)] if type(a) is Endpoint else runtime.tag(a) for a in args]
    m = runtime.SPRIG["run"](code.inner, values, runtime.CONFIG, fuel, space, ways)
    value = written(runtime.untag(m[1])) if m[0] == "value" else ""
    said = "" if m[0] == "value" else why(runtime.stopped(m, fuel))
    want.append(f"{m[0]}\t{value}\t{fuel - m[2]}\t{m[3]}\t{'|'.join(sent)}\t{said}"); seen[m[0]] = seen.get(m[0], 0) + 1

def a_text(text, known):
    try: data = text.encode()
    except UnicodeEncodeError: return
    out.append(f"read {len(data)}\n{text}\n")
    try: want.append(f"value\t{read(text, known).address}")
    except Stop as stop: want.append(f"{stop.kind}\t{why(stop)}")
    seen["texts"] = seen.get("texts", 0) + 1

SUMS = [compile(f"def f(a, b):\n    return {e}\n") for e in ("a + b", "a - b", "a * b", "a / b", "a < b", "a <= b", "a == b", "-a", "a / b * b - a", "(a + b) / (a - b)", "a // b", "a % b")]
r = random.Random(int(sys.argv[1])); n = int(sys.argv[2]); way = Endpoint(print); made = []
budget = lambda: (r.choice([10**5, 10**5, r.randrange(1, 80)]), r.choice([10**6, 10**6, r.randrange(1, 50)]))
cases = json.load(open(ROOT / "spec" / "cases.json"))
for case in cases["promised"] + cases["not_yet"]:
    try: a_run(load(case["source"]), [way if a == {"endpoint": True} else a for a in case["args"]], 10**6, 10**6)
    except (Refused, Stop): pass
PIECES = ["", " ", "  ", "0", "1", "9", "r", "-", "L", ":", '"', "\\", "u{", "}", "\n", "x", "\u00e9", "const", "do", "int ", "text ", "code ", "None", "99999999999999999999", "\\u{d800}", "\\u{61}", "\\u{110000}", "args", "add", "float 1.5"]
for i in range(n):
    c = random_code(r, made) if r.random() < .8 else builder(r); made.append(c); made[:] = made[-30:]
    a_run(c, [way if r.random() < .3 else given(r, made) for _ in range(c.args if r.random() < .97 else r.randrange(4))], *budget())
    if i % 4 == 0:
        inside = [row[2] for row in c.rows if row[0] == "const" and type(row[2]) is Code]; codes(*inside); text = write(c); a_text(text, inside)
        for _ in range(3):
            j = r.randrange(len(text)); a_text(text[:j] + r.choice(PIECES) + text[j + r.randrange(3):], inside)
for i in range(n // 20):
    text = Maker(r).program(); x = [r.randrange(-3, 9), r.randrange(-3, 9)]
    a_run(compile(text), x, *budget()); a_run(compile(talking(r, text)), x + [way], *budget())
from sprigrun.sprig import compiler
source = (ROOT / "python" / "src" / "sprigrun" / "compiler.sprig").read_text()
a_run(compiler(), [source, False], 10**9, 10**8)        # the compiler compiling itself
for _ in range(n // 4):                                  # arithmetic on numbers of every kind, floats among them
    f = lambda: r.choice([r.random() * 10.0 ** r.randrange(-320, 308), float(r.randrange(-9, 9)), -0.0, float("inf"), float("nan"), 2.0 ** r.randrange(-1074, 1024)]) * r.choice([1, -1])
    x = [r.choice([f(), f(), r.randrange(-99, 99), r.choice([2**53, 2**53 + 1, -2**53, "a", True, None])]) for _ in range(2)]
    a_run(SUMS[r.randrange(len(SUMS))], x, 10**4, 10**4)
with tempfile.NamedTemporaryFile("w", suffix=".cases", delete=False, encoding="utf-8", newline="") as f: f.write("".join(out))
t = time.time(); got = subprocess.run([str(ROOT / "rust" / "target" / "release" / "check"), f.name], capture_output=True, text=True, encoding="utf-8")
if got.returncode: print(got.stderr[-600:]); raise SystemExit(1)
got = got.stdout.split("\n")[:-1]; t = time.time() - t
different = [(i, w, g) for i, (w, g) in enumerate(zip(want, got)) if w != g]
print(seen, f"| {len(want)} lines, {len(got)} from Rust in {t:.2f}s | {len(different)} different")
for i, w, g in different[:3]: print(" the definition:", repr(w)[:300], "\n Rust:          ", repr(g)[:300])
raise SystemExit(1 if different or len(want) != len(got) else 0)

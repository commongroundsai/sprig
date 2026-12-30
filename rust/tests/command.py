"""The `sprig` command in Rust against `sprigrun` in Python: the same programs and arguments, the same output."""
import subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
RUST = [str(ROOT / "rust" / "target" / "release" / "sprig")]
PYTHON = [sys.executable, "-m", "sprigrun"]
ENV = {"PYTHONPATH": str(ROOT / "python" / "src"), "PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"}
def both(*words):
    a = subprocess.run(PYTHON + list(words), capture_output=True, text=True, env=ENV)
    b = subprocess.run(RUST + list(words), capture_output=True, text=True)
    same = (a.returncode, a.stdout, a.stderr.replace("sprigrun: ", "sprig: ")) == (b.returncode, b.stdout, b.stderr)
    if not same: print("DIFFERENT", words, "\n Python:", a.returncode, repr(a.stdout[-300:]), repr(a.stderr[-300:]), "\n Rust:  ", b.returncode, repr(b.stdout[-300:]), repr(b.stderr[-300:]))
    return same
folder = Path(tempfile.mkdtemp()); n = bad = 0
def file(name, text): (folder / name).write_text(text, encoding="utf-8"); return str(folder / name)
examples = ROOT / "python" / "examples"
cases = [("-e", "7 / 2"), ("-e", "1 / 10 + 2 / 10"), ("-e", "1 / 3 * 30000000000000000"), ("-e", "-(0 / 1)"), ("-e", "1 / 2 / 1024 / 1024"), ("-e", "1 / 0"), ("-e", "9007199254740993 / 1"), ("-e", "1 / 2 // 1"),
         (file("mean.sprig", "def mean(print, a, b):\n    print((a + b) / 2)\n    return a / b\n"), "3", "4"),
         (str(examples / "hello.sprig"), "you"), (str(examples / "hello.sprig"),), (str(examples / "claims.sprig"), "7"), ("-e", "2 * (3 + 4)"), ("--eval", "2 * (3 + 4)"), ("eval", "1 + 2"), ("-e",), ("-e", "1", "2"), ("-e", "'a' + chr(233)"), ("-e", "1 // 0"), ("-e", "1 +"),
         ("--compile", str(examples / "hello.sprig")), ("compile", str(examples / "hello.sprig")), ("--fuel", "50", file("loop.sprig", "def f():\n    while True:\n        pass\n")), ("--space", "20", file("deep.sprig", "def f(n):\n    return f(n + 1) + 1\n"), "0"),
         (file("for.sprig", "def f(n):\n    for i in n:\n        pass\n"), "1"), (file("say.sprig", "def f(print, a, b):\n    print(a)\n    print(b)\n    print('\u202e hidden \x07')\n    return [a] == 1\n"), "12", "-007"),
         (file("fib.sprig", "def fib(n):\n    if n < 2:\n        return n\n    return fib(n - 1) + fib(n - 2)\n"), "20"), (file("assert.sprig", "def f(a):\n    assert a < 3, 'too big'\n    return a\n"), "5"),
         (file("big.sprig", "def f(a):\n    return a\n"), "99999999999999999999"), (file("text.sprig", "def f(a):\n    return a + '!'\n"), "h\u00e9"), (file("none.sprig", "def f():\n    return None\n"),), (file("code.sprig", "def g():\n    return 1\n\ndef f():\n    return g\n"),)]
compiled = subprocess.run(RUST + ["--compile", str(examples / "hello.sprig")], capture_output=True, text=True).stdout
cases.append((file("hello.code", compiled), "again"))
for words in cases:
    n += 1; bad += not both(*words)
print(n, "commands,", bad, "different"); raise SystemExit(1 if bad else 0)

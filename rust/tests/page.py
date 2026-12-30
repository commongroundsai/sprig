"""The runtime as WebAssembly, run by Node, against `sprigrun` in Python: the same programs, the same words on the terminal."""
import json, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
WASM = ROOT / "rust" / "target" / "wasm32-unknown-unknown" / "release" / "sprig_runtime.wasm"
ENV = {"PYTHONPATH": str(ROOT / "python" / "src"), "PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"}
folder = Path(tempfile.mkdtemp()); hello = (ROOT / "python" / "examples" / "hello.sprig").read_text()
cases = [("eval", [], "7 / 2"), ("eval", [], "1 / 10 + 2 / 10"), ("eval", [], "1 / 0"), ("run", ["3", "4"], "def mean(print, a, b):\n    print((a + b) / 2)\n    return a / b\n"),
         ("run", ["you"], hello), ("run", [], hello), ("eval", [], "2 * (3 + 4)"), ("eval", [], "1 // 0"), ("eval", [], "1 +"), ("compile", [], hello),
         ("run", ["1"], "def f(n):\n    for i in n:\n        pass\n"), ("run", ["12", "-007"], "def f(print, a, b):\n    print(a)\n    print(b)\n    print('\u202e hidden \x07')\n    return [a] == 1\n"),
         ("run", ["20"], "def fib(n):\n    if n < 2:\n        return n\n    return fib(n - 1) + fib(n - 2)\n"), ("run", ["5"], "def f(a):\n    assert a < 3, 'too big'\n    return a\n"),
         ("run", ["h\u00e9"], "def f(a):\n    return a + '!'\n"), ("run", [], "def f():\n    while True:\n        pass\n"), ("run", ["0"], "def f(n):\n    return f(n + 1) + 1\n")]
requests, want = [], []
for kind, words, source in cases:
    requests.append("\n".join([kind, "100000000", "10000000", str(len(words)), *words, source]))
    if kind == "eval": command = ["eval", source]
    else:
        (folder / "p.sprig").write_text(source, encoding="utf-8"); command = (["compile"] if kind == "compile" else []) + [str(folder / "p.sprig"), *words]
    done = subprocess.run([sys.executable, "-m", "sprigrun", *command], capture_output=True, text=True, env=ENV)
    want.append(("error\n" if done.returncode else "ok\n") + done.stdout + done.stderr.replace("sprigrun: ", "sprig: "))
(folder / "requests.json").write_text(json.dumps(requests))
got = json.loads(subprocess.run(["node", str(ROOT / "rust" / "tests" / "page.mjs"), str(WASM), str(folder / "requests.json")], capture_output=True, text=True, check=True).stdout)
bad = [(w, g) for w, g in zip(want, got) if w != g]
for w, g in bad[:3]: print("DIFFERENT\n Python:", repr(w[-300:]), "\n the page:", repr(g[-300:]))
print(len(want), "requests,", len(bad), "different;", f"{WASM.stat().st_size:,} bytes of WebAssembly"); raise SystemExit(1 if bad else 0)

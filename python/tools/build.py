"""Writes src/sprigrun/compiler.code from compiler.sprig. Python runs the compiler the first time, because it is also Python."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(HERE))
from sprigrun.runtime import error, make_code, run, write_bundle  # noqa: E402

SOURCE = (HERE / "sprigrun" / "compiler.sprig").read_text(encoding="ascii")


def in_python(source=SOURCE):
    """The functions of a Sprig source, run by Python."""
    space = dict(code_new=lambda a, r, rows: make_code(a, r, [tuple(x) for x in rows]), fail=lambda *why: error(why))
    exec(compile(source, "compiler.sprig", "exec"), space)
    return space


if __name__ == "__main__":
    first = in_python()["sprig"](SOURCE, False)
    assert run(first, [SOURCE, False], 10**9, 10**8) == first, "the compiler does not make itself"
    (HERE / "sprigrun" / "compiler.code").write_text(write_bundle(first), encoding="ascii")
    print(first.address)

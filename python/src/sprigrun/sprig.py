"""Sprig source to Code, by the compiler that ships here as a Code itself."""
from functools import cache
from importlib.resources import files

from .runtime import HEADER, Endpoint, Stop, quote, read_bundle, run


@cache
def compiler():
    return read_bundle(files(__package__).joinpath("compiler.code").read_text(encoding="ascii"))


class Refused(Exception):
    """This version of Sprig does not read this source. A later one may."""


def compile(source, single=False):
    """The Code of the last function in a source, or of a single expression."""
    try:
        return run(compiler(), [source, single], fuel=10**9, space=10**8)
    except Stop as stop:
        if stop.kind != "error" or type(stop.why) is not tuple:
            raise Refused(f"{stop.kind}: {stop.why}") from None
        *words, at = stop.why
        line = source.count("\n", 0, at) + 1
        column = at - (source.rfind("\n", 0, at) + 1) + 1
        raise Refused(" ".join(map(str, words)) + f" (line {line}, column {column})") from None


def load(text, single=False):
    """A Code from either of its two forms: Sprig source, or the text of a Code."""
    return read_bundle(text) if text.startswith(HEADER + "\n") else compile(text, single)


def show(value):
    return quote(value) if type(value) is str else f"code {value.address}" if hasattr(value, "address") else str(value)


def stdio(write):
    """The endpoint that prints. Invisible characters are written as escapes, since the program may be a stranger's."""
    def visible(char):
        n = ord(char)
        hidden = n < 32 and char not in "\t\n" or 126 < n < 160 or n in (173, 1564, 8206, 8207, 65279) or 8231 < n < 8239 or 8293 < n < 8298
        return "\\u{%x}" % n if hidden else char
    return Endpoint(lambda value: write("".join(map(visible, str(value))) + "\n"))

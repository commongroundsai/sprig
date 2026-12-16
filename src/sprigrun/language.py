"""Sprig 0.1: read one expression, then work it out. The definition is spec/0.1.md.

Nothing here depends on the host Python's parser, its Unicode tables or its repr,
so a program means the same thing whichever Python runs this. No source reaches
eval, exec or the bytecode compiler.
"""

from . import SprigError

HEADER = "#!sprig.run/spec/sprig/0.1"
MAX_SOURCE_BYTES = 8192
MAX_STRING_BYTES = 4096
MAX_INTEGER = 2**63 - 1
MAX_PARENTHESES = 32

DIGITS = frozenset("0123456789")
LETTERS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_")
CONSTANTS = {"True": True, "False": False, "None": None}
WORDS = frozenset(CONSTANTS) | {"and", "or", "not", "if", "else"}
SYMBOLS = ("//", "==", "!=", "<=", ">=", "<", ">", "+", "-", "*", "%", "(", ")")
COMPARISONS = frozenset(("==", "!=", "<", "<=", ">", ">="))
ESCAPES = {"\\": "\\", "'": "'", '"': '"', "n": "\n", "r": "\r", "t": "\t"}
HEX_ESCAPES = {"x": 2, "u": 4, "U": 8}
# Invisible, or able to reorder the text around them. Written as escapes, in source and in results.
HIDDEN = frozenset(
    [*range(0x00, 0x20), *range(0x7F, 0xA0), 0xAD, 0x61C, 0x200E, 0x200F, 0x2028, 0x2029, 0xFEFF, *range(0x202A, 0x202F), *range(0x2066, 0x206A)]
)


def evaluate(source: str):
    return _value(_Parser(_tokens(source)).whole())


def show(value) -> str:
    """Write a result so that it reads back as the same Sprig value."""
    if type(value) is not str:
        return str(value)
    quote = '"' if "'" in value and '"' not in value else "'"
    out = [quote]
    for char in value:
        code = ord(char)
        if char in ("\\", quote):
            out.append("\\" + char)
        elif char in "\n\r\t":
            out.append({"\n": "\\n", "\r": "\\r", "\t": "\\t"}[char])
        elif code in HIDDEN:
            out.append("\\x%02x" % code if code < 0x100 else "\\u%04x" % code)
        else:
            out.append(char)
    return "".join(out) + quote


# Reading: characters to tokens. A token is (kind, value, position).

def _tokens(source):
    try:
        size = len(source.encode("utf-8"))
    except UnicodeError:
        raise SprigError("source must be UTF-8") from None
    if size > MAX_SOURCE_BYTES:
        raise SprigError("Sprig 0.1 expressions are limited to 8192 UTF-8 bytes")
    at = 0
    if source.startswith("#!"):
        if source.split("\n", 1)[0].rstrip("\r") != HEADER:
            raise SprigError("unsupported language header; expected " + HEADER)
        at = len(HEADER)
    tokens, depth, ended = [], 0, False
    while at < len(source):
        char, start = source[at], at
        if char in " \t":
            at += 1
            continue
        if char == "\n" or source.startswith("\r\n", at):
            at += 1 if char == "\n" else 2
            ended = ended or (depth == 0 and bool(tokens))      # the line with the expression is over
            continue
        if char == "#":
            if source.startswith("#!", at):
                raise SprigError(f"a #! line must come first (at character {start})")
            while at < len(source) and source[at] != "\n" and not source.startswith("\r\n", at):
                _plain(source, at)
                at += 1
            continue
        if ended:
            raise SprigError(f"one expression only; use parentheses to go over several lines (at character {start})")
        if char in DIGITS:
            while at < len(source) and source[at] in DIGITS:
                at += 1
            text = source[start:at]
            if at < len(source) and (source[at] in LETTERS or source[at] == "."):
                raise SprigError(f"numbers are plain decimal integers (at character {start})")
            if len(text) > 1 and text[0] == "0":
                raise SprigError(f"a number cannot begin with 0 (at character {start})")
            if len(text) > 19 or int(text) > MAX_INTEGER:
                raise SprigError("integer exceeds the 63-bit magnitude limit")
            tokens.append(("value", int(text), start))
        elif char in LETTERS:
            while at < len(source) and (source[at] in LETTERS or source[at] in DIGITS):
                at += 1
            text = source[start:at]
            if text not in WORDS:
                raise SprigError(f"Sprig 0.1 has no {text!a} (at character {start})")
            tokens.append(("value", CONSTANTS[text], start) if text in CONSTANTS else (text, None, start))
        elif char in "'\"":
            text, at = _string(source, at)
            tokens.append(("value", text, start))
        else:
            symbol = next((s for s in SYMBOLS if source.startswith(s, at)), None)
            if symbol is None:
                raise SprigError(f"Sprig 0.1 has no {char!a} (at character {start})")
            at += len(symbol)
            depth += (symbol == "(") - (symbol == ")")
            if depth > MAX_PARENTHESES:
                raise SprigError(f"more than {MAX_PARENTHESES} nested parentheses")
            tokens.append((symbol, None, start))
    tokens.append(("end", None, len(source)))
    return tokens


def _plain(source, at):
    if ord(source[at]) in HIDDEN and source[at] != "\t":
        raise SprigError(f"hidden character in source; write it as an escape (at character {at})")


def _string(source, at):
    quote, out, start = source[at], [], at
    at += 1
    while True:
        if at >= len(source) or source[at] in "\r\n":
            raise SprigError(f"string has no closing quote on its line (at character {start})")
        char = source[at]
        if char == quote:
            break
        _plain(source, at)
        if char != "\\":
            out.append(char)
            at += 1
            continue
        kind = source[at + 1 : at + 2]
        if kind in ESCAPES and kind:
            out.append(ESCAPES[kind])
            at += 2
            continue
        width = HEX_ESCAPES.get(kind)
        digits = source[at + 2 : at + 2 + (width or 0)]
        if width is None or len(digits) != width or any(d not in "0123456789abcdefABCDEF" for d in digits):
            raise SprigError(f"Sprig 0.1 has no such escape in a string (at character {at})")
        code = int(digits, 16)
        if code > 0x10FFFF or 0xD800 <= code < 0xE000:
            raise SprigError(f"not a Unicode character (at character {at})")
        out.append(chr(code))
        at += 2 + width
    text = "".join(out)
    if len(text.encode("utf-8")) > MAX_STRING_BYTES:
        raise SprigError("string exceeds 4096 UTF-8 bytes")
    if source[at + 1 : at + 2] in ("'", '"'):
        raise SprigError(f"two strings side by side; join them with + (at character {at + 1})")
    return text, at + 1


# Reading: tokens to a tree. Runs of one kind of operator stay flat, so only parentheses nest.
#   ("value", v)  ("choice", [(value, test), ...], otherwise)  ("or"/"and", [items])  ("not", count, item)
#   ("compare", first, [(op, item), ...])  ("chain", first, [(op, item), ...])  ("sign", "+-...", item)

class _Parser:
    def __init__(self, tokens):
        self.tokens, self.at = tokens, 0

    @property
    def kind(self):
        return self.tokens[self.at][0]

    def take(self):
        self.at += 1
        return self.tokens[self.at - 1][0]

    def whole(self):
        tree = self.choice()
        if self.kind != "end":
            self.fail()
        return tree

    def fail(self):
        raise SprigError(f"expected one Sprig 0.1 expression (at character {self.tokens[self.at][2]})")

    def choice(self):
        value, options = self.either(), []
        while self.kind == "if":
            self.take()
            test = self.either()
            if self.kind != "else":
                self.fail()
            self.take()
            options.append((value, test))
            value = self.either()
        return ("choice", options, value) if options else value

    def either(self):
        return self.joined("or", lambda: self.joined("and", self.negated))

    def joined(self, word, item):
        items = [item()]
        while self.kind == word:
            self.take()
            items.append(item())
        return (word, items) if len(items) > 1 else items[0]

    def negated(self):
        count = 0
        while self.kind == "not":
            self.take()
            count += 1
        item = self.run("compare", COMPARISONS, self.total)
        return ("not", count, item) if count else item

    def total(self):
        return self.run("chain", ("+", "-"), lambda: self.run("chain", ("*", "//", "%"), self.signed))

    def run(self, name, symbols, item):
        first, rest = item(), []
        while self.kind in symbols:
            rest.append((self.take(), item()))
        return (name, first, rest) if rest else first

    def signed(self):
        signs = []
        while self.kind in ("+", "-"):
            signs.append(self.take())
        item = self.atom()
        return ("sign", signs, item) if signs else item

    def atom(self):
        kind, value, _ = self.tokens[self.at]
        if kind == "value":
            self.take()
            return ("value", value)
        if kind != "(":
            self.fail()
        self.take()
        tree = self.choice()
        if self.kind != ")":
            self.fail()
        self.take()
        return tree


# Working it out.

def _value(tree):
    kind = tree[0]
    if kind == "value":
        return tree[1]
    if kind == "choice":
        for value, test in tree[1]:
            if _value(test):
                return _value(value)
        return _value(tree[2])
    if kind in ("or", "and"):
        for item in tree[1]:
            result = _value(item)
            if bool(result) == (kind == "or"):
                break
        return result
    if kind == "not":
        result = bool(_value(tree[2]))
        return not result if tree[1] % 2 else result
    if kind == "sign":
        result = _value(tree[2])
        for sign in reversed(tree[1]):
            if type(result) is not int:
                raise SprigError("unary arithmetic requires an integer")
            result = -result if sign == "-" else result
        return result
    left = _value(tree[1])
    for op, item in tree[2]:
        right = _value(item)
        if kind == "chain":
            left = _arithmetic(op, left, right)
        elif not _compare(op, left, right):
            return False
        else:
            left = right
    return left if kind == "chain" else True


def _compare(op, left, right):
    if op in ("==", "!="):
        return (left == right) == (op == "==")
    if type(left) is not type(right) or type(left) not in (int, str):
        raise SprigError("ordering requires two integers or two strings")
    return {"<": left < right, "<=": left <= right, ">": left > right, ">=": left >= right}[op]


def _arithmetic(op, left, right):
    if op == "+" and type(left) is str and type(right) is str:
        return _string_of(left, 1, right)
    if op == "*" and (type(left), type(right)) in ((str, int), (int, str)):
        text, times = (left, right) if type(left) is str else (right, left)
        return _string_of(text, max(0, times), "") if text else ""
    if type(left) is not int or type(right) is not int:
        raise SprigError("arithmetic requires integers (or string + / *)")
    if op in ("//", "%") and right == 0:
        raise SprigError("division by zero")
    result = {"+": int.__add__, "-": int.__sub__, "*": int.__mul__, "//": int.__floordiv__, "%": int.__mod__}[op](left, right)
    if abs(result) > MAX_INTEGER:
        raise SprigError("integer exceeds the 63-bit magnitude limit")
    return result


def _string_of(text, times, more):
    if len(text.encode("utf-8")) * times + len(more.encode("utf-8")) > MAX_STRING_BYTES:
        raise SprigError("string exceeds 4096 UTF-8 bytes")
    return text * times + more

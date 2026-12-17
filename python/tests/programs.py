"""Random programs in the part of Sprig that the seed compiles."""

class Maker:
    """Functions of two integers, with loops that end, lists, and every kind of expression."""
    def __init__(s, r): s.r, s.names, s.loops = r, ["a", "b"], 0
    def int(s, d):
        r = s.r
        if d == 0 or r.random() < .25: return r.choice([*s.names, "0", "1", "2", "3", "7", "-1", "len(q)", "(a)"])
        x = lambda: s.int(d - 1)
        return r.choice([lambda: f"{x()} {r.choice(['+', '-', '*', '//', '%'])} {x()}", lambda: f"({x()} {r.choice('+-*')} {x()}) {r.choice(['*', '%', '-'])} {x()}", lambda: f"-{x()}", lambda: f"q[{x()}]", lambda: f"q[{r.choice('012')}]",
                         lambda: f"f0({x()}, {x()})" if s.k else x(), lambda: f"len([{x()}, {x()}])", lambda: f"[{x()}, {x()}][{r.choice('01')}]", lambda: f"- -{x()}", lambda: f"ord(t[{r.choice('012')}])", lambda: f"len(t[{r.choice('01')}:{r.choice('23')}])"])()
    def test(s, d):
        r = s.r; x = lambda: s.test(d - 1)
        if d == 0 or r.random() < .4: return f"{s.int(1)} {r.choice(['<', '>', '<=', '>=', '==', '!='])} {s.int(1)}"
        return r.choice([lambda: f"{x()} and {x()}", lambda: f"{x()} or {x()}", lambda: f"not {x()}", lambda: f"({x()})", lambda: r.choice(["True", "False"]), lambda: f"({x()}) == ({x()})", lambda: f"t[0] == {r.choice(['t[1]', chr(39) + 'x' + chr(39)])}"])()
    def body(s, d, pad):
        r, out = s.r, []
        for _ in range(r.randrange(1, 4)):
            k = r.random()
            if k < .35 or d == 0:
                v = r.choice(["a", "b", "c", "d"]); out.append(f"{pad}{v} = {s.int(2)}"); s.names = sorted({*s.names, v}) if r.random() < .9 else s.names
            elif k < .45: out.append(f"{pad}q[{s.int(1)}] = {s.int(2)}")
            elif k < .5: out.append(f"{pad}q.append({s.int(2)})")
            elif k < .55: out.append(f"{pad}e = {s.test(2)}\n{pad}if e:\n{pad}    a = a + 1")
            elif k < .6: out.append(f"{pad}return {s.int(2)}")
            elif k < .63: out.append(f"{pad}assert {s.test(2)}" + r.choice(["", ", 'why'", f", {s.int(1)}"]))
            elif k < .85:
                had = s.names; t = f"{pad}if {s.test(2)}:\n" + s.body(d - 1, pad + "    ")
                if r.random() < .4: t += f"\n{pad}elif {s.test(1)}:\n" + s.body(d - 1, pad + "    ")
                if r.random() < .6: t += f"\n{pad}else:\n" + s.body(d - 1, pad + "    ")
                if r.random() < .8: s.names = had
                out.append(t)
            else:
                s.loops += 1; i = f"i{s.loops}"; had = s.names; out.append(f"{pad}{i} = 0\n{pad}while {i} < {r.randrange(1, 5)} and {s.test(1)}:\n{pad}    {i} = {i} + 1\n" + s.body(d - 1, pad + "    ")); s.names = had
        return "\n".join(out)
    def program(s):
        out = []
        for s.k in range(2):
            s.names = ["a", "b"]; out.append(f"def f{s.k}(a, b):  # {s.k}\n    q = [a, b, 5]\n    t = 'xyz'\n" + s.body(2, "    ") + f"\n    return {s.int(2)}\n")
        return "\n".join(out)

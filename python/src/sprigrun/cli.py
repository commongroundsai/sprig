import argparse
import os
import sys

from . import SprigError, __version__
from .fuzz import fuzz
from .runtime import Stop, run, write_bundle
from .source import DEFAULT_ORIGIN, address, fetch, is_reference, read_local, source_text, verify
from .sprig import Refused, load, show, stdio


# These were commands in 0.1.0a1. Each has become a flag, or is no longer needed.
WAS = {"eval": "-e", "compile": "--compile", "fetch": "--fetch", "hash": "--hash", "verify": "--verify"}
USAGE = """sprigrun FILE [arguments]           run a program: Sprig source, or a Code object
       sprigrun REFERENCE [arguments]      fetch a program from a server, check it, and run it
       sprigrun -e EXPRESSION              work out one expression
       sprigrun --fuzz FILE                try every function on many inputs
       sprigrun --compile FILE             write the Code object of a source
       sprigrun --hash FILE                print the address of a source: its hash and length
       sprigrun --verify ADDRESS FILE      check a file against an address
       sprigrun --fetch REFERENCE -o FILE  fetch and check a source, and save it without running it"""


def given(word):
    digits = word.removeprefix("-")
    return int(word) if digits.isascii() and digits.isdigit() and str(int(digits)) == digits else word


def program(text, args):
    """The last function in the file gets the arguments, after print if it takes one more. What it returns is shown, unless it is None."""
    code, words = load(text), [given(word) for word in args.arguments]
    if code.args == len(words) + 1:
        words.insert(0, stdio(sys.stdout.write))
    value = run(code, words, args.fuel, args.space)
    if value is not None:
        print(show(value))


def parser():
    root = argparse.ArgumentParser(usage=USAGE, description="The seed of Sprig: a small language, its compiler written in itself, and the runtime that runs it. A REFERENCE is a URL, an address (a hash, _, and a length), or a path under /sea/, /grove/ or /plot/; anything else is a file here.")
    root.add_argument("--version", action="version", version="sprigrun " + __version__)
    root.add_argument("target", metavar="FILE or REFERENCE")
    root.add_argument("arguments", nargs="*", help="given to the program, after print if it takes one more; decimal integers are integers, the rest is text")
    one = root.add_mutually_exclusive_group()
    one.add_argument("--fuzz", action="store_true", help="try every function in the file on many inputs, looking for one that makes it fail")
    one.add_argument("--compile", action="store_true", help="write the Code object of a Sprig source to standard output")
    one.add_argument("--hash", action="store_true", help="print the exact UTF-8 source's hash_length")
    one.add_argument("--verify", action="store_true", help="verify a file's exact hash and byte length")
    one.add_argument("--fetch", action="store_true", help="fetch and verify remote source, without running it")
    root.add_argument("-o", "--output", help="with --fetch, the new file to create; never overwrites")
    root.add_argument("--origin", default=DEFAULT_ORIGIN, help="the server asked for a reference that is not a URL (default: %(default)s)")
    root.add_argument("--tries", type=int, default=1000, help="with --fuzz, how often each function has to hold (default: %(default)s)")
    root.add_argument("--seed", type=int, default=0, help="with --fuzz, for other inputs")
    root.add_argument("--fuel", type=int, default=10**8, help="how much it may do (default: %(default)s)")
    root.add_argument("--space", type=int, default=10**7, help="how many values it may hold (default: %(default)s)")
    return root


def main(argv=None):
    words = list(sys.argv[1:] if argv is None else argv)
    expression = args = None
    if words and words[0] in ("-e", "--eval"):
        # `sprigrun -e EXPRESSION` works out one expression, as `python -c` and `node -e` do.
        if len(words) != 2:
            print("sprigrun: -e takes one expression, in quotes", file=sys.stderr)
            return 2
        expression = words[1]
    elif len(words) >= 2 and words[0] in WAS and not os.path.exists(words[0]):
        print(f"sprigrun: the word {words[0]} has become {WAS[words[0]]}", file=sys.stderr)
        return 2
    elif len(words) >= 2 and words[0] in ("run", "run-ref") and not os.path.exists(words[0]):
        print(f"sprigrun: the word {words[0]} is no longer needed: give the file or the reference itself", file=sys.stderr)
        return 2
    else:
        args = parser().parse_args(words)
    try:
        if expression is not None:
            print(show(run(load(expression, single=True))))
            return 0
        extra = len(args.arguments)
        if args.verify:
            if extra != 1:
                raise SprigError("--verify takes an address and a file")
            verify(args.target, read_local(args.arguments[0]))
            print(args.target)
        elif (args.fuzz or args.compile or args.hash or args.fetch) and extra:
            raise SprigError("that takes one name and no arguments")
        elif args.fetch:
            if not args.output:
                raise SprigError("--fetch needs -o and the name of a new file")
            source = fetch(args.target, args.origin)
            print("verified " + source.address, file=sys.stderr)
            with open(args.output, "xb") as target:
                target.write(source.data)
        elif args.fuzz:
            return 0 if fuzz(source_text(read_local(args.target)), args.tries, args.seed) else 1
        elif args.compile:
            print(write_bundle(load(source_text(read_local(args.target)))), end="")
        elif args.hash:
            print(address(read_local(args.target)))
        elif is_reference(args.target):
            source = fetch(args.target, args.origin)
            print("verified " + source.address, file=sys.stderr)
            program(source_text(source.data), args)
        else:
            program(source_text(read_local(args.target)), args)
        return 0
    except Refused as error:
        print("sprigrun: not Sprig yet: " + str(error), file=sys.stderr)
    except Stop as stop:
        why = " ".join(map(str, stop.why)) if type(stop.why) is tuple else stop.why
        print(f"sprigrun: the program stopped: {stop.kind}" + (f": {why}" if why else ""), file=sys.stderr)
    except SprigError as error:
        print("sprigrun: " + str(error), file=sys.stderr)
    except OSError:
        print("sprigrun: file or connection operation failed (output files must be new)", file=sys.stderr)
    return 1

import argparse
import os
import sys

from . import SprigError, __version__
from .fuzz import fuzz
from .runtime import Stop, run, write_bundle
from .source import DEFAULT_ORIGIN, address, fetch, read_local, source_text, verify
from .sprig import Refused, load, show, stdio


COMMANDS = ("run", "compile", "fetch", "run-ref", "hash", "verify")


def runs(command):
    command.add_argument("arguments", nargs="*", help="given to the program, after print if it takes one more; decimal integers are integers, the rest is text")
    command.add_argument("--fuel", type=int, default=10**8, help="how much it may do (default: %(default)s)")
    command.add_argument("--space", type=int, default=10**7, help="how many values it may hold (default: %(default)s)")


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
    root = argparse.ArgumentParser(usage="sprigrun FILE [arguments]\n       sprigrun -e EXPRESSION\n       sprigrun --fuzz FILE\n       sprigrun COMMAND ...", description="The seed of Sprig: a small language, its compiler written in itself, and verified sources. With a file, runs it.")
    root.add_argument("--version", action="version", version="sprigrun " + __version__)
    commands = root.add_subparsers(dest="command", required=True)
    local = commands.add_parser("run", help="run a program: Sprig source, or a Code object")
    local.add_argument("file")
    local.add_argument("--fuzz", action="store_true", help="try every function in the file on many inputs, looking for one that makes it fail")
    local.add_argument("--tries", type=int, default=1000, help="with --fuzz, how often each function has to hold (default: %(default)s)")
    local.add_argument("--seed", type=int, default=0, help="with --fuzz, for other inputs")
    code = commands.add_parser("compile", help="write the Code object of a Sprig source to standard output")
    code.add_argument("file")
    for name, help_text in (("fetch", "fetch and verify remote source"), ("run-ref", "fetch, verify, and run a remote source")):
        remote = commands.add_parser(name, help=help_text)
        remote.add_argument("reference", help="hash_length, fixed publication path, or full URL")
        remote.add_argument("--origin", default=DEFAULT_ORIGIN, help="server origin (default: %(default)s)")
        if name == "fetch":
            remote.add_argument("-o", "--output", required=True, help="new file to create; never overwrites")
        if name == "run-ref":
            runs(remote)
    runs(local)
    digest = commands.add_parser("hash", help="print the exact UTF-8 source's hash_length")
    digest.add_argument("file")
    check = commands.add_parser("verify", help="verify a file's exact hash and byte length")
    check.add_argument("address")
    check.add_argument("file")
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
    elif len(words) == 2 and words[0] == "eval" and not os.path.exists("eval"):
        print("sprigrun: the word eval has become -e", file=sys.stderr)        # it was a command in 0.1.0a1
        return 2
    else:
        if words and words[0] not in COMMANDS and words[0] not in ("-h", "--help", "--version"):
            words.insert(0, "run")
        args = parser().parse_args(words)
    try:
        if expression is not None:
            print(show(run(load(expression, single=True))))
        elif args.command == "run" and args.fuzz:
            return 0 if fuzz(source_text(read_local(args.file)), args.tries, args.seed) else 1
        elif args.command == "run":
            program(source_text(read_local(args.file)), args)
        elif args.command == "compile":
            print(write_bundle(load(source_text(read_local(args.file)))), end="")
        elif args.command == "hash":
            print(address(read_local(args.file)))
        elif args.command == "verify":
            verify(args.address, read_local(args.file))
            print(args.address)
        else:
            source = fetch(args.reference, args.origin)
            print("verified " + source.address, file=sys.stderr)
            if args.command == "run-ref":
                program(source_text(source.data), args)
            else:
                with open(args.output, "xb") as target:
                    target.write(source.data)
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

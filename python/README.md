# sprigrun — the seed of Sprig

`sprigrun` runs Sprig, a small language with Python's syntax. It contains a runtime, and Sprig's own compiler, which is written in Sprig and compiles itself. It also fetches programs by their hash. It has no dependencies.

This is an alpha until 6 February 2027. Until then, anything may change.

## Install and try it

```sh
python3 -m pip install sprigrun
sprigrun -e '1 + 2'
```

That prints `3`. Python 3.10 or newer is enough; nothing else is needed. `python3 -m sprigrun` works too.

A program is a file of functions, and the last one is run. Save this as `hello.sprig`:

```python
def hello(print, name):
    print("hello")
    print(name)
```

```sh
sprigrun hello.sprig you
```

That prints `hello` and `you`. The program can reach outside only through what it is given: here, a way to print.

## A small server to explore locally

The wheel and source release include a standalone **Python test server**. In the
environment where you installed the package, start it in one terminal:

```sh
python -m sprigrun.testserver
```

It serves a small program at `http://127.0.0.1:8789`, prints its hash address and
publication name, and lists its paths at `/`. In another terminal:

```sh
sprigrun /grove/hello.0 --origin http://127.0.0.1:8789
```

That prints `hello from a small server`. The `--origin` matters: without it, `sprigrun` asks `https://sprig.run`, and not the server on your machine. You can also give the printed `hash_length` in place of the name, or use either with `--fetch`. To serve your own source under a fixed name:

```sh
python -m sprigrun.testserver example.sprig --name /grove/example.0 --port 8790
```

Use `--port 0` to choose an available port.
The server binds only to `127.0.0.1` and stops with Ctrl+C. It keeps exact bytes in
memory, serves `GET`/`HEAD`, and rejects HTTP writes. Nothing persists after exit.
It implements the runner's read contract, without accounts, signatures, quotas,
or any dependency on Cloudflare or the hosting repository. It is for local
testing; it is not a deployment server.

Tests can also use it directly:

```python
from sprigrun.source import fetch
from sprigrun.testserver import TestServer

with TestServer() as server:  # loopback, automatically chosen port
    digest = server.add_source(b"1 + 2\n", "/grove/sum.0")
    assert fetch("/grove/sum.0", server.origin).address == digest
```

Seed sources before sending requests. Multiple names can refer to the same blob;
a name cannot be reassigned to different bytes. The fixture's `routes` mapping
also permits deliberate response overrides for testing corrupt hashes, excessive
bodies, redirects and other client rejection paths.

## Files, references and servers

```sh
sprigrun hello.sprig                                  # a file here
sprigrun /grove/hello.0                               # a publication, by its name
sprigrun HASH_LENGTH                                  # exact bytes, by their address
sprigrun https://another.example/plot/alice.0/fern.7  # a full URL
sprigrun --fetch /grove/hello.0 -o downloaded.sprig   # the same references, saved and not run
sprigrun --hash hello.sprig
sprigrun --verify HASH_LENGTH hello.sprig
```

**The shape of the word decides, and never which files happen to exist.** A reference is a URL (`https://`, or `http://` on this machine), an address, or a path that begins `/sea/`, `/grove/` or `/plot/`. Anything else is a file here. So nothing is fetched from a network unless what you typed says so.

`HASH_LENGTH` means 64 lowercase SHA-256 hex characters, `_`, then the exact
decimal UTF-8 byte length. It is a placeholder in these commands, not a live
example address. A reference that is not a URL is asked of `--origin`, which
defaults to `https://sprig.run`; availability depends on deployment and on the
requested source having been published there. For a server on this machine,
use `--origin http://127.0.0.1:8789`.

A fixed publication name returns exactly `/sea/HASH_LENGTH`
followed by a newline. The client then fetches those bytes from the same server,
checks their hash and length, and reports the resolved address to stderr. It does
not follow further names, redirects, or `?select=latest` yet. Pin the reported
address if you want the same content next time. Names are trusted to the selected
server; a matching hash establishes content integrity, not publisher identity.

`--fetch` verifies before opening its output file, never overwrites an existing
file, and never runs the result. A disk error can leave an incomplete new file;
remove it before retrying. `--hash` and `--verify` preserve line endings and any UTF-8
BOM. Text is not normalized. Hashing/fetching accepts up to 256 KiB, matching the
native core's source limit.

Remote access uses HTTPS, with HTTP allowed only for `localhost`, `127.0.0.1` and
`[::1]` development origins. Credentials in URLs, compressed responses, redirects,
and non-200 responses are rejected. Requests have a 10-second socket timeout and
bounded response bytes; this is not a total wall-clock deadline against a server
that trickles bytes. Network access belongs to the loader, never the expression.

## The language

Functions, assignment, `if`, `while`, `assert`, integers of up to 63 bits, text, lists, `+ - * // %`, comparisons, `and`, `or`, `not`, and comments, all written as in Python. The last function in a file is the program. A function may use itself and the functions above it.

`sprigrun FILE` gives the program the arguments from the command line, after a way to print if it takes one more. Decimal integers arrive as integers and everything else as text. What the program returns is shown, unless it is `None`.

`sprigrun --fuzz FILE` tries every function on many inputs, looking for one that makes it fail. The assertions that open a function are its preconditions, and inputs that do not meet them are passed over. Try it on [claims.sprig](https://github.com/commongroundsai/sprig/blob/main/python/examples/claims.sprig): one of its claims is false on purpose, so that run ends with a line that begins `FAILS`, and with exit code 1. Holding a thousand times is not a proof.

[The spec](https://github.com/commongroundsai/sprig/blob/main/spec/seed.md) has the whole language in a few pages, with what is promised about it.

A run has bounds on what it may do (`--fuel`) and hold (`--space`). A program has no way to reach files, the network or the clock. Invisible characters that it prints are shown as escapes. This is an interpreter inside the Python process, not an OS sandbox or a claim of complete isolation from bugs in Python itself.

## From a checkout of the repository

To run what is in [the repository](https://github.com/commongroundsai/sprig) and not what is on PyPI:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install ./python
.venv/bin/sprigrun -e '1 + 2'
.venv/bin/sprigrun python/examples/hello.sprig you
```

## Development and release

From `python/`:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 -m pip install build twine
python3 -m build
python3 -m twine check --strict dist/*
```

The HTTP tests use the included test server, covering corruption, bounds, rejected
redirects, named resolution and CLI execution. CI installs the wheel outside the
checkout and reruns the tests, including starting the packaged server as a separate
process. The package's tests and publishing workflow need only Python. See
[RELEASING.md](https://github.com/commongroundsai/sprig/blob/main/python/RELEASING.md) for the manual PyPI Trusted Publisher setup and release
workflow. Compatibility checks against the full hosting implementation belong to
that implementation's test suite.

## License

Licensed under either of the [Apache License, Version 2.0](https://github.com/commongroundsai/sprig/blob/main/LICENSE-APACHE)
or the [MIT license](https://github.com/commongroundsai/sprig/blob/main/LICENSE-MIT),
at your option.

## Next

More of the language, as programs need it, and then isolated domains that send each
other messages.

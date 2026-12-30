# The seed of Sprig

Sprig is a small language with Python's syntax. This is its first version: a runtime that runs one program at a time, and a compiler, written in Sprig, that compiles itself.

This page says what a program may be, what it does, and what later versions promise to keep. The rules are numbered so that they can be pointed at. [cases.json](cases.json) lists programs with what they do, and [lean/Seed.lean](lean/Seed.lean) defines the runtime in Lean.

**Until 6 February 2027 this is an alpha, and nothing here is promised.** What is promised from then on is under [The promise](#the-promise).

## An example

```python
def count(print, n):
    i = 0
    while i < n:
        print(i * i)
        i = i + 1
    return i
```

The compiler turns source into a **Code object**: instructions that the runtime can run. The expression `2 * (3 + 4)` becomes this one, which gives 14:

```
sprig code 1
args 0
registers 3
0 const r0 int 2
1 const r1 int 3
2 const r2 int 4
3 do r1 add r1 r2
4 do r0 mul r0 r1
5 return r0
```

## The promise

It comes in two steps, because a Code object says which rules it follows and a source does not. From **6 February 2027**, with version 0.1.0, Code objects are promised [1] and every released compiler is kept [3]. From **20 March 2027**, source is promised too [3].

[1] **A Code object goes on doing what it does.** Its first line names its rules: `sprig code 1`. With the same arguments, the same fuel, the same space and the same config [22], it sends the same messages in the same order and ends in the same way in every later runtime. If the rules turn out to have a mistake, they stay as they are, and the repair gets a new number. Old Code objects do not notice.

[2] A run ends in one of these ways:

| | Example | In a later version |
| --- | --- | --- |
| **a value** | | the same value |
| **an error** | division by zero | still an error |
| ***not yet*** | an integer past 64 bits | may go further |
| **out of fuel**, or **out of space** | a loop that never ends | the same, with as much as before |

[3] **A source names no version and no compiler.** It runs with the newest compiler, and whoever runs it can choose an older one, from outside the source.

- *From 6 February:* every released compiler is kept, for good. So what ran can always be run again as it was.
- *From 20 March:* where a source gives a value with one released compiler, it gives the same value, after the same messages, with every later one that has enough fuel and space. If a compiler is found to be wrong, the next one is repaired, and the release says so.

A compiler is free to make a source cost more or less than before. The aim is a definition of the language in Lean, and a compiler that is proved to follow it. From then on the definition is what is promised.

[4] **What is accepted now is meant to be accepted for ever.** So wherever there was doubt, Sprig refuses, with *not yet*.

## Values

[5] The values are `None`, `True`, `False`, integers, floats, text, lists, Code objects, and endpoints [23].

[6] Integers go from −(2^63 − 1) to 2^63 − 1. Anything past that is *not yet*, also on the way to a smaller result.

[6a] **A float is 64 bits by IEEE 754**, and `+ - * /` on floats give what that standard says, rounding to the nearest. So they are the same on every machine. A float comes from `/`: there is no way to write one out yet, and a float cannot be a constant in a Code object yet. There are infinities, and there is one value that is not a number, which equals nothing, itself included.

[6b] **An integer meets a float only where it is exactly one**: from −2^53 to 2^53. There it counts as that float, as in Python. An integer past that, with a float or under `/`, is *not yet*: Python would round it, and we have not decided to.

[7] Text is a sequence of Unicode characters.

[8] A list can change. Functions pass lists to each other freely, and then share them, as in Python. Only at the edge of a run are they *not yet*: as an argument from outside, as the result of the whole run, in a message, or as a constant.

## Code objects

[9] A Code object has a number of arguments, a number of registers, and its instructions. The arguments arrive in registers `r0`, `r1` and so on. The other registers begin empty. Reading an empty register is an error, and so is calling a Code object with the wrong number of arguments.

[10] There are eight instructions:

| | |
| --- | --- |
| `const r v` | put a value in register `r` |
| `copy r s` | copy register `s` to `r` |
| `self r` | put the Code object that is running in `r` |
| `do r add a b …` | do the primitive with this name [17], and put the result in `r` |
| `call r f a b …` | run the Code object that is in `f`, and put the result in `r`; or send a message, if `f` holds an endpoint [23] |
| `jump n` | go on at line `n` |
| `branch r n m` | go to line `n` if `r` is `True`, and to `m` if it is `False`. Anything else is *not yet* |
| `return r` | finish, with the value in `r` |

[11] **A Code object is checked once, when it is made**, whether it was read from text or made by a program. Each instruction is one of the eight, each register and each line that it goes to exists, and the last instruction cannot run off the end.

## The text of a Code object

[12] **There is exactly one way to write a Code object**, and any other is refused. After the three lines of its head, each instruction has a line, which begins with its number, counting from 0. An instruction that goes elsewhere names the number of the line. There is one space between words.

[13] **The text holds only what matters to a run.** Names of variables and lines of the source are not in it. A binary form may come later, for size and speed, and will have to turn back into exactly this text.

[14] A constant is written as `None`, `True`, `False`, `int -7`, `text "…"` or `code <address>`. In a text, printable ASCII characters stand for themselves, except `"` and `\`. Those two and all others are written as `\u{…}`, with the character's number in hexadecimal.

[15] **The address of a Code object is the SHA-256 of its text in hexadecimal, an underscore, and its length in bytes.** A Code object refers to the others it uses by their addresses.

[16] A program is stored as the texts of all its Code objects, with a blank line between them: each one once, and after the ones it uses. The last is the program.

## Primitives

[17] There are twenty primitives. More may come. **A name never changes its meaning.** Each is named for the Python it comes from, and not for the values it takes today. `add` means Python's `+`: now it adds integers, and anything else is *not yet*.

| | Is an error | Is *not yet* |
| --- | --- | --- |
| `add` `sub` `mul` `neg`, for `+`, `-`, `*` and `-x` | | an integer result past 64 bits; anything but numbers (`True` is not one); see [6b] |
| `truediv`, for `/`: always a float | dividing by zero | anything but numbers; see [6b] |
| `add` also joins two texts | | a text and anything else |
| `floordiv` `mod`, for `//` and `%`, rounding down as in Python | dividing by zero | a float; anything but integers |
| `lt` `le`, for `<` and `<=` | | anything but numbers; see [6b] |
| `eq`, for `==` | | see [18] |
| `len` | | anything but a text or a list |
| `getitem`, for `q[i]`: an item of a list, or a character of a text | past the end | a negative place |
| `slice`, for `t[i:j]`: part of a text | | a part that is not inside the text; a list |
| `ord`: the number of a character | | anything but one character |
| `chr`: the character with this number | a number that no character has | half of a surrogate pair, which is not a character; anything but an integer |
| `list.new`, from any number of values | | |
| `append`, and `setitem` for `q[i] = x` | for `setitem`, past the end | anything but a list; a negative place |
| `code.new`, from a number of arguments, a number of registers, and a list of instructions | not a Code object, by [11] | an instruction or primitive that this version does not know |
| `fail`, with any number of values | always | |

[18] `eq` gives `False` for values of different kinds. An integer and a float are of one kind here, numbers, and are equal if they are the same number [6b]. It is *not yet* for lists, Code objects and endpoints, and for `True` or `False` against a number. (Python says that `True` equals `1`, and Sprig has not decided.)

[19] The wrong number of operands is an error. So is a text that cannot be read. But an instruction, a primitive or a kind of constant that this version does not know is *not yet*, whatever stands after it on its line: a later version may have it, and an error has to stay an error [2]. A Code object that names an unknown primitive is refused when it is read, as *not yet*.

## Fuel and space

[20] **Fuel** is how much a run may do, and **space** is how much it may hold at once. **Every instruction is paid for before it is done.** If there is not enough left, the run ends there, out of fuel or out of space, and the instruction has not happened. So every run ends.

[21] **You pay for what you touch.** The words in `this type` are the prices of [22].

| | Fuel | Space |
| --- | --- | --- |
| `const` `copy` `self` `jump` `branch` `return` | `instruction` | |
| `do` | `register`, for each register it names, its own included | |
| `call` | the same, and `register` for each register of what it calls | `frame`, and `item` for each register of what it calls. Given back when it returns |
| a text that is joined, cut, compared or sent | 1 more for every full `text` characters | `item` for each character of a new text |
| `list.new` | | `frame`, and `item` for each item |
| `append`, `chr` | | `item` |
| `code.new` | `frame` for each row, and `item` for each value and each character in it | the same |

The program itself is a call, and pays as one. Lists and texts are not given back before the run ends, so that the count does not depend on when memory is cleaned up.

[22] **The prices are a config, which a run is given when it starts and keeps.** There is one today:

```
frame 4
instruction 1
item 1
register 1
text 64
```

**Nothing is in a config that a program with enough fuel and space could notice.** It can change whether a run ends, and never what it gives. What a source costs depends on its compiler too, and is not promised. A program cannot see its fuel, its space or its config.

## Reaching outside

[23] **An endpoint is a way out that a program is given, as an argument.** Calling it with one value sends that value as a message, and gives `None`. The value must be `None`, `True`, `False`, an integer or a text. Nothing in the language makes an endpoint, so a program that is given none has no way to reach outside. An endpoint as a constant, a result or a message is *not yet*.

[24] The one endpoint today is for printing. `sprigrun` gives it to a program as its first argument, if the program takes one more than the command line has. If that argument is called `print`, the program reads as Python that prints.

## The language

[25] A source is a file of functions, and the last one is the program. A function may use itself and the functions above it. It can contain:

- assignment to a name, or to an item of a list
- `if`, `elif`, `else`, `while` and `return`
- `assert test` and `assert test, message`, which stop the run with an error if the test is `False`
- `pass`, which does nothing
- integers, text in single or double quotes, `None`, `True`, `False` and lists
- `+ - * / // %`, `-x`, and `< > <= >=` on numbers, and `==` and `!=` [18], with one comparison at a time
- `+` between two texts, which joins them
- `and`, `or` and `not`
- calls, items as in `q[i]`, parts of a text as in `t[i:j]`, `q.append(x)`, `len`, `ord` and `chr`
- `fail(…)`, which stops the run with an error, and `code_new(…)`, which makes a Code object
- comments

Each block is indented by four spaces. A condition must be `True` or `False`, and so must what is on the left of `and` and `or`. A text has no backslashes yet.

[26] **Any other source is refused, and that counts as *not yet* [2]**, whatever the reason. The message says where.

[27] **Python's reserved words cannot be names**, even those that Sprig does not use. If a program could have a variable called `for`, it would have to work for ever, and Sprig could never have `for`.

[28] **Hidden characters are refused in source**: control characters, and characters that are invisible or change the order of the text around them. (A tab may stand in a comment.) What one sees is what runs.

[29] **If you know Python, you can read and write Sprig.** Today, wherever a program gives a value, Python gives the same one, and what Sprig accepts, Python accepts. This is tested, against CPython 3.15.2 among others. Sprig may come to differ at the edges, where something cleaner is worth it. Each such place will be listed here, and there is none yet. `fail` and `code_new` are not in Python, and have to be supplied there.

[30] **The assertions that open a function are its preconditions**: what it needs from whoever calls it. They end at the first other statement, which may be `pass`. The assertions after that are what the function claims. All of them run as any assertion does. `sprigrun --fuzz FILE` tries every function on many inputs. It passes over those that do not meet its preconditions, and looks for one that makes it stop with an error.

```python
def gaps_add_up(a, b, c):
    assert a < b
    assert b < c
    pass
    assert gap(a, b) + gap(b, c) == gap(a, c)
```

## The compiler

[`compiler.sprig`](../python/src/sprigrun/compiler.sprig) is written in the language above, and so it is also Python. That is how it is built the first time: Python runs it on its own source. The Code object that comes out, run on the same source, gives the same Code object, to the byte. No other compiler is needed.

## Why operations have names

Python's and Lua's bytecodes give each operation a number from a fixed table. Theirs belongs to one version of one program, and is run as it stands. A Code object is meant to be stored, sent to others, and run by versions that do not exist yet, so it uses names. A name can be added without changing the format.

This need not make it slow. A runtime can turn a Code object into whatever form it runs best when it loads it.

## How it is checked

- **Lean.** `lean/Seed.lean` defines what a Code object does, and states the promise [1]. It proves that more fuel never changes how a finished run ended, that a Code object gives at most one value and one list of messages for the same arguments, and that what has been sent is never taken back.
- **The runtime is written in Sprig**, in [three files](../python/src/sprigrun/): `values.sprig`, `bytecode.sprig` and `execution.sprig`. Python runs them as they stand. At each change it is compared with the Lean definition on thousands of random Code objects, and on the compiler compiling itself.
- **The runtime runs itself.** Compiled to a Code object and run by itself, it has to give a program the same value for the same fuel. Python forgives things that Sprig does not, and this is how we know that the three files do not lean on that.
- **Sprig and Python** are compared on random programs, and on programs damaged at random.
- **The promised programs** in `cases.json` are run at each change. None is ever changed or removed.

Not proved: that the runtime written in Sprig is the Lean definition, or that the compiler agrees with Python. Those are tested. The text of a Code object [12 to 16] is not defined in Lean yet, and the definition counts fuel more simply and does not count space.

## What comes next

More of the language, as programs need it. Then messages that come in, and several isolated programs, called domains, that send each other messages.

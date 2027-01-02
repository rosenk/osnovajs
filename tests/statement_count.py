"""Blocks with more statements than one fixed count.

Run python3 tests/statement_count.py from the repository root. The evaluator
of programs with a clock, a generator or no output at all walked at most 512
statements of a block, 64 statements of a case and 64 cases of a switch. OSNOVAJS and OSNOVA select the binaries.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O to validate results")
TOOL = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
OSNOVA = os.environ.get("OSNOVA", "osnova")


def run(*command, **options):
    return subprocess.run(command, capture_output=True, timeout=100, **options)


def late(body):
    """Only the evaluator of programs with a clock accepts this program."""
    return "const now = Date.now();\nlet x = 0;\n" + body + "\nif (now > 0) { console.log(x); }\n"


ACCEPTED = {}
for n in 30, 31, 32, 33, 100, 510:
    ACCEPTED[f"nested-if-{n}"] = late("if (x < 1) {\n" * n + "x++;\n" + "}\n" * n)

for n in 1, 511, 512, 513, 514, 1000, 2047:
    ACCEPTED[f"numbers-{n}"] = "0;" * n
for n in 509, 510, 511, 900:  # four more statements are around them
    ACCEPTED[f"updates-{n}"] = late("x++;" * n)
for n in 511, 512, 513, 800:
    ACCEPTED[f"texts-{n}"] = "'a';" * n
    ACCEPTED[f"block-{n}"] = late("{ " + "x++;" * n + " }")
    ACCEPTED[f"function-{n}"] = late("function f() { " + "x++;" * n + " }\nf(); f();")
    ACCEPTED[f"arrow-{n}"] = late("const f = () => { " + "x++;" * n + " };\nf();")
    ACCEPTED[f"case-{n}"] = late("switch (x) { case 0: { " + "x++;" * n + " } default: x += 7; }")
    ACCEPTED[f"loop-{n}"] = late("for (let i = 0; i < 3; i++) { " + "x++;" * n + " }")
for n in 63, 64, 65, 66, 200:
    ACCEPTED[f"clause-{n}"] = late("switch (x) { default: " + "x++;" * n + " }")
    ACCEPTED[f"cases-{n}"] = late(f"switch (now > 0 ? {n - 2} : 1) {{ "
                                  + "".join(f"case {i}: x += {i};" for i in range(n)) + " }")
# Many nested blocks keep their own children apart.
ACCEPTED["nested"] = late("{ x++; " * 30 + "x += 2;" * 300 + " x++; }" * 30)
# The order of the statements stays, also after the former limit.
ACCEPTED["order"] = late("x = x * 3 % 1000 + 1;" * 130 + "x++;" * 300 + "x = x * 2;" + "x--;" * 20)


# Read the last value as well as the length so truncation cannot pass.
for n in 255, 256, 257, 512:
    items = ",".join(map(str, range(n)))
    fields = ",".join(f"k{i}:{i}" for i in range(n))
    for suffix, comma in (("plain", ""), ("trailing", ",")):
        ACCEPTED[f"array-{n}-{suffix}"] = late(
            f"const a = [{items}{comma}]; x = a.length * 1000 + a[{n - 1}];")
        ACCEPTED[f"object-{n}-{suffix}"] = late(
            f"const a = {{{fields}{comma}}}; x = a.k{n - 1};")
ACCEPTED["empty"] = late("const a = []; const b = {}; x = a.length;")
ACCEPTED["nested-last"] = late("const a = [" + "1," * 256 + "{v: 42},]; x = a[256].v;")
ACCEPTED["overwrite-last"] = late("const a = {v: 1," + ",".join(f"k{i}:0" for i in range(255))
                                  + ", v: 42,}; x = a.v;")

# Compare the complete output, including the final substitution and suffix.
for n in 31, 32, 33, 64:
    parts = ["${x + " + str(i) + "}" for i in range(n - 1)] + ["${9876}"]
    for name, sep, suffix in (("adjacent", "", ""), ("trailing", "", "end"), ("separated", "|", "!")):
        template = sep.join(parts) + suffix
        ACCEPTED[f"template-{name}-{n}"] = late("x = `" + template + "`;")
ACCEPTED["template-empty"] = late("x = ``;")
ACCEPTED["template-nested"] = late("x = `a${`b${x + 1}c`}d`;")

# The final argument supplies the maximum. With no arguments the
# result is -Infinity, and a missing formal parameter is undefined.
for n in 0, 31, 32, 33, 64:
    args = ", ".join(map(str, range(n)))
    ACCEPTED[f"max-{n}"] = late(f"x = Math.max({args});")
    # Keep both the first argument and an ordered trace of all calls.
    calls = ", ".join(f"mark({i})" for i in range(1, n + 1))
    ACCEPTED[f"extra-{n}"] = late(
        "function mark(i) { x = (x * 7 + i) % 100003; return i; }\n"
        "function first(a) { return a === undefined ? 0 : a; }\n"
        f"const y = first({calls}); x = x * 100 + y;")


for n in 31, 32, 33, 64:
    params = ", ".join(f"p{i}" for i in range(1, n + 1))
    prefix = ", ".join(map(str, range(1, n)))
    fn = f"function last({params} = p{n-1} + 10) {{ return p{n}; }}\n"
    ACCEPTED[f"supplied-{n}"] = late(fn + f"x = last({prefix}, 71);")
    ACCEPTED[f"default-{n}"] = late(fn + f"x = last({prefix});")
    ACCEPTED[f"capture-{n}"] = late(
        f"function make({params}) {{ return () => ++p{n}; }}\n"
        f"const inc = make({prefix}, 40); x = inc() + inc();")


def holes(base):
    for name, items in (("leading", ",1"), ("middle", "1,,2"), ("trailing", "1,,"),
                        ("late", "1," * 256 + ",2"), ("late-tail", "1," * 257 + ",")):
        main, packet = base / f"hole-{name}.mjs", base / f"hole-{name}.osnc"
        main.write_text(late(f"const a = [{items}]; x = a.length;"))
        assert run("node", main).returncode == 0
        done = run(TOOL, main, packet, env={"PATH": ""})
        assert done.returncode == 1 and not packet.exists(), (name, done)
        assert done.stderr.startswith(b"error[unsupported]"), (name, done.stderr)


def accepted(base, name):
    main = base / f"{name}.mjs"
    main.write_text(ACCEPTED[name])
    packet, binary = base / f"{name}.osnc", base / name
    done = run(TOOL, main, packet, env={"PATH": ""})
    assert done.returncode == 0 and not done.stderr, (name, done)
    done = run(OSNOVA, "build", "--forbid-busy", "-o", binary, packet)
    assert done.returncode == 0, (name, done.stderr.decode())
    want, got = run("node", main), run(binary, env={"PATH": ""})
    assert want.returncode == 0, (name, want)
    assert (got.returncode, got.stdout, got.stderr) == (0, want.stdout, b""), (name, want, got)


def refused(base):
    """A statement after the former limit still gets its own diagnostic."""
    for name, bad in {
        "label": "here: x++;",
        "method": "x.frob();",
        "generator": "function* g() { }",
    }.items():
        errors = []
        for n in 3, 700:
            main = base / f"{name}.mjs"
            main.write_text(late("x++;" * n + "\n  " + bad))
            done = run(TOOL, main, base / f"{name}.osnc")
            assert done.returncode == 1 and not (base / f"{name}.osnc").exists(), (name, done)
            errors.append(done.stderr)
        assert errors[0] == errors[1], (name, errors)


def depth_capacity(base):
    # The program takes one frame and each if with its block takes two.
    # The condition of the 512th if is the first node beyond 1024 frames.
    main, packet = base / "depth.mjs", base / "depth.osnc"
    main.write_text(late("if (x < 1) {\n" * 520 + "x++;\n" + "}\n" * 520))
    done = run(TOOL, main, packet)
    error = done.stderr.decode()
    assert done.returncode == 1 and not packet.exists(), done
    assert error.startswith("error[capacity]: compiler stack exhausted"), error
    assert f" --> {main}:514:5\n" in error, error


def capacity(base):
    """A full table of instructions is a capacity, and not a missing feature."""
    # Each `continue` drops the values of 27 open switches and then jumps, so
    # 300 of them need more than the 8192 instructions of the table.
    main, packet = base / "table.mjs", base / "table.osnc"
    for count in 200, 300:
        main.write_text(late("while (x < 1) {\n x++;\n" + "switch (1) { default: " * 27 + "\n"
                             + "continue;" * count + "\n" + " }" * 27 + " }"))
        assert run("node", main).stdout == b"1\n"
        done = run(TOOL, main, packet)
        if count == 200:
            assert done.returncode == 0, done
            packet.unlink()
            continue
        error = done.stderr.decode()
        assert done.returncode == 1 and not packet.exists(), done
        assert error.startswith("error[capacity]: the program needs too much memory during the translation\n"), error
        found = re.search(r" --> .*:(\d+):(\d+)\n", error)
        assert found and found[1] == "6" and int(found[2]) % len("continue;") == 1, error


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda name: accepted(base, name), ACCEPTED))
        print(len(ACCEPTED), "programs matched Node")
        holes(base)
        print("Five sparse arrays refused")
        refused(base)
        print("Diagnostics after the former limit passed")
        depth_capacity(base)
        capacity(base)
        print("A full table of instructions passed")

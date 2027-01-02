"""Translate programs whose linked source is longer than 4096 bytes.

Run python3 tests/long_sources.py from the repository root. The length of the
text does not limit the translation. The number of syntax nodes still does.
OSNOVAJS and OSNOVA select the binaries.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import random
import re
import subprocess
import tempfile

if not __debug__:
    raise RuntimeError("run without -O to validate results")
TOOL = Path(os.environ.get("OSNOVAJS", "target/osnovajs")).absolute()
OSNOVA = os.environ.get("OSNOVA", "osnova")
HERE = Path(__file__).resolve().parent / "long_sources"
NODES = 4096


def run(*command, **options):
    return subprocess.run(command, capture_output=True, timeout=100, **options)


def sizes(main):
    done = run(TOOL, "--sizes", main, env={"PATH": ""})
    assert done.returncode == 0, done
    return {k: int(v) for k, v in (line.split(": ") for line in done.stdout.decode().splitlines())}


def package(main, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    done = run(TOOL, main, out, env={"PATH": ""})
    assert done.returncode == 0 and not done.stderr, (main, done)
    return out.read_bytes()


def program(main, out):
    package(main, out.with_suffix(".osnc"))
    done = run(OSNOVA, "build", "--forbid-busy", "-o", out, out.with_suffix(".osnc"))
    assert done.returncode == 0, done.stderr.decode()
    return out


def matches(main, out, inputs=((),)):
    binary = program(main, out)
    for args in inputs:
        want, got = run("node", main, *args), run(binary, *args, env={"PATH": ""})
        assert want.returncode == 0 and not want.stderr, want
        assert (got.returncode, got.stdout) == (0, want.stdout), (main, args, want, got)
    return len(inputs)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, newline="")
    return path


def inputs(seed, heads, most):
    rng = random.Random(seed)
    words = ["", "x", "NaN", "-0", "0x1f", " 7 ", "Infinity", "1e-7", "1e21", "橋"]
    cases = [(), ("5",), *heads]
    for _ in range(60):
        head = rng.choice([h for h in heads if len(h) >= 2])
        values = [rng.choice(words) if rng.random() < 0.1 else repr(round(rng.gauss(20, 30), rng.choice([0, 1, 3, 9])))
                  for _ in range(rng.randint(1, most))]
        cases.append((*head, *values))
    return cases


def examples(base):
    """Two programs as a person writes them, with five modules and with one."""
    for name, heads, most in [
        ("monitor/monitor.mjs", [("0", "10"), ("10", "0"), ("-5", "50.5"), ("x", "1")], 34),
        ("tank.mjs", [("500", "100", "300"), ("80", "20", "60"), ("1", "x", "3")], 26),
    ]:
        main = HERE / name
        got = sizes(main)
        assert got["linked bytes"] > 4096 and got["node bytes"] <= 16 * NODES, got
        count = matches(main, base / main.stem, inputs(16, heads, most))
        print(f"{name}: {got['linked bytes']} linked bytes, {got['node bytes'] // 16} nodes, {count} inputs matched Node", flush=True)


CLOSED = '/**/const words = ["ю", "🙂"];\nlet n = 0;\nfor (const w of words) { n += w.length; }\nconsole.log(words.join("€"), n);\n'
LIVE = '/**/const n = Number(process.argv[2]);\nconsole.log("ю🙂 " + (n * 2 + 1));\n'


def padded(text, size, fill):
    room = size - len(text.encode())
    unit = len(fill.encode())
    result = text.replace("/**/", "/*" + fill * (room // unit) + "." * (room % unit) + "*/", 1)
    assert len(result.encode()) == size
    return result


def around(base):
    """One byte below, at and above 4096, and far above, for two translations."""
    jobs = []
    for text, args in (CLOSED, [()]), (LIVE, [("20",), ()]):
        for fill in ".", "ю", "€", "🙂":
            for size in 4095, 4096, 4097:
                jobs.append((text, args, fill, size))
        jobs.append((text, args, "🙂", 70001))

    def one(job):
        i, (text, args, fill, size) = job
        main = write(base / f"{i}/main.mjs", padded(text, size, fill))
        assert sizes(main)["linked bytes"] == size
        matches(main, base / f"{i}/one", args)
        # The same size after linking. The marker holds the path of each module.
        files = {"a.mjs": "export const unused = 1;\n"}
        folder = base / f"{i}/linked"
        write(folder / "a.mjs", files["a.mjs"])
        text = text.replace("/**/", 'import { unused } from "./a.mjs";\n/**/', 1)
        main = write(folder / "main.mjs", text)
        extra = sizes(main)["linked bytes"] - len(text.encode())
        write(main, padded(text, size - extra, fill))
        assert sizes(main)["linked bytes"] == size
        matches(main, base / f"{i}/two", args)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, enumerate(jobs)))


SAMPLES = {
    "closed": 'let n = 1;\nconsole.log(n + 2);\n',
    "failure": 'let n = 1;\nconst r = null;\nconsole.log(r.x);\n',
    "live": LIVE,
    "class": "class A { constructor(x) { this.x = x; } up() { this.x += 1; } }\nconst a = new A(Number(process.argv[2]));\n"
             "for (let i = 0; i < 3; i++) { a.up(); }\nif (a.x > 3) { console.log(a.x); } else { console.log('low'); }\n",
    "function": "function f(a) { return a * 2 + 1; }\nconsole.log(f(20));\n",
    "export": "/** @param {number} a @param {boolean} b */\nexport function f(a, b) { if (b) { return a; } else { return 2; } }\n",
    "array": "/** @param {number[]} a */\nexport function f(a) { let s = 0; for (let i = 0; i < a.length; i++) { s += a[i]; } return s; }\n",
    "clock": "const t = Date.now();\nconst k = 7 - 2;\nconsole.log(t > 5 ? k : 1);\n",
    "index": "const pixels = new Uint8Array(4);\npixels[4];\n",
}


def places(base):
    """A longer comment line moves nothing, and a longer comment before the
    code on its own line moves only the columns of that line."""
    for name, text in SAMPLES.items():
        want = package(write(base / name / "p.mjs", "/**/\n" + text), base / "p.osnc")
        for size in 5000, 20000:
            write(base / name / "p.mjs", "/*" + "." * size + "*/\n" + text)
            assert package(base / name / "p.mjs", base / "p.osnc") == want, (name, size)
        # Put the whole program on the line of the comment.
        line = text.replace("\n", " ")
        want = package(write(base / name / "p.mjs", "/**/" + line), base / "p.osnc")
        for size in 5000, 20000:
            write(base / name / "p.mjs", "/*" + "." * size + "*/" + line)
            got = package(base / name / "p.mjs", base / "p.osnc")
            assert len(got) == len(want), (name, size)
            i = moved = 0
            while i < len(want):
                if got[i] == want[i]:
                    i += 1
                    continue
                # A changed byte belongs to a column of four bytes.
                starts = [j for j in range(max(i - 3, 0), i + 1)
                          if int.from_bytes(got[j:j + 4], "little") - int.from_bytes(want[j:j + 4], "little") == size]
                assert starts, (name, size, i, want[i - 8:i + 8], got[i - 8:i + 8])
                i = starts[0] + 4
                moved += 1
            assert moved, name


def documented(base):
    """A documentation comment of more than 4096 bytes still gives its types."""
    for name, text in {
        "scalar": "/** DOC @param {number} a @param {boolean} b */\nexport function f(a, b) { if (b) { return a; } else { return 2; } }\n",
        "list": "/** DOC @param {number[]} a */\nexport function f(a) { let s = 0; for (let i = 0; i < a.length; i++) { s += a[i]; } return s; }\n",
        "call": "/** DOC @param {number} x */\nfunction half(x) { return x / 2; }\nconsole.log(half(Number(process.argv[2])));\n",
    }.items():
        main = base / name / "d.mjs"
        want, got = (package(write(main, text.replace("DOC", fill)), base / "d.osnc") for fill in ("x", "x" * 9000))
        # Only the columns on the line of the comment can move.
        write(main, text.replace("DOC", "x\n"))
        short = package(main, base / "d.osnc")
        write(main, text.replace("DOC", "x" * 9000 + "\n"))
        assert package(main, base / "d.osnc") == short, name
        assert len(got) == len(want), name


def gaps(base):
    """Operators keep their meaning after a comment of more than 4096 bytes."""
    for i, text in enumerate([
        "const t = Date.now();\nconst k = 7 /*GAP*/ - 2;\nconsole.log(t > 5 ? k : 1);\n",
        "const a = 7 - /*GAP*/ 2;\nconsole.log(a);\n",
        'const o = { a: 1, /*GAP*/ b: "ю" };\nconsole.log(o.b, o.a);\n',
    ]):
        main = write(base / f"{i}/gap.mjs", text.replace("GAP", "x" * 5000))
        matches(main, base / f"{i}/gap")


def literals(base):
    """Long texts keep every byte in both translations."""
    for i, text in enumerate([
        'console.log("' + "ю🙂." * 900 + '");\n',
        'const a = process.argv[2];\nif (a === "x") { console.log("' + "ю🙂." * 900 + '"); } else { console.log(`' + "€" * 3000 + "${a}`); }\n",
    ]):
        main = write(base / f"{i}/text.mjs", text)
        matches(main, base / f"{i}/text", [("x",), ("y",)])


def refusals(base):
    """The place of an error stays exact, and the tables keep their capacity."""
    pad = "/*" + "ю" * 3000 + "*/\n"
    for name, text, message, line, column in [
        ("syntax", pad + "const a = 1;\n  )", "error[syntax]", 3, 3),
        ("method", pad + 'console.log([3].frob());\n', "error[unsupported]", 2, 17),
        ("default", pad + "switch (1) {\n  default: break;\n  default: break;\n}\n", "error[syntax]: duplicate default", 4, 3),
        ("mixed", pad + "const a = 1;\nconsole.log(a ?? 1 || 2);\n", "error[syntax]: use parentheses", 3, 20),
        ("delete", pad + "const p = { x: 1, y: 2 };\n  delete p.x;\nconsole.log(p.y);\n", "error[unsupported]: delete", 3, 3),
    ]:
        for linked in False, True:
            folder = base / f"{name}-{linked}"
            write(folder / "a.mjs", "export const unused = 1;\n")
            main = write(folder / "main.mjs", ('import { unused } from "./a.mjs";\n' if linked else "") + text)
            done = run(TOOL, main, folder / "out.osnc")
            found = re.search(r" --> (.*):(\d+):(\d+)\n", done.stderr.decode())
            assert done.returncode == 1 and not (folder / "out.osnc").exists() and found, (name, done)
            assert done.stderr.decode().startswith(message), (name, done)
            assert found.groups() == (str(main), str(line + linked), str(column)), (name, linked, done)
    # Six nodes for each statement and one for the program.
    for count in 682, 683:
        main = write(base / "nodes.mjs", "console.log(1);\n" * count)
        need = sizes(main)["node bytes"] // 16
        assert need == 6 * count + 1, need
        if need <= NODES:
            matches(main, base / "nodes")
            continue
        done = run(TOOL, main, base / "nodes.osnc")
        want = f"error[capacity]: nodeCount capacity exceeded (4096): this program needs {need} syntax nodes\n --> {main}:683:1\n"
        assert done.returncode == 1 and done.stderr.decode().startswith(want), done


CASES = [examples, around, places, documented, gaps, literals, refusals]
if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        for case in CASES:
            case(Path(tmp) / case.__name__)
            print(case.__name__, "passed", flush=True)
    print(f"{len(CASES)} groups passed")

"""Optional comparison of programs with many console.log calls with the local Node.

The number of calls has no limit of its own. Each program reads its input at
run time. The test compares the whole output, so a lost, repeated or moved
line fails. Every package is built with --forbid-busy.
"""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import tempfile

HEAD = "const x = Number(process.argv[2]);\nconst s = process.argv[3];\n"
COUNTS = (1, 29, 30, 31, 35, 64, 80)
INPUTS = (("7.5", "text"), ("-0", ""), ("40", "тест \U0001f600"), ("NaN", "a b"))
# Each form prints its own index, so the output shows the order.
FORMS = {
    "number": "console.log(x + {i});",
    "argument": "console.log(s);",
    "text": 'console.log("line {i}");',
    "boolean": "console.log(x > {i});",
    "choice": 'console.log(x > {i} ? "over {i}" : "under {i}");',
    "sum": 'console.log("n{i} " + x);',
    "template": "console.log(`t{i} ${{s}} ${{x}}`);",
    "fixed": "console.log((x + {i}).toFixed(2));",
    "math": "console.log(Math.sqrt(x + {i}));",
}


def lines(form, count, start=0):
    return "".join(FORMS[form].format(i=i) + "\n" for i in range(start, start + count))


def mixed(count, start=0):
    forms = list(FORMS)
    return "".join(FORMS[forms[i % len(forms)]].format(i=i) + "\n" for i in range(start, start + count))


def programs():
    for form in FORMS:
        for count in COUNTS:
            yield f"{form}-{count}", HEAD + lines(form, count)
    for count in COUNTS:
        yield f"mixed-{count}", HEAD + mixed(count)
    # Both branches hold more than 30 calls, and only one of them runs.
    for count in (15, 16, 35):
        yield f"branches-{count}", (HEAD + mixed(9) + "if (x > 8) {\n" + mixed(count, 100) + "} else {\n"
                                    + mixed(count, 200) + "}\n" + mixed(9, 300))
    yield "nested", (HEAD + "if (x > 0) {\n" + lines("sum", 20) + "if (x > 8) {\n" + lines("number", 20, 20) + "}\n"
                     + lines("text", 20, 40) + "}\n" + lines("boolean", 5, 60))
    yield "loop", (HEAD + "for (let i = 0; i < 3; i++) {\nconsole.log(i);\n" + mixed(34) + "}\nconsole.log(s);\n")
    yield "counter", HEAD + "let n = x;\n" + "".join(f"n = n + {i};\nconsole.log(n);\n" for i in range(35))
    yield "function", HEAD + "function show(a, b) {\nconsole.log(a);\nconsole.log(b);\n}\n" + "".join(
        f'show(x + {i}, "call {i}");\n' for i in range(35))
    yield "many", HEAD + "function show(a) {\n" + "console.log(a);\n" * 30 + "}\n" + "show(s);\n" * 10


def translate(folder, name, source):
    src, packet = folder / f"{name}.mjs", folder / f"{name}.osnc"
    src.write_text(source)
    return packet, subprocess.run(["target/osnovajs", src, packet], capture_output=True, text=True, env={"PATH": ""})


def node(source):
    """Return the output of the module for each row of arguments, from one Node process."""
    body = f"""
    const rows = {json.dumps(INPUTS)}, log = console.log, all = [];
    for (const row of rows) {{
      const process = {{ argv: ["", "", ...row] }};
      let text = "";
      console.log = x => {{ text += (Object.is(x, -0) ? "-0" : String(x)) + "\\n"; }};
      {{ {source} }}
      all.push(text);
    }}
    log(JSON.stringify(all));
    """
    return json.loads(subprocess.check_output(["node", "--input-type=module", "-e", body], text=True))


def check(folder, name, source):
    packet, done = translate(folder, name, source)
    assert done.returncode == 0, (name, done.stdout, done.stderr)
    exe = folder / name
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
    count = 0
    for row, want in zip(INPUTS, node(source)):
        got = subprocess.run([exe, *row], capture_output=True, timeout=10)
        assert got.returncode == 0 and got.stdout.decode() == want, (name, row, got.returncode, got.stdout.decode(), want)
        count += want.count("\n")
    return count


def main():
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        folder = Path(tmp)
        cases = list(programs())
        with ThreadPoolExecutor(4) as pool:
            total = sum(pool.map(lambda case: check(folder, *case), cases))
        print(f"{len(cases)} programs with up to 300 calls print the same {total} lines as Node")

        # Each visit of an expanded body needs its own value IDs. The refusal
        # names them instead of an unsupported call.
        source = HEAD + "function show(a) {\n" + "console.log(a);\n" * 30 + "}\n" + "show(s);\n" * 40
        packet, done = translate(folder, "expanded", source)
        text = done.stdout + done.stderr
        assert done.returncode != 0 and not packet.exists() and "error[capacity]: valueIds" in text, text

        # Osnova bounds the work without a suspension point. It refuses the
        # package by name and never drops a line.
        packet, done = translate(folder, "pace", HEAD + "console.log(x);\n" * 240)
        assert done.returncode == 0, done.stdout + done.stderr
        built = subprocess.run(["osnova", "build", "--forbid-busy", "-o", folder / "pace", packet],
                               capture_output=True, text=True)
        assert built.returncode != 0 and "error[A4]" in built.stderr and not (folder / "pace").exists(), built.stderr
    print("2 real bounds are reported by name")


if __name__ == "__main__":
    main()

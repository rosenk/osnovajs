"""Compare each measured size with the bytes that the compiler writes.

`--sizes` prints the measurements. `--linked`, `--tokens` and `--nodes` print
the data. A measurement does not mean that the program can be translated: the
stages after the syntax tree still accept at most 4096 bytes of linked source.
"""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

if not __debug__:
    raise RuntimeError("run without -O to validate results")
TOOL = Path("target/osnovajs").resolve()
LIMIT = 4096


def run(*args):
    return subprocess.run([TOOL, *args], capture_output=True, env={"PATH": ""}, timeout=50)


def good(*args):
    result = run(*args)
    assert result.returncode == 0 and not result.stderr, (args, result)
    return result.stdout


def put(base, files):
    for name, data in files.items():
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
    return base / "main.mjs"


def sizes(main):
    lines = good("--sizes", main).decode().splitlines()
    return {k: int(v) for k, v in (line.split(": ") for line in lines)}


def agree(base, main):
    """Each size equals the length of the data that a separate run writes."""
    got = sizes(main)
    text = good("--linked", main)
    copy = base / "linked.js"
    copy.write_bytes(text)
    assert got == {
        "source bytes": main.stat().st_size, "linked bytes": len(text),
        "token bytes": len(good("--tokens", copy)), "node bytes": len(good("--nodes", copy)),
    }, got
    return got, text


def compiled(base, main):
    package = base / "out.osnc"
    package.unlink(missing_ok=True)
    result = run(main, package)
    assert package.exists() == (result.returncode == 0), result
    return result


def fits(base, main):
    """The translation accepts exactly the sources up to its capacity."""
    got, text = agree(base, main)
    result = compiled(base, main)
    if got["linked bytes"] <= LIMIT:
        assert result.returncode == 0, result
    else:
        want = (
            f"error[capacity]: sourceBytes capacity exceeded ({LIMIT}): this program needs "
            f"{got['linked bytes']} source bytes, {got['token bytes'] // 8} tokens and "
            f"{got['node bytes'] // 16} syntax nodes\n --> {main}:1:1\n"
        )
        assert result.returncode == 1 and result.stderr.decode().startswith(want), result
    return got["linked bytes"], text


def padded(text, size, fill):
    """Extend the first comment to an exact number of UTF-8 bytes."""
    room = size - len(text.encode())
    unit = len(fill.encode())
    pad = fill * (room // unit) + "." * (room % unit)
    result = text.replace("/**/", "/*" + pad + "*/", 1)
    assert len(result.encode()) == size
    return result


def single(base):
    for fill in ".", "ю", "€", "🙂":
        for size in 4095, 4096, 4097:
            main = put(base, {"main.mjs": padded('/**/console.log("ю🙂");\n', size, fill)})
            assert fits(base, main)[0] == size
    main = put(base, {"main.mjs": ""})
    assert sizes(main) == {"source bytes": 0, "linked bytes": 0, "token bytes": 0, "node bytes": 16}


def several(base):
    files = {"main.mjs": 'import { a } from "./a.mjs";\n/**/console.log(a);\n', "a.mjs": 'export const a = "ю";\n'}
    linked = len(good("--linked", put(base, files)))
    shift = linked - len(files["main.mjs"].encode())
    for fill in ".", "ю", "€", "🙂":
        for size in 4095, 4096, 4097:
            main = put(base, {**files, "main.mjs": padded(files["main.mjs"], size - shift, fill)})
            assert fits(base, main)[0] == size


def spelling(base):
    """Markers, renames, erased clauses, a missing semicolon and line breaks."""
    main = put(base, {
        "main.mjs": 'import { a as b } from "./a.mjs"; import "./a.mjs";\nimport d from "./sub/d.mjs"; // ю  \n'
                    "const n = 1;  \nconst o = { b };\nconsole.log(o.b);\nconsole.log(d + n);",
        "a.mjs": "const n = 2;\nexport const a = n + 1;\n",
        "sub/d.mjs": 'import {a} from "../a.mjs"\nconst n = a\nexport default n * 2',
    })
    folder = str(base)
    want = (
        f"//\x01{folder}/a.mjs\nconst n$1 = 2;\n       const a = n$1 + 1;\n\n"
        f"//\x01{folder}/sub/d.mjs\n\nconst n$2 = a\nconst $dflt =  n$2 * 2;\n"
        f"//\x01{folder}/main.mjs\n\n" + " " * 29 + "// ю  \nconst n = 1;  \nconst o = { b: a };\nconsole.log(o.b);\nconsole.log($dflt + n);\n"
    )
    _, text = agree(base, main)
    assert text.decode() == want, text
    assert compiled(base, main).returncode == 0


def template(base):
    """Blanks of a template literal after a clause belong to the program."""
    main = put(base, {"main.mjs": 'import { a } from "./a.mjs"; const t = `x   \ny`;\nconsole.log(t, a);\n',
                      "a.mjs": "export const a = 1;\n"})
    assert b"`x   \ny`" in agree(base, main)[1]
    assert compiled(base, main).returncode == 0


def cycle(base):
    main = put(base, {
        "main.mjs": 'import { f } from "./a.mjs";\nimport { f as g } from "./b.mjs";\nexport const one = 1;\nconsole.log(f());\n',
        "a.mjs": 'import { one } from "./main.mjs";\nimport "./b.mjs";\nimport "./b.mjs";\nexport function f() { return one; }\n',
        "b.mjs": 'import "./a.mjs";\nexport function f() { return 2; }\n',
    })
    _, text = agree(base, main)
    assert text.count(b"//\x01") == 3 and text.count(b"f$1") == 1, text


def changed_length(base):
    # The clause has more bytes than the whole capacity, and linking removes it.
    clause = "import { /*" + "ю" * 3000 + '*/ a } from "./a.mjs";'
    main = put(base, {"main.mjs": clause + "\nconsole.log(a);\n", "a.mjs": "export const a = 7;\n"})
    size, text = fits(base, main)
    assert main.stat().st_size > LIMIT > size and b"\n\nconsole.log(a);" in text
    # Each use of the short local name takes the longer exported name.
    name = "a" * 60
    main = put(base, {"main.mjs": f'import {{ {name} as b }} from "./a.mjs";\n' + "console.log(b);\n" * 100,
                      "a.mjs": f"export const {name} = 7;\n"})
    size, _ = fits(base, main)
    assert main.stat().st_size + (base / "a.mjs").stat().st_size < LIMIT < size


def far(base):
    """Offsets and token counts above the former limits of the linker."""
    filler = "/*" + "." * 70000 + "*/\n" + ";" * 9000 + "\n"
    files = {"main.mjs": filler + 'import { a } from "./a.mjs";\nconsole.log(a);\n', "a.mjs": filler + "export const a = 1;\n"}
    main = put(base, files)
    size, text = fits(base, main)
    assert size > 158000 and b"\n\nconsole.log(a);" in text and b"\n       const a = 1;" in text
    for name, data, line, column in [
        ("main.mjs", files["main.mjs"] + "  )", 5, 3),
        ("a.mjs", files["a.mjs"] + "const ю = 1;", 4, 7),
        ("a.mjs", filler + "\n export { b };\n", 4, 11),
    ]:
        put(base, {**files, name: data})
        result = compiled(base, main)
        found = re.search(r" --> (.*):(\d+):(\d+)\n", result.stderr.decode())
        assert result.returncode == 1 and found, result
        assert found.groups() == (str(base / name), str(line), str(column)), (name, found.groups())


def positions(base):
    """A linked module keeps its own lines after the sizes change."""
    call = "export function q(x) {\n  return [1, 2].find((y) => y === x);\n}\n"
    main = put(base, {
        "main.mjs": 'import { q } from "./b.mjs";\nconsole.log(q(Number(process.argv[2])));\n',
        "b.mjs": 'import {\n  a,\n} from "./a.mjs";\n' + call, "a.mjs": "export const a = 1;\n",
    })
    result = compiled(base, main)
    assert result.returncode == 1 and f"{base / 'b.mjs'}:5:".encode() in result.stderr, result
    main = put(base, {"main.mjs": "// one\n" + "." * 5000})
    assert b":2:" in compiled(base, main).stderr


def changed(base):
    """The first pass empties the pipe, so the second pass finds another size."""
    text = b'import { a } from "./a.mjs";\nconsole.log(a);\n'
    for name in "main.mjs", "a.mjs":
        main = put(base, {"main.mjs": text, "a.mjs": "export const a = 1;\n"})
        data = (base / name).read_bytes()
        (base / name).unlink()
        os.mkfifo(base / name)
        reader = os.open(base / name, os.O_RDONLY | os.O_NONBLOCK)
        with open(base / name, "wb") as writer:
            writer.write(data)
        result = compiled(base, main)
        os.close(reader)
        (base / name).unlink()
        want = f"error[input]: the file changed while the compiler was reading it\n --> {base / name}:1:1\n"
        assert result.returncode == 1 and result.stderr.decode().startswith(want), (name, result)


def grown(base):
    """Delay one `open` and add a byte to the file before it."""
    tracer = shutil.which("strace")
    if not tracer:
        print("skipped: a growing file needs strace")
        return
    # Opens 1 and 2 read the arguments, 3 and 4 the main file, 5 to 7 the module.
    for name, call in ("main.mjs", 4), ("a.mjs", 6), ("a.mjs", 7):
        main = put(base, {"main.mjs": 'import { a } from "./a.mjs";\nconsole.log(a);\n', "a.mjs": "export const a = 1;\n"})
        package = base / "out.osnc"
        log = base / "trace"
        log.unlink(missing_ok=True)
        inject = f"inject=openat:delay_enter=1500000:when={call}"
        process = subprocess.Popen([tracer, "-o", log, "-e", "trace=openat", "-e", inject, TOOL, main, package],
                                   stderr=subprocess.PIPE)
        time.sleep(0.7)
        with open(base / name, "ab") as file:
            file.write(b"\n")
        error = process.communicate(timeout=30)[1]
        want = f"error[input]: the file changed while the compiler was reading it\n --> {base / name}:1:1\n"
        assert process.returncode == 1 and error.decode().startswith(want), (name, call, error, log.read_text())
        assert not package.exists()


CASES = [single, several, spelling, template, cycle, changed_length, far, positions, changed, grown]
with tempfile.TemporaryDirectory() as folder:
    folders = [Path(folder) / case.__name__ for case in CASES]
    with ThreadPoolExecutor(4) as pool:
        for path, job in [(p, pool.submit(c, p)) for p, c in zip(folders, CASES)]:
            job.result()
            print(path.name, "passed", flush=True)
print(f"{len(CASES)} groups passed")

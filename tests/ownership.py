"""Check GPU resources in exported functions.

A small interpreter runs the Core package with a recorder in place of
WebGL. The expected calls come from Node.js 22. Use `--node` to run the
JavaScript with the same recorder and compare the calls again.
"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from struct import unpack_from
import json
import re
import subprocess
import sys
import tempfile

MESH = """function mesh(gl, data, wide) {
  const buffer = gl.createBuffer(), vao = gl.createVertexArray();
  gl.bindVertexArray(vao);
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
  return { vao, buffer, count: wide ? data.length / SIZE : -data.length * 2 + 1 };
}
const SIZE = 3;
function draw(gl, m, on) {
  if (!on || m.count <= 0) return;
  gl.bindVertexArray(m.vao);
  if (m.count > 9 && m.count !== 12) { gl.clear(1); } else gl.clear(gl.COLOR_BUFFER_BIT);
  gl.drawArrays(gl.TRIANGLES, 0, m.count);
}
function free(gl, m) {
  const b = m.buffer;
  gl.deleteBuffer(b);
  gl.deleteVertexArray(m.vao);
  gl.clear(m.count);
}
"""
DOC = """/**
 * @param {WebGL2RenderingContext} gl
 * @param {Float32Array} data
 * @param {boolean} on
 * @param {number} x
 */
export function f(gl, data, on, x) {
"""
# name: (modules, lengths, flags and numbers for the calls)
CALLS = [(n, on, x) for n in (0, 9, 36, 33) for on in (False, True) for x in (2, 6, 8)]
ACCEPTED = {
    "branches": MESH + DOC + """  const m = mesh(gl, data, x < 5);
  const n = m;
  draw(gl, n, on);
  if (x >= 7) { free(gl, m); return x; }
  if (on) free(gl, m); else { gl.clear(0); free(gl, n); }
  return x - 1;
}
""",
    "nested_fields": DOC + """  const pair = { one: gl.createTexture(), two: { three: gl.createTexture(), k: x } };
  gl.bindTexture(gl.TEXTURE_2D, pair.two.three);
  gl.deleteTexture(pair.two.three);
  gl.clear(pair.two.k * 2 - data.length);
  gl.bindTexture(gl.TEXTURE_2D, (pair.one));
  gl.deleteTexture(pair.one);
  return on ? pair.two.k : 0;
}
""",
    "early_returns": DOC + """  const t = gl.createTexture();
  if (x === 2) { gl.deleteTexture(t); if (on) { return 1; } gl.clear(5); return 2; }
  const b = gl.createBuffer();
  if (on) { gl.deleteBuffer(b); gl.deleteTexture(t); return 3; }
  else { gl.clear(6); }
  gl.deleteTexture(t);
  gl.deleteBuffer(b);
  return -x;
}
""",
    "conditions": DOC + """  const a = on && x > 2, b = on || x >= 6;
  if (a) gl.clear(1);
  if (!b) gl.clear(2); else if (x === 6) gl.clear(3);
  gl.viewport(0, 0, x / 0, -0 / x);
  gl.vertexAttribPointer(0, 3, gl.FLOAT, a !== b ? 1 < 2 : on, 0, x - data.length);
}
""".replace("a !== b ? 1 < 2 : on", "a ? 1 < 2 : on"),
    "ownership_moves": """function keep(gl, t) { gl.bindTexture(gl.TEXTURE_2D, t); return t; }
function wrap(t) { return { t }; }
function drop(gl, w, n) { gl.clear(n); gl.deleteTexture(w.t); }
""" + DOC + """  const w = wrap(keep(gl, gl.createTexture()));
  drop(gl, w, w.t === w.t ? 1 : 0);
}
""".replace("w.t === w.t ? 1 : 0", "x + 1"),
    "modules": {
        "main.mjs": 'import { make } from "./gpu.mjs";\nimport free, { SIZE } from "./gpu.mjs";\n' + DOC
        + "  const t = make(gl);\n  gl.clear(SIZE * x);\n  free(gl, t);\n}\n",
        "gpu.mjs": "export const SIZE = 4;\nexport function make(gl) { return gl.createTexture(); }\n"
        "export default function free(gl, t) { gl.deleteTexture(t); }\n",
    },
}
TEX = DOC + "  const t = gl.createTexture();"
REJECTED = {
    "leak": (TEX + " //!\n  gl.bindTexture(gl.TEXTURE_2D, t);\n}\n", "A1"),
    "unused_result": (DOC + "  gl.createTexture(); //!\n}\n", "A1"),
    "one_field": (DOC + "  const r = { a: gl.createTexture(), b: gl.createTexture() };\n  gl.deleteTexture(r.a); //!\n}\n", "A1"),
    "field_twice": (DOC + "  const r = { a: gl.createTexture(), k: 1 };\n  gl.deleteTexture(r.a);\n  gl.deleteTexture(r.a); //!\n}\n", "A1"),
    "alias_twice": (TEX + "\n  const u = t;\n  gl.deleteTexture(t);\n  gl.deleteTexture(u); //!\n}\n", "A1"),
    "used_after_field": (
        "function show(gl, r) { gl.bindTexture(gl.TEXTURE_2D, r.a); }\n" + DOC
        + "  const r = { a: gl.createTexture(), k: 1 };\n  gl.deleteTexture(r.a);\n  show(gl, r); //!\n}\n", "A1"),
    "second_branch": (TEX + " //!\n  if (on) gl.clear(1); else gl.deleteTexture(t);\n}\n", "A1"),
    "early_return": (TEX + " //!\n  if (on) return;\n  gl.deleteTexture(t);\n}\n", "A1"),
    "return_in_second": (TEX + "\n  if (on) { gl.clear(1); } else { return; } //!\n  gl.deleteTexture(t);\n}\n", "unsupported"),
    "after_branches": (
        TEX + "\n  if (on) gl.deleteTexture(t); else gl.deleteTexture(t);\n  gl.bindTexture(gl.TEXTURE_2D, t); //!\n}\n", "A1"),
    "loop": (TEX + "\n  while (on) gl.clear(1); //!\n  gl.deleteTexture(t);\n}\n", "unsupported"),
    "recursion": ("function a(gl) { a(gl); } //!\n" + DOC + "  a(gl);\n}\n", "unsupported"),
    "unknown_operation": (DOC + "  gl.finish(); //!\n}\n", "unsupported"),
    "unknown_constant": (DOC + "  gl.clear(gl.STENCIL); //!\n}\n", "unsupported"),
    "wrong_resource": (TEX + "\n  gl.deleteBuffer(t); //!\n}\n", "infer"),
    "undocumented": ("/** @param {WebGL2RenderingContext} gl */\nexport function f(gl, x) { gl.clear(x); } //!\n", "infer"),
    "two_contexts": (
        "/**\n * @param {WebGL2RenderingContext} a\n * @param {WebGL2RenderingContext} b\n */\n"
        "export function f(a, b) { a.clear(1); } //!\n", "unsupported"),
    "assignment": (DOC + "  let n = 1;\n  n = 2; //!\n  gl.clear(n);\n}\n", "unsupported"),
    "missing_value": (DOC + "  if (on) { return 1; } //!\n}\n".replace(" //!", ""), "unsupported"),
    "module_array_read": ("const all = [];\n" + TEX + "\n  all.push(t);\n  gl.clear(all.length); //!\n}\n", "unsupported"),
    "duplicate": (DOC + "  const on = 1; //!\n}\n", "syntax"),
    "string_directive": (DOC + "  gl.clear(x + \"1\"); //!\n}\n", "unsupported"),
}


class Core:
    """Decode and evaluate the part of Core that a GPU library uses."""

    def __init__(self, data):
        self.data, self.p = data, 20
        assert data[:12] == b"OSNC\1\0\0\0DATA"
        self.many(self.enum)
        self.effects = self.many(self.effect)
        self.functions = self.many(self.function)

    def byte(self):
        self.p += 1
        return self.data[self.p - 1]

    def int(self):
        self.p += 4
        return unpack_from("<I", self.data, self.p - 4)[0]

    def word(self):
        self.p += 8
        return unpack_from("<Q", self.data, self.p - 8)[0]

    def many(self, item):
        return [item() for _ in range(self.word())]

    def text(self):
        n = self.word()
        self.p += n
        return self.data[self.p - n:self.p].decode()

    def span(self):
        return self.int(), self.int(), self.int()

    def kind(self):
        tag = self.byte()
        if tag == 2:
            self.p += 2
        elif tag == 3:
            self.byte()
        elif tag == 7:
            self.byte()
            assert self.byte() == 3
            self.word()
            self.kind()
        elif tag == 8:
            self.word()
            assert self.word() == 0
        else:
            assert tag in (0, 1), tag

    def region(self):
        self.text()
        assert self.byte() == 1

    def enum(self):
        self.byte(), self.text(), self.word()
        assert (self.byte(), self.byte()) == (0, 3)
        self.many(lambda: (self.text(), self.many(self.kind)))
        self.many(self.int), self.word(), self.span()

    def effect(self):
        name = self.text()
        assert self.word() == 0 and self.byte() == 1
        operations = self.many(self.operation)
        self.span()
        return name, operations

    def operation(self):
        name = self.text()
        self.many(self.region), self.many(self.kind), self.many(self.int), self.kind()
        self.p += 17
        return name

    def function(self):
        assert self.word() == 0
        name = self.text()
        self.many(self.region)
        params = self.many(lambda: (self.int(), self.kind())[0])
        self.kind()
        self.many(lambda: (self.word(), self.word()))
        self.p += 67
        body = self.expression()
        self.span()
        return name, params, body

    def atom(self):
        tag = self.byte()
        if tag == 0:
            return "var", self.int()
        if tag == 3:
            self.p += 9
            return "value", unpack_from("<d", self.data, self.p - 9)[0]
        if tag == 4:
            return "value", bool(self.byte())
        assert tag == 5, tag
        return "value", None

    def arm(self):
        self.word(), self.word()
        arm = self.many(self.int), self.expression()
        self.span()
        return arm

    def expression(self):
        tag = self.byte()
        if tag == 0:
            e = tag, self.atom()
        elif tag == 1:
            e = tag, self.int(), self.expression(), self.expression()
        elif tag == 2:
            e = tag, self.atom(), self.expression(), self.expression()
        elif tag == 3:
            e = tag, self.byte(), self.atom(), self.atom()
        elif tag == 5:
            assert (self.byte(), self.byte()) == (0, 1)
            e = tag, self.atom()
        elif tag == 14:
            e = tag, self.int()
        elif tag == 15:
            e = tag, self.int(), (self.byte(), self.word(), self.word())[2]
        elif tag == 21:
            e = tag, self.int(), (self.byte(), self.int())[1], self.expression()
        elif tag == 28:
            self.word(), self.word(), self.word()
            e = tag, self.many(self.atom)
        elif tag == 29:
            e = tag, self.atom(), self.many(self.arm)[0]
        elif tag == 30:
            e = tag, self.word(), (self.word(), self.many(self.atom))[1]
        else:
            assert tag == 31, tag
            e = tag, self.word(), (self.word(), self.word(), self.many(self.atom))[1:]
        self.span()
        return e

    def run(self, name, args, perform):
        target = [f for f in self.functions if f[0] == name][-1]
        return self.call(target, args, perform)

    def call(self, function, args, perform):
        _, params, body = function
        assert len(params) == len(args)
        env = dict(zip(params, args))

        def read(atom):
            return env[atom[1]] if atom[0] == "var" else atom[1]

        def go(e):
            tag = e[0]
            if tag == 0:
                return read(e[1])
            if tag == 1:
                env[e[1]] = go(e[2])
                return go(e[3])
            if tag == 2:
                return go(e[2] if read(e[1]) else e[3])
            if tag == 3:
                a, b = read(e[2]), read(e[3])
                if e[1] == 3 and b == 0:
                    return a * float("inf") if str(b)[0] != "-" else a * float("-inf")
                return [a + b, a - b, a * b][e[1]] if e[1] < 3 else a / b if e[1] == 3 else {14: a == b, 15: a < b, 16: a <= b}[e[1]]
            if tag == 5:
                return float(read(e[1]))
            if tag == 14:
                return len(env[e[1]])
            if tag == 15:
                return env[e[1]][e[2]]
            if tag == 21:
                env[e[2]] = env[e[1]]
                return go(e[3])
            if tag == 28:
                return [read(a) for a in e[1]]
            if tag == 29:
                env.update(zip(e[2][0], read(e[1])))
                return go(e[2][1])
            values = [read(a) for a in e[2][-1]] if tag == 31 else [read(a) for a in e[2]]
            if tag == 30:
                return self.call(self.functions[e[1]], values, perform)
            return perform(self.effects[e[1]][1][e[2][0]], values)

        return go(body)


def show(x):
    if isinstance(x, list):
        return f"[{len(x)}]"
    if isinstance(x, float):
        return "-0" if str(x) == "-0.0" else str(int(x)) if x == x and abs(x) < 1e15 and x == int(x) else repr(x)
    return {None: "undefined", True: "true", False: "false"}.get(x, x)


def recorded(data):
    core, lines = Core(data), []
    for n, on, x in CALLS:
        made = 0

        def perform(name, values):
            nonlocal made
            lines.append(" ".join([name, *map(show, values)]))
            if name.startswith("create"):
                made += 1
                return f"#{made}"

        result = core.run("f", [[0.0] * n, on, float(x)], perform)
        lines.append("= " + show(result))
    return lines


RECORDER = """import { f } from %s;
const show = (x) => x instanceof Float32Array ? `[${x.length}]` : Object.is(x, -0) ? "-0" : x === Infinity ? "inf" : String(x);
const names = %s;
for (const [n, on, x] of %s) {
  let made = 0;
  const gl = new Proxy({}, { get: (_, name) => name in names ? names[name] : (...values) => {
    console.log([name, ...values.map(show)].join(" "));
    if (name.startsWith("create")) return `#${++made}`;
  } });
  console.log("= " + show(f(gl, new Float32Array(n), on, x)));
}
"""


def write(base, modules):
    if isinstance(modules, str):
        modules = {"main.mjs": modules}
    for name, text in modules.items():
        (base / name).write_text(text)
    return base / "main.mjs", base / "case.osnc"


def accepted(base, name, node):
    source, package = write(base, ACCEPTED[name])
    subprocess.run(["target/osnovajs", source, package], check=True)
    subprocess.run(["osnova", "check", package], check=True, capture_output=True)
    lines = recorded(package.read_bytes())
    expected = Path(__file__).with_name("ownership.txt").read_text().split("## ")
    want = next(part for part in expected if part.startswith(name + "\n")).splitlines()[1:]
    if node:
        constants = dict(re.findall(r"^constant (\w+) (\d+)$", Path("contracts/webgl2.txt").read_text(), re.M))
        run = base / "run.mjs"
        run.write_text(RECORDER % (json.dumps("./main.mjs"), json.dumps({k: int(v) for k, v in constants.items()}), json.dumps(CALLS)))
        actual = subprocess.run(["node", run], capture_output=True, text=True, check=True).stdout.splitlines()
        assert actual == lines, (name, [pair for pair in zip(actual, lines) if pair[0] != pair[1]][:3])
    assert lines == want, (name, [pair for pair in zip(lines, want) if pair[0] != pair[1]][:3])


def rejected(base, name, _):
    text, code = REJECTED[name]
    source, package = write(base, text)
    result = subprocess.run(["target/osnovajs", source, package], capture_output=True, text=True)
    if code == "A1":
        assert result.returncode == 0, (name, result)
        result = subprocess.run(["osnova", "check", package], capture_output=True, text=True)
    else:
        assert not package.exists(), name
    found = re.search(r"error\[([^]]+)\][^\n]*\n\s*--> (.+?):(\d+):\d+", result.stderr)
    line = next((i for i, row in enumerate(text.splitlines(), 1) if "//!" in row), None)
    assert result.returncode == 1 and found and found[1] == code and found[2] == str(source), (name, result.stderr)
    assert line is None or int(found[3]) == line, (name, line, result.stderr)


def run(item):
    check, name, node = item
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder), name, node)
    return name


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run without -O to validate results")
    node = "--node" in sys.argv
    work = [(accepted, name, node) for name in ACCEPTED] + [(rejected, name, node) for name in REJECTED]
    with ThreadPoolExecutor(4) as pool:
        for name in pool.map(run, work):
            print(f"{name}: passed")

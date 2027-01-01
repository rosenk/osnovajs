// Independent test oracle. No JS engine is involved in building the compiler.
const ts = require("typescript");
const fs = require("node:fs");
const { createHash } = require("node:crypto");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const root = fs.realpathSync(process.argv[2]);
const out = "target/type-reference";
fs.mkdirSync(out, { recursive: true });
const files = fs
  .readdirSync(root + "/src")
  .filter((x) => x.endsWith(".js"))
  .sort()
  .map((x) => root + "/src/" + x)
  .concat(
    ["core", "module"].map(
      (x) => root + "/node_modules/three/build/three." + x + ".js",
    ),
  );
const program = ts.createProgram(files, {
  allowJs: true,
  checkJs: true,
  noEmit: true,
  strictNullChecks: true,
  types: [],
  target: ts.ScriptTarget.ESNext,
  module: ts.ModuleKind.ESNext,
  moduleResolution: ts.ModuleResolutionKind.Bundler,
});
const checker = program.getTypeChecker();
const F = ts.TypeFlags;
function kind(t, depth = 0) {
  if (!t || depth > 3) return "?";
  if (t.flags & F.NumberLike) return "number";
  if (t.flags & F.StringLike) return "string";
  if (t.flags & F.BooleanLike) return "boolean";
  if (t.flags & F.Null) return "null";
  if (t.flags & F.Undefined) return "undefined";
  if (t.isUnion()) {
    const choices = new Set(t.types.map((x) => kind(x, depth + 1)));
    return choices.size === 1 ? [...choices][0] : "?";
  }
  if (!(t.flags & F.Object)) return "?";
  if (checker.isArrayType(t))
    return "array:" + kind(checker.getElementTypeOfArrayType(t), depth + 1);
  if (t.getCallSignatures().length || t.getConstructSignatures().length)
    return "function";
  if (t.symbol?.flags & ts.SymbolFlags.Class) return "class:" + t.symbol.name;
  if (t.symbol?.name === "__object" || t.symbol?.name === "__type")
    return (
      "record:" +
      JSON.stringify(
        t
          .getProperties()
          .map((p) => p.name)
          .sort(),
      )
    );
  return "?";
}
const functions = [],
  scripts = new Map();
let expressions = 0;
console.log("TypeScript", ts.version);
const inventory = new Map();
const project = execFileSync("target/osnovajs", ["--project-types", ...files], {
  encoding: "utf8",
  maxBuffer: 8 * 1024 * 1024,
});
let group = [];
for (const row of project.trimEnd().split("\n")) {
  const columns = row.split("\t");
  const file = files[inventory.size];
  if (columns[0] === "fully-typed") {
    if (!file || Number(columns[5]) !== group.length) throw Error(row);
    inventory.set(file, group);
    group = [];
  } else {
    if (columns[0] !== file) throw Error(row);
    group.push(row);
  }
}
if (inventory.size !== files.length || group.length) throw Error("incomplete project");
const sources = {};
for (const file of files) {
  const src = program.getSourceFile(file);
  const name = path.basename(file);
  sources[name] = createHash("sha256").update(src.text).digest("hex");
  const offsets = new Uint32Array(src.text.length + 1);
  let byte = 0,
    index = 0;
  for (const ch of src.text) {
    byte += Buffer.byteLength(ch);
    index += ch.length;
    offsets[index] = byte;
  }
  const spans = new Map();
  const lines = [];
  function visit(n) {
    if (ts.isExpression(n))
      lines.push([
        offsets[n.getStart(src)],
        offsets[n.end],
        kind(checker.getTypeAtLocation(n)),
      ]);
    if (ts.isFunctionLike(n) && n.body) spans.set(offsets[n.end], n);
    ts.forEachChild(n, visit);
  }
  visit(src);
  fs.writeFileSync(out + "/" + name + ".json", JSON.stringify(lines));
  expressions += lines.length;
  const rows = inventory.get(file);
  const edits = [];
  for (const row of rows) {
    const [, a, b, ours, detail, ...facts] = row.split("\t");
    const n = spans.get(+b);
    if (
      !n ||
      ![
        n.getStart(src),
        n.parameters.pos - 1,
        ...n.getChildren(src).map((x) => x.getStart(src)),
      ].some((x) => offsets[x] === +a)
    )
      throw Error("unmatched " + row + " " + n?.getText(src).slice(0, 60));
    const signature = checker.getSignatureFromDeclaration(n);
    spans.delete(+b);
    const id = functions.length;
    const params = n.parameters.map((p) => [
      p.name.getText(src),
      kind(checker.getTypeAtLocation(p)),
    ]);
    const inferred = n.parameters.map(() => "unknown");
    for (const fact of facts) {
      const [pos, type] = fact.split("=");
      const index = n.parameters.findIndex(
        (p) => ts.isIdentifier(p.name) && offsets[p.name.getStart(src)] === +pos,
      );
      if (index < 0 || !type || inferred[index] !== "unknown") throw Error(row);
      inferred[index] = type;
    }
    const documentedArrays = n.parameters.map((p) => {
      const tag = ts.getJSDocParameterTags(p).find((t) =>
        /^Array(?:<.*>)?$/.test(t.typeExpression?.type.getText(src) ?? ""),
      );
      return tag ? src.getLineAndCharacterOfPosition(tag.getStart(src)).line + 1 : 0;
    });
    functions.push({
      documentedArrays,
      inferred,
      detail,
      name,
      a: +a,
      b: +b,
      ours,
      reference: kind(checker.getReturnTypeOfSignature(signature)),
      params,
    });
    const names = n.parameters.map((p) =>
      ts.isIdentifier(p.name) ? p.name.text : "globalThis.__skipArg",
    );
    const probe =
      "globalThis.__counts[" +
      id +
      "]++<128&&globalThis.__observeArgs(" +
      id +
      ",[" +
      names.join(",") +
      "])";
    const wrap = (e) => {
      edits.push([e.getStart(src), "globalThis.__observeResult(" + id + ",("]);
      edits.push([e.end, "))"]);
    };
    if (ts.isBlock(n.body)) {
      if (names.length) edits.push([n.body.getStart(src) + 1, probe + ";"]);
      function returns(e) {
        if (ts.isFunctionLike(e)) return;
        if (
          ts.isReturnStatement(e) &&
          e.expression &&
          !n.asteriskToken &&
          !n.modifiers?.some((m) => m.kind === ts.SyntaxKind.AsyncKeyword)
        )
          wrap(e.expression);
        ts.forEachChild(e, returns);
      }
      returns(n.body);
    } else {
      edits.push([n.body.getStart(src), "(" + probe + ","]);
      wrap(n.body);
      edits.push([n.body.end, ")"]);
    }
  }
  let pos = 0,
    text = "";
  for (const [at, insert] of edits.sort((a, b) => a[0] - b[0])) {
    text += src.text.slice(pos, at) + insert;
    pos = at;
  }
  scripts.set("/" + path.relative(root, file), text + src.text.slice(pos));
  console.log(name, lines.length, rows.length);
}
fs.writeFileSync(out + "/functions.json", JSON.stringify(functions));

function observe() {
  const values = new Map(),
    objects = new WeakMap();
  globalThis.__counts = new Uint32Array(65536);
  const returns = new Uint32Array(65536);
  globalThis.__skipArg = Symbol();
  function tag(x) {
    if (x === null) return "null";
    if (typeof x !== "object") return typeof x;
    if (objects.has(x)) return objects.get(x);
    objects.set(x, "?");
    let t = "?";
    try {
      const cls = Object.getOwnPropertyDescriptor(
        Object.getPrototypeOf(x) || {},
        "constructor",
      )?.value?.name;
      if (Array.isArray(x)) {
        const types = new Set();
        for (let i = 0; i < Math.min(16, x.length); i++)
          types.add(tag(Object.getOwnPropertyDescriptor(x, i)?.value));
        t = "array:" + (types.size === 1 ? [...types][0] : "?");
      } else if (cls && cls !== "Object") t = "class:" + cls;
      else t = "record:" + JSON.stringify(Object.keys(x).sort());
    } catch {}
    objects.set(x, t);
    return t;
  }
  function note(key, x) {
    if (x === globalThis.__skipArg) return;
    if (!values.has(key)) values.set(key, new Set());
    values.get(key).add(tag(x));
  }
  globalThis.__observeArgs = (id, args) => {
    for (let i = 0; i < args.length; i++) note(id + ":" + i, args[i]);
  };
  globalThis.__observeResult = (id, x) => {
    if (returns[id]++ < 128) note(String(id), x);
    return x;
  };
  globalThis.__types = () =>
    Object.fromEntries([...values].map(([k, v]) => [k, [...v].sort()]));
}

async function record() {
  const browser = await require("playwright").chromium.launch({
    args: ["--enable-unsafe-swiftshader"],
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 640, height: 360 },
    });
    await page.addInitScript(observe);
    const failures = [];
    page.on("pageerror", (e) => failures.push(e.message));
    page.on("requestfailed", (r) =>
      console.warn("unavailable resource:", new URL(r.url()).pathname),
    );
    page.on("console", (m) => {
      if (m.type() === "error") console.error(m.text().slice(0, 320));
    });
    await page.route("**/*", (route) => {
      const url = new URL(route.request().url());
      if (url.origin !== "https://test.invalid") return route.abort();
      const p = url.pathname;
      if (scripts.has(p))
        return route.fulfill({
          contentType: "text/javascript",
          body: scripts.get(p),
        });
      if (p === "/") return route.fulfill({ path: root + "/index.html" });
      if (p.startsWith("/assets/") && fs.existsSync(root + p))
        return route.fulfill({ path: root + p });
      return route.abort();
    });
    await page.goto("https://test.invalid/?qa", { waitUntil: "commit" });
    await page.waitForFunction(
      () => !!window.testRide,
      {},
      { timeout: 150000 },
    );
    console.log("game ready");
    await page.evaluate(() => document.querySelector("#free").click());
    await page.keyboard.down("ArrowUp");
    await page.waitForFunction(
      () => window.testRide.ticks >= 30,
      {},
      { timeout: 60000 },
    );
    const result = await page.evaluate(() => ({
      mode: testRide.mode,
      ticks: testRide.ticks,
      values: __types(),
    }));
    if (failures.length || result.mode !== "race")
      throw Error(JSON.stringify({ failures, mode: result.mode }));
    console.log(result.mode, result.ticks);
    fs.writeFileSync(out + "/observations.json", JSON.stringify(result));
    return result.values;
  } finally {
    await browser.close();
  }
}

function parameterKind(value) {
  return value.startsWith("class:") ? value : value.split(":")[0];
}

function report(values) {
  const results = [];
  for (const [i, f] of functions.entries()) {
    const observed = values[i] || [];
    const known = new Set(observed.filter((t) => t !== "?"));
    if (f.reference !== "?") known.add(f.reference);
    const status = !known.size
      ? "no reference"
      : f.ours === "unknown"
        ? "missing"
        : [...known].every((t) => t.split(":")[0] === f.ours)
          ? "agree"
          : "conflict";
    results.push({
      ...f,
      observed,
      status,
      arguments: f.params.map((_, j) => values[i + ":" + j] || []),
    });
  }
  fs.writeFileSync(out + "/comparison.json", JSON.stringify(results));
  console.log("expressions", expressions);
  console.log(
    "source functions agree conflict missing no-reference observed-params total-params inferred-all inferred-observed param-agree param-conflict",
  );
  for (const name of ["game", "three.core.js", "three.module.js", "total"]) {
    const rows = results.filter(
      (f) =>
        name === "total" ||
        (name === "game" ? !f.name.startsWith("three.") : name === f.name),
    );
    const args = rows.flatMap((f) => f.arguments);
    const evidence = rows.flatMap((f) =>
      f.arguments.map((values, j) => ({
        type: f.inferred[j],
        kinds: [...new Set(values.filter((x) => x !== "?").map(parameterKind))],
      })),
    );
    const observed = evidence.filter((e) => e.kinds.length);
    const compared = observed.filter((e) => e.type !== "unknown");
    const agree = compared.filter((e) => e.kinds.every((k) => k === e.type));
    console.log(
      name,
      rows.length,
      ...["agree", "conflict", "missing", "no reference"].map(
        (s) => rows.filter((r) => r.status === s).length,
      ),
      observed.length,
      args.length,
      evidence.filter((e) => e.type !== "unknown").length,
      compared.length,
      agree.length,
      compared.length - agree.length,
    );
  }
  for (const r of results) {
    r.inferred.forEach((type, j) => {
      const kinds = r.arguments[j].filter((x) => x !== "?").map(parameterKind);
      if (r.documentedArrays[j] && kinds.some((x) => x !== "array"))
        console.log("array contract", r.name, r.documentedArrays[j], r.params[j][0], kinds.join(","));
      if (type !== "unknown" && kinds.some((x) => x !== type)) {
        console.log("parameter conflict", r.name, r.a, r.params[j][0], type, kinds);
        process.exitCode = 1;
      }
    });
  }
  const baseline = process.argv.find((arg) => arg.startsWith("--baseline="));
  if (baseline && Object.keys(values).length) {
    const key = (f) => [f.name, f.a, f.b].join(":");
    const current = new Map(results.map((f) => [key(f), f]));
    const cohort = JSON.parse(fs.readFileSync(baseline.slice(11), "utf8"))
      .filter((f) => !f.name.startsWith("three.") && f.ours === "unknown" &&
        f.params.length && f.arguments.every((xs) => xs.filter((x) => x !== "?").length === 1))
      .map((f) => {
        if (!current.has(key(f))) throw Error("missing baseline function " + key(f));
        return current.get(key(f));
      });
    const reasons = new Map();
    for (const f of cohort) {
      if (f.detail === "fully-typed") continue;
      const reason = f.detail === "result-only" && f.inferred.includes("unknown")
        ? "result only, unresolved parameters" : f.detail;
      reasons.set(reason, (reasons.get(reason) || 0) + 1);
    }
    console.log("baseline game functions", cohort.length,
      "fully-typed", cohort.filter((f) => f.detail === "fully-typed").length,
      "known result", cohort.filter((f) => f.ours !== "unknown").length);
    for (const [reason, count] of [...reasons].sort((a,b) => b[1] - a[1]).slice(0, 3))
      console.log(count, reason);
  }
  for (const r of results.filter((r) => r.status === "conflict")) {
    console.log(r.name, r.a, r.b, r.ours, r.reference, r.observed);
    process.exitCode = 1;
  }
}
fs.writeFileSync(out + "/sources.json", JSON.stringify(sources));
console.log("TypeScript only");
report({});
if (process.argv.includes("--observe"))
  record().then((values) => {
    console.log("TypeScript and browser");
    report(values);
  });

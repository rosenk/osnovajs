let s = ""; for (let i = 0; i < 5; i++) s += i; const t = s; s += "x"; const u = t + "y"; console.log(s, t, u, s > t, "B" < "a", "" < "a");
console.log(0 || null, 0 ?? 1, "" || "e", null ?? undefined, NaN || "n", false && 1, "q" && 2, !"", !!"a", !0);
console.log(1 / 0, -1 / 0, 0 / 0, 5 % 0, -5 % 5, 5 % Infinity, 1e300 * 1e10, -0, [-0].join());
console.log(typeof null, typeof undefined, typeof (() => 1), typeof "", typeof 1, typeof true, typeof {}, typeof []);
console.log(1 == 1, null == undefined, null == 0, "a" != "b", 1 !== 1);
console.log(5 & 3, 5 | 3, 5 ^ 3, -5 >> 1, -5 >>> 30, 1 << 33, 2147483648 | 0, 4294967297 & 3, 1.9 | 0, -1.9 | 0, NaN | 0);
console.log(`a${1 + 1}b${"c"}${true}${null}${-0}`, "tab\tq\"'\\", 'x\x41');
console.log(Math.round(2.5), Math.round(-2.5), Math.round(0.49999999999999994), Math.trunc(-0.9), Math.abs(-3), Math.sqrt(2));
console.log(Math.min(0, -0), Math.max(-0, 0), Math.ceil(1.2), Math.ceil(-0.5), Math.max(1, NaN), Math.max(), Math.floor(-1.5));
const n = null, d = { v: { w: 0 } }; console.log(n?.x, n?.x.y.z, d?.v?.w, d.v?.w ?? 4, n?.[0], d.v.w || 8);
const q = { a: 1, ...{ b: 2, a: 5 }, c: 3 }; console.log(q.a, q.b, q.c, "héé".length, "abc"[1], String(12) + 1, Boolean(""));
let e = 0; e ||= 4; e &&= e + 1; e ??= 9; console.log(e, 0.1 + 0.2, 1e21, 1 / 3);
const g = { h: null, k: (x) => ({ v: x }), list: [(x) => x + 1] };
console.log(g.h?.a.b.c(), g.h?.[0].a, g?.k(3).v, g.k?.(4)?.v, g.list[0](1), g.h?.k(g.k(1).v) ?? "e");

// A text longer than one short name.
console.log("A long line of text has more than sixty-four bytes, and each of them must be in the output.");
let digits = "";
for (let i = 0; i < 300; i++) digits += String(i % 10);
console.log(digits.length, digits);

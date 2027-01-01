// aspect: missing-values
// expect: run
// stdout: 7
// stdout: 3
const o = { a: null, b: { c: 3 } };
console.log(o.a?.c ?? 7);
console.log(o.b?.c ?? 7);

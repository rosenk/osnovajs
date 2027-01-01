// aspect: dynamic
// expect: run
// stdout: 3
// note: The keys are constants, so each read names one known field.
const o = { a: 1, b: 2 };
let s = 0;
for (const k of ["a", "b"]) s += o[k];
console.log(s);

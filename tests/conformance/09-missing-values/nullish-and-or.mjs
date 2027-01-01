// aspect: missing-values
// expect: run
// stdout: d
// stdout: 0
// stdout: 5
const v = null;
console.log(v ?? "d");
console.log(0 ?? 5);
console.log(0 || 5);

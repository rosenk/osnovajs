// aspect: records
// expect: run
// stdout: 1
// stdout: 5
const a = { v: 1 };
const b = { ...a };
b.v = 5;
console.log(a.v);
console.log(b.v);

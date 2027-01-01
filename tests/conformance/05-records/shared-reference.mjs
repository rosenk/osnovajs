// aspect: records
// expect: run
// stdout: 5
// note: a and b are one object. A translation that copies the record prints 1 and is wrong.
const a = { v: 1 };
const b = a;
b.v = 5;
console.log(a.v);

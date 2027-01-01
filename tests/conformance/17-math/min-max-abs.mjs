// aspect: math
// expect: run
// env: args
// args: 3 -7
// stdout: -7
// stdout: 3
// stdout: 10
// stdout: -1
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log(Math.min(a, b));
console.log(Math.max(a, b, 0));
console.log(Math.abs(a - b));
console.log(Math.min(Math.max(b, -1), 1));

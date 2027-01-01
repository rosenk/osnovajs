// aspect: math
// expect: run
// env: args
// args: 3000000000.7 7
// stdout: -1294967296
// stdout: 3000000000
// stdout: -1294967296
// stdout: 1000000000
// stdout: 4.699999809265137
// stdout: -474836480
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log(a | 0);
console.log(a >>> 0);
console.log(~~a);
console.log(Math.fround(a / 3));
console.log(a % b);
console.log(Math.imul(a, b));

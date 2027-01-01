// aspect: math
// expect: run
// env: args
// args: 1
// stdout: Infinity
// stdout: NaN
// stdout: false
// stdout: false
// stdout: NaN
const a = Number(process.argv[2]);
const inf = a / 0;
console.log(inf);
console.log(inf - inf);
console.log(Number.isFinite(inf));
console.log(0 * inf === 0);
console.log(Math.max(a, inf - inf));

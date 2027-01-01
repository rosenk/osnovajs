// aspect: collections
// expect: run
// env: args
// args: 5
// stdout: 5
// stdout: 2.5
let n = Number(process.argv[2]);
if (!(Number.isInteger(n) && n >= 0 && n <= 64)) n = 64;
const xs = new Float32Array(n);
xs.fill(0.5);
console.log(xs.length);
console.log(xs.reduce((s, x) => s + x, 0));

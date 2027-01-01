// aspect: input
// expect: run
// env: args
// args: 5
// stdout: 30
// stdout: 16
// stdout: 5
// note: The array has at most 16 elements.
let n = Number(process.argv[2]);
if (!(n >= 0 && n <= 16)) n = 16;
const xs = [];
for (let i = 0; i < n; i++) xs.push(i * i);
let s = 0;
for (const x of xs) s += x;
console.log(s);
console.log(xs.length > 0 ? xs[xs.length - 1] : -1);
console.log(xs.length);

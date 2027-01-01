// aspect: math
// expect: run
// env: args
// args: 2 3
// stdout: 1.4142135623730951
// stdout: 1.2599210498948732
// stdout: 8
// stdout: 1.4142135623730951
// stdout: 3.6055512754639896
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log(Math.sqrt(a));
console.log(Math.cbrt(a));
console.log(a ** b);
console.log(Math.pow(a, 0.5));
console.log(Math.hypot(a, b));

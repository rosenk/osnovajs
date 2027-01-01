// aspect: math
// expect: run
// env: args
// args: 1
// stdout: 0.23645552527159452
// stdout: 0.3692706737201661
// stdout: 0.5042420323006809
// note: A generator with 32-bit wrapping arithmetic.
const a = Number(process.argv[2]);
let seed = a >>> 0;
function next() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed / 4294967296;
}
console.log(next());
console.log(next());
console.log(next());

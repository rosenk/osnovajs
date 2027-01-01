// aspect: simulation
// expect: run
// env: args
// args: 12.5
// stdout: 12.5
// stdout: 12.5
// stdout: 10.5
// note: best is undefined before the first lap.
const a = Number(process.argv[2]);
let best;
function record(t) {
  best = Math.min(best ?? Infinity, t);
  return best;
}
console.log(record(a));
console.log(record(a + 1));
console.log(record(a - 2));

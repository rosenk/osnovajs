// aspect: input
// expect: run
// env: args
// args: 2 7
// stdout: 30
// stdout: -1
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const xs = [10, 20, 30];
function at(i) {
  return Number.isInteger(i) && i >= 0 && i < xs.length ? xs[i] : -1;
}
console.log(at(a));
console.log(at(b));

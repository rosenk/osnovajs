// aspect: patterns
// expect: run
// env: args
// args: 5
// stdout: 5
// note: The depth is at most 64.
let n = Number(process.argv[2]);
if (!(Number.isInteger(n) && n >= 0 && n <= 64)) n = 64;
function countdown(k) {
  return k <= 0 ? 0 : 1 + countdown(k - 1);
}
console.log(countdown(n));

// aspect: patterns
// expect: reject osnova A4
// env: args
// note: The stack has no bound for an unknown depth.
const a = Number(process.argv[2]);
function countdown(n) {
  return n <= 0 ? 0 : 1 + countdown(n - 1); //!
}
console.log(countdown(a));

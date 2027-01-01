// aspect: missing-values
// expect: run
// stdout: 2
// stdout: 0
const m = new Map([["a", 1]]);
function next(k) {
  const v = m.get(k);
  return v === undefined ? 0 : v + 1;
}
console.log(next("a"));
console.log(next("b"));

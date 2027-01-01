// aspect: patterns
// expect: run
// env: args
// args: 0.5
// stdout: 0.1
// stdout: 0.016000000000000014
// stdout: 0
const a = Number(process.argv[2]);
let previous = 0;
function delta(now) {
  const dt = Math.min(Math.max(now - previous, 0), 0.1);
  previous = now;
  return dt;
}
console.log(delta(a));
console.log(delta(a + 0.016));
console.log(delta(a));

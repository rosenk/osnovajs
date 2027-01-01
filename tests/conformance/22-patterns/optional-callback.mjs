// aspect: patterns
// expect: run
// env: args
// args: 4
// stdout: 3
// stdout: 30
// stdout: 1
const a = Number(process.argv[2]);
function finish(time, onDone) {
  const stars = time < 5 ? 3 : 1;
  onDone?.(stars);
  return stars;
}
let shown = 0;
console.log(finish(a, (s) => (shown = s * 10)));
console.log(shown);
console.log(finish(a + 2));

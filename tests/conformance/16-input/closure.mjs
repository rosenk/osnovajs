// aspect: input
// expect: run
// env: args
// args: 5
// stdout: 10
const a = Number(process.argv[2]);
function make(step) {
  let n = 0;
  return () => (n += step);
}
const next = make(a);
next();
console.log(next());

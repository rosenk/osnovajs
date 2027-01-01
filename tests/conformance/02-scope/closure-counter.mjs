// aspect: scope
// expect: run
// stdout: 2
// note: The closure owns mutable state that outlives the call to make.
function make() {
  let n = 0;
  return () => ++n;
}
const next = make();
next();
console.log(next());

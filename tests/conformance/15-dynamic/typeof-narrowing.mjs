// aspect: dynamic
// expect: run
// stdout: 2
// stdout: 2
function size(x) {
  return typeof x === "number" ? x + 1 : x.length;
}
console.log(size(1));
console.log(size("ab"));

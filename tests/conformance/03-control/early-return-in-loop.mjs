// aspect: control
// expect: run
// stdout: 3
// stdout: -1
function first(xs) {
  for (const x of xs) {
    if (x > 2) return x;
  }
  return -1;
}
console.log(first([1, 2, 3, 4]));
console.log(first([1]));

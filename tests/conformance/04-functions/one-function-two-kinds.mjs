// aspect: functions
// expect: run
// stdout: 1
// stdout: a
// note: The right translation makes one copy of the function for each kind of argument.
function same(x) {
  return x;
}
console.log(same(1));
console.log(same("a"));

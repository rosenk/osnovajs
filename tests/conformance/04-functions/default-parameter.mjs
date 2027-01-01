// aspect: functions
// expect: run
// stdout: 3
// stdout: 6
function f(a, b = a * 2) {
  return a + b;
}
console.log(f(1));
console.log(f(1, 5));

// aspect: control
// expect: run
// stdout: low
// stdout: mid
// stdout: high
function name(k) {
  switch (k) {
    case 1:
    case 2:
      return "low";
    case 3:
      return "mid";
    default:
      return "high";
  }
}
console.log(name(2));
console.log(name(3));
console.log(name(9));

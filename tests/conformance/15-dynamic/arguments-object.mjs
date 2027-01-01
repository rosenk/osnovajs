// aspect: dynamic
// expect: run
// stdout: 3
// decision: open - the number of arguments is known at each call. Recommended: accept this use and reject arguments that escapes.
function count() {
  return arguments.length;
}
console.log(count(1, 2, 3));

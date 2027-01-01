// aspect: control
// expect: run
// stdout: boom
// stdout: after
function fail() {
  throw new Error("boom");
}
try {
  fail();
  console.log("not reached");
} catch (e) {
  console.log(e.message);
}
console.log("after");

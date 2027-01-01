// aspect: input
// expect: run
// env: args
// args: 0
// stdout: zero
const a = Number(process.argv[2]);
function inverse(x) {
  if (x === 0) throw new Error("zero");
  return 1 / x;
}
try {
  console.log(inverse(a));
} catch (e) {
  console.log(e.message);
}

// aspect: collections
// expect: run
// env: args
// args: 2
// stdout: abde
// stdout: 4
const a = Number(process.argv[2]);
const xs = ["a", "b", "c", "d", "e"];
if (Number.isInteger(a) && a >= 0 && a < xs.length) xs.splice(a, 1);
console.log(xs.join(""));
console.log(xs.length);

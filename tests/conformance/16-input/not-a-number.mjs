// aspect: input
// expect: run
// env: args
// args: abc
// stdout: not a number
const a = Number(process.argv[2]);
console.log(Number.isNaN(a) ? "not a number" : a * 2);

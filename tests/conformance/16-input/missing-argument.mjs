// aspect: input
// expect: run
// env: args
// args:
// stdout: none
// note: The argument list can be shorter than the index.
const x = process.argv[2];
console.log(x === undefined ? "none" : x);

// aspect: input
// expect: run
// env: args
// args: 1 3
// stdout: 0.3333333333333333
// note: The program formats a number that is not known at compile time.
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log(a / b);

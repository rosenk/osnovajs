// aspect: input
// expect: run
// env: args
// args: 3 9
// stdout: second
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log(a > b ? "first" : "second");

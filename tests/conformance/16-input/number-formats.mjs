// aspect: input
// expect: run
// env: args
// args: 1
// stdout: 1e+21
// stdout: 1e-7
// stdout: -0
// stdout: 0.1
const a = Number(process.argv[2]);
console.log(a * 1e21);
console.log(a / 1e7);
console.log(-a * 0);
console.log(a / 10);

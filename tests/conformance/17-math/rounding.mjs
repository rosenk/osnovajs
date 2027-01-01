// aspect: math
// expect: run
// env: args
// args: 2.5
// stdout: 2
// stdout: 3
// stdout: 3
// stdout: -2
// stdout: -2
// stdout: -1
const a = Number(process.argv[2]);
console.log(Math.floor(a));
console.log(Math.ceil(a));
console.log(Math.round(a));
console.log(Math.round(-a));
console.log(Math.trunc(-a));
console.log(Math.sign(-a));

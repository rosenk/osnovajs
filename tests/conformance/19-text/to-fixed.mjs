// aspect: text
// expect: run
// env: args
// args: 1.005
// stdout: 1.00
// stdout: 100
// stdout: -1.0
// stdout: 0.33500
// note: 1.005 is below 1.005 in binary, so the first line is 1.00.
const a = Number(process.argv[2]);
console.log(a.toFixed(2));
console.log((a * 100).toFixed(0));
console.log((-a).toFixed(1));
console.log((a / 3).toFixed(5));

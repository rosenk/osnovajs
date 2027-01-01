// aspect: math
// expect: run
// env: args
// args: 12.5px
// stdout: NaN
// stdout: 12
// stdout: 12.5
// stdout: 12
const s = process.argv[2];
console.log(Number(s));
console.log(parseInt(s, 10));
console.log(parseFloat(s));
console.log(Number("  12  ") + Number(""));

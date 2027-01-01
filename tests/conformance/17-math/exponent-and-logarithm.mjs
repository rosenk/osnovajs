// aspect: math
// expect: run
// env: args
// args: 2
// stdout: 7.38905609893065
// stdout: 0.6931471805599453
// stdout: 1
// stdout: 0.3010299956639812
const a = Number(process.argv[2]);
console.log(Math.exp(a));
console.log(Math.log(a));
console.log(Math.log2(a));
console.log(Math.log10(a));

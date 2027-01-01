// aspect: text
// expect: run
// env: args
// args: 3.14159 2
// stdout: 3.14
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log(Number.isInteger(b) && b >= 0 && b <= 20 ? a.toFixed(b) : "?");

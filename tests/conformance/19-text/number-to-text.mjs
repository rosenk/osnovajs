// aspect: text
// expect: run
// env: args
// args: 10
// stdout: 10
// stdout: 1010
// stdout: ff
// stdout: 2.5
// stdout: 2
const a = Number(process.argv[2]);
console.log(String(a));
console.log(a.toString(2));
console.log((a * 25.5).toString(16));
console.log((a / 4).toString());
console.log(String(a).length);

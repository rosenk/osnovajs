// aspect: text
// expect: run
// env: args
// args: pear apple
// stdout: false
// stdout: true
// stdout: true
// stdout: apple,pear
const s = process.argv[2];
const t = process.argv[3];
console.log(s < t);
console.log(s === "pear");
console.log(s !== t);
console.log([s, t].sort().join(","));

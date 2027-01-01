// aspect: input
// expect: run
// env: args
// args: hello
// stdout: 5
// stdout: hello!
const s = process.argv[2];
console.log(s.length);
console.log(s + "!");

// aspect: input
// expect: run
// env: args
// args: 1
// stdout: 0.3333333432674408
const a = Number(process.argv[2]);
const t = new Float32Array(4);
t.fill(a / 3);
console.log(t[0]);

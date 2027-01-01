// aspect: input
// expect: run
// env: args
// args: 100
// stdout: 5050
// note: At most 1000 turns for every input, including NaN.
let n = Number(process.argv[2]);
if (!(n <= 1000)) n = 1000;
let s = 0;
for (let i = 1; i <= n; i++) s += i;
console.log(s);

// aspect: vectors
// expect: run
// env: args
// args: 0.1
// stdout: 0.3999999985098839
// stdout: 0.8999999761581421
// note: Each store rounds to binary32, so the sums differ from binary64 sums.
const a = Number(process.argv[2]);
const p = new Float32Array(9);
for (let i = 0; i < 9; i++) p[i] = a * (i + 1);
let cx = 0;
for (let i = 0; i < 9; i += 3) cx += p[i];
console.log(cx / 3);
console.log(p[8]);

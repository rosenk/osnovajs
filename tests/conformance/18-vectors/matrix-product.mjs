// aspect: vectors
// expect: run
// env: args
// args: 0.5
// stdout: 1
// stdout: 0.25
// stdout: 1
// note: Every index is an integer below nine.
const a = Number(process.argv[2]);
function multiply(p, q) {
  const r = new Float32Array(9);
  for (let i = 0; i < 3; i++) {
    for (let j = 0; j < 3; j++) {
      let s = 0;
      for (let k = 0; k < 3; k++) s += p[i * 3 + k] * q[k * 3 + j];
      r[i * 3 + j] = s;
    }
  }
  return r;
}
const t = new Float32Array([1, a, 0, 0, 1, a, 0, 0, 1]);
const r = multiply(t, t);
console.log(r[1]);
console.log(r[2]);
console.log(r[8]);

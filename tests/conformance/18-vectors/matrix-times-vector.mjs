// aspect: vectors
// expect: run
// env: args
// args: 0.5
// stdout: 0.8775825618903728
// stdout: 0.479425538604203
// stdout: 2
// stdout: 3
const a = Number(process.argv[2]);
const c = Math.cos(a);
const s = Math.sin(a);
const m = [c, -s, 0, s, c, 0, 0, 0, 1];
function apply(m, v) {
  return [
    m[0] * v[0] + m[1] * v[1] + m[2] * v[2],
    m[3] * v[0] + m[4] * v[1] + m[5] * v[2],
    m[6] * v[0] + m[7] * v[1] + m[8] * v[2],
  ];
}
const r = apply(m, [1, 0, 2]);
console.log(r[0]);
console.log(r[1]);
console.log(r[2]);
console.log(r.length);

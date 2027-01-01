// aspect: vectors
// expect: run
// env: args
// args: 0.25
// stdout: 12.5
// stdout: 0.15625
// stdout: 1
const a = Number(process.argv[2]);
function lerp(x, y, t) {
  return x + (y - x) * t;
}
function smoothstep(lo, hi, x) {
  const t = Math.min(Math.max((x - lo) / (hi - lo), 0), 1);
  return t * t * (3 - 2 * t);
}
console.log(lerp(10, 20, a));
console.log(smoothstep(0, 1, a));
console.log(smoothstep(0, 1, a + 2));

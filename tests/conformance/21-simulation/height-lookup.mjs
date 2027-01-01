// aspect: simulation
// expect: run
// env: args
// args: 7.25
// stdout: 2.5224426686763763
// stdout: 2.9117534160614014
// stdout: 0
// note: The table is computed once. The index is clamped to the last but one element, and NaN becomes zero.
const a = Number(process.argv[2]);
const heights = new Float32Array(16);
for (let i = 0; i < 16; i++) heights[i] = Math.sin(i * 0.4) * 3 + i * 0.25;
function height(x) {
  if (!(x >= 0)) x = 0;
  let i = Math.floor(x);
  if (i > 14) i = 14;
  const t = Math.min(x - i, 1);
  return heights[i] + (heights[i + 1] - heights[i]) * t;
}
console.log(height(a));
console.log(height(a * 100));
console.log(height(-a));

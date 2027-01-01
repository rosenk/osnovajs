// aspect: simulation
// expect: run
// env: args
// args: 0 0 2 2 1 1 3 3
// stdout: true
// stdout: 1
const n = [];
for (let i = 2; i < 10; i++) n.push(Number(process.argv[i]));
const p = { minX: n[0], minY: n[1], maxX: n[2], maxY: n[3] };
const q = { minX: n[4], minY: n[5], maxX: n[6], maxY: n[7] };
const dx = Math.min(p.maxX, q.maxX) - Math.max(p.minX, q.minX);
const dy = Math.min(p.maxY, q.maxY) - Math.max(p.minY, q.minY);
console.log(dx > 0 && dy > 0);
console.log(Math.min(dx, dy));

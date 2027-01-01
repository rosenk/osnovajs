// aspect: vectors
// expect: run
// env: args
// args: 2
// stdout: 12
// stdout: 12
const a = Number(process.argv[2]);
const points = [
  { x: 1, y: 5 },
  { x: -2, y: 3 },
  { x: 4, y: -1 },
];
const box = { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity };
for (const p of points) {
  box.minX = Math.min(box.minX, p.x * a);
  box.minY = Math.min(box.minY, p.y * a);
  box.maxX = Math.max(box.maxX, p.x * a);
  box.maxY = Math.max(box.maxY, p.y * a);
}
console.log(box.maxX - box.minX);
console.log(box.maxY - box.minY);

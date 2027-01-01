// aspect: patterns
// expect: run
// env: args
// args: 10 0.1
// stdout: 9.576088417247838
// stdout: 2
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const camera = { x: 0, y: 2 };
const target = { x: a, y: 0 };
for (let i = 0; i < 30; i++) {
  camera.x += (target.x - camera.x) * b;
  camera.y += (target.y + 2 - camera.y) * b;
}
console.log(camera.x);
console.log(camera.y);

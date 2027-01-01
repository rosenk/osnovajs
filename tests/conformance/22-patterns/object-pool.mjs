// aspect: patterns
// expect: run
// env: args
// args: 6
// stdout: 4
// stdout: 6
// note: Four objects are made once and reused. Nothing is allocated after the start.
let wanted = Number(process.argv[2]);
if (!(wanted >= 0 && wanted <= 100)) wanted = 100;
const pool = [];
for (let i = 0; i < 4; i++) pool.push({ alive: false, x: 0 });
function spawn(x) {
  for (const p of pool) {
    if (!p.alive) {
      p.alive = true;
      p.x = x;
      return true;
    }
  }
  return false;
}
let made = 0;
for (let i = 0; i < wanted; i++) if (spawn(i * 2)) made++;
console.log(made);
console.log(pool[3].x);

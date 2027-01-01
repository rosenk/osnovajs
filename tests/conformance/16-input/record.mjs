// aspect: input
// expect: run
// env: args
// args: 2 5
// stdout: 15
// note: p and q are one object, and its fields are not known at compile time.
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const p = { x: a, y: b };
const q = p;
q.x += 1;
console.log(p.x * p.y);

// aspect: records
// expect: run
// stdout: 3
// note: The field is added on every path before any other use, so the record has one final shape.
const p = { x: 1 };
p.y = 2;
console.log(p.x + p.y);

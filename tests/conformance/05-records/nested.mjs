// aspect: records
// expect: run
// stdout: 5
const box = { min: { x: 1, y: 1 }, max: { x: 4, y: 3 } };
console.log(box.max.x - box.min.x + (box.max.y - box.min.y));

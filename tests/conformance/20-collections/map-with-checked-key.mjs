// aspect: collections
// expect: run
// env: args
// args: b
// stdout: true
// stdout: 20
// stdout: 3
// note: The map never has more than three entries.
const score = new Map([
  ["a", 1],
  ["b", 2],
]);
const key = process.argv[2];
console.log(score.has(key));
const v = score.get(key);
console.log(v === undefined ? -1 : v * 10);
if (!score.has("c")) score.set("c", 3);
console.log(score.size);

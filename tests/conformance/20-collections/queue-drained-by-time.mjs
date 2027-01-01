// aspect: collections
// expect: run
// env: args
// args: 2.5
// stdout: 1
// stdout: 41
// note: The length test protects both queue[0] and the result of shift.
const a = Number(process.argv[2]);
const queue = [
  { at: 1, key: 37 },
  { at: 2, key: 39 },
  { at: 3, key: 32 },
];
let last = 0;
while (queue.length && queue[0].at <= a) {
  const { at, key } = queue.shift();
  last = key + at;
}
console.log(queue.length);
console.log(last);

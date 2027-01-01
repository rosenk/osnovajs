// aspect: collections
// expect: run
// env: args
// args: 6
// stdout: 4
// stdout: 2
// stdout: 6,7.5,3,4.5
// note: A fixed store keeps the last four samples. head is always an integer from 0 to 3.
let n = Number(process.argv[2]);
if (!(n >= 0 && n <= 10)) n = 10;
const ring = new Float32Array(4);
let head = 0;
let count = 0;
for (let i = 0; i < n; i++) {
  ring[head] = i * 1.5;
  head = (head + 1) % 4;
  if (count < 4) count++;
}
console.log(count);
console.log(head);
console.log(ring.join(","));

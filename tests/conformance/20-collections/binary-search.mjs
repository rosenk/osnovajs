// aspect: collections
// expect: run
// env: args
// args: 5.5
// stdout: 3
// stdout: 4
// stdout: 8
// note: low and high stay inside the array on every turn, and the loop ends in at most three turns.
const a = Number(process.argv[2]);
const times = new Float32Array([0, 1, 2, 4, 8, 16, 32, 64]);
let low = 0;
let high = times.length - 1;
while (high - low > 1) {
  const mid = (low + high) >> 1;
  if (times[mid] <= a) low = mid;
  else high = mid;
}
console.log(low);
console.log(times[low]);
console.log(times[high]);

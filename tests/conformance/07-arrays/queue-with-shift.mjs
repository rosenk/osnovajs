// aspect: arrays
// expect: run
// stdout: 1
// stdout: 2
// note: The length test protects q[0] on every turn of the loop.
const q = [{ at: 1 }, { at: 2 }];
while (q.length && q[0].at < 2) q.shift();
console.log(q.length);
console.log(q[0].at);

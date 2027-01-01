// aspect: arrays
// expect: run
// stdout: 5
// stdout: 16
const xs = [];
for (let i = 0; i < 5; i++) xs.push(i * i);
console.log(xs.length);
console.log(xs[4]);

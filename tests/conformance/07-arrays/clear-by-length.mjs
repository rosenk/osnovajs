// aspect: arrays
// expect: run
// stdout: 1
// stdout: 9
const xs = [1, 2, 3];
xs.length = 0;
xs.push(9);
console.log(xs.length);
console.log(xs[0]);

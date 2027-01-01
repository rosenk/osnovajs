// aspect: records
// expect: run
// stdout: 2
// stdout: 7
const { x, y } = { x: 1, y: 2 };
console.log(x * y);
const [a, b = 5] = [2];
console.log(a + b);

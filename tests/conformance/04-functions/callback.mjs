// aspect: functions
// expect: run
// stdout: 2,4,6
// stdout: 6
const xs = [1, 2, 3];
console.log(xs.map((x) => x * 2).join(","));
console.log(xs.reduce((a, b) => a + b, 0));

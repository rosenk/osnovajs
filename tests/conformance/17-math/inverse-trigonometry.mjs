// aspect: math
// expect: run
// env: args
// args: 1 2
// stdout: 0.4636476090008061
// stdout: 0.5235987755982989
// stdout: 1.0471975511965979
// stdout: 0.7853981633974483
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log(Math.atan2(a, b));
console.log(Math.asin(a / b));
console.log(Math.acos(a / b));
console.log(Math.atan(a));

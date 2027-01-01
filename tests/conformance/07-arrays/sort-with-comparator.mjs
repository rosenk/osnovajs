// aspect: arrays
// expect: run
// stdout: 1,2,3,10
console.log([10, 3, 1, 2].sort((a, b) => a - b).join(","));

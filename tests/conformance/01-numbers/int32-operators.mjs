// aspect: numbers
// expect: run
// stdout: -2147483648
// stdout: -1
// stdout: 4294967295
console.log((2 ** 31) | 0);
console.log(-7 % 3);
console.log(-1 >>> 0);

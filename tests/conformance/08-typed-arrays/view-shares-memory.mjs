// aspect: typed-arrays
// expect: run
// stdout: 9
// stdout: 2
const a = new Float32Array([1, 2, 3, 4]);
const b = a.subarray(1, 3);
b[0] = 9;
console.log(a[1]);
console.log(b.length);

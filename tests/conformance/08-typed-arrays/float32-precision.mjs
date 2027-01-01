// aspect: typed-arrays
// expect: run
// stdout: 0.10000000149011612
// note: The store rounds to binary32 and the read widens it again.
const a = new Float32Array(2);
a[0] = 0.1;
console.log(a[0]);

// aspect: typed-arrays
// expect: run
// stdout: 44
// stdout: 255
const a = new Uint8Array(2);
a[0] = 300;
a[1] = -1;
console.log(a[0]);
console.log(a[1]);

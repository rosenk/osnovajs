// aspect: typed-arrays
// expect: run
// stdout: 7,1,2,7
const a = new Uint16Array(4).fill(7);
a.set([1, 2], 1);
console.log(a.join(","));

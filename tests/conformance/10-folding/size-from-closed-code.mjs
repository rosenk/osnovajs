// aspect: folding
// expect: run
// stdout: 6
// note: The length 6 is an exact fact about the array.
const n = [1, 2, 3].filter((x) => x > 1).length;
const a = new Float32Array(n * 3);
console.log(a.length);

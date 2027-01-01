// aspect: collections
// expect: reject osnova A4
// env: args
// note: The memory has no bound, and a negative or fractional length throws RangeError.
const a = Number(process.argv[2]);
const xs = new Float32Array(a); //!
console.log(xs.length);

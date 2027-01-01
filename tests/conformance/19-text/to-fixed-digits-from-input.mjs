// aspect: text
// expect: reject osnova A3
// env: args
// note: JavaScript throws RangeError when the number of digits is below 0 or above 100.
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log(a.toFixed(b)); //!

// aspect: text
// expect: reject either A4
// env: args
// note: The text has no bound, and a negative count throws RangeError.
const a = Number(process.argv[2]);
console.log("ab".repeat(a).length); //!

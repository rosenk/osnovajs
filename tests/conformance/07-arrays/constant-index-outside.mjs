// aspect: arrays
// expect: reject osnova A4
// decision: open - JavaScript prints undefined. Recommended: reject an index that is outside the array on every run.
const a = [1, 2, 3];
console.log(a[5]); //!

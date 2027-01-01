// aspect: records
// expect: reject either -
// decision: open - JavaScript prints undefined. Recommended: reject a read of a field that the record never has.
const p = { x: 1 };
console.log(p.z); //!

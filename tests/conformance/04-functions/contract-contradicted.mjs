// aspect: functions
// expect: reject osnovajs infer
// note: The description says number and the only call passes a string. JavaScript prints 4.
/** @param {number} x */
function half(x) {
  return x / 2;
}
console.log(half("8")); //!

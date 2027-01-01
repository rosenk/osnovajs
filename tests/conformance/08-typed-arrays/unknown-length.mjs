// aspect: typed-arrays
// expect: reject osnova A4
// note: Nothing says that m has nine elements.
/** @param {Float32Array} m */
export function last(m) {
  return m[8] * 2; //!
}

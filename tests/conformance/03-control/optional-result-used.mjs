// aspect: control
// expect: reject either -
// decision: open - JavaScript gives NaN for undefined + 1. Recommended: reject arithmetic on a value that can be undefined.
/** @param {boolean} c */
function maybe(c) {
  if (c) return 1;
}
/** @param {boolean} c */
export function next(c) {
  return maybe(c) + 1; //!
}

// aspect: missing-values
// expect: reject either -
// decision: open - JavaScript gives NaN for a missing key. Recommended: reject arithmetic on a value that can be undefined.
const m = new Map([["a", 1]]);
/** @param {string} k */
export function next(k) {
  return m.get(k) + 1; //!
}

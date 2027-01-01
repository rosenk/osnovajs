// aspect: records
// expect: reject osnovajs infer
// note: The field is chosen by an unknown string.
/**
 * @param {{a: number, b: number}} o
 * @param {string} k
 */
export function get(o, k) {
  return o[k] + 1; //!
}

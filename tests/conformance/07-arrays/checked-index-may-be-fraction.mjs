// aspect: arrays
// expect: reject osnova A4
// note: i can be 1.5. Then xs[i] is undefined although both comparisons hold.
/**
 * @param {number[]} xs
 * @param {number} i
 */
export function next(xs, i) {
  if (i >= 0 && i < xs.length) return xs[i] + 1; //!
  return 0;
}

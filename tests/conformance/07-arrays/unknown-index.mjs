// aspect: arrays
// expect: reject osnova A4
// note: Nothing bounds i.
/**
 * @param {number[]} xs
 * @param {number} i
 */
export function next(xs, i) {
  return xs[i] + 1; //!
}

// aspect: arrays
// expect: accept
/**
 * @param {number[]} xs
 * @param {number} i
 */
export function next(xs, i) {
  if (Number.isInteger(i) && i >= 0 && i < xs.length) return xs[i] + 1;
  return 0;
}

// aspect: arrays
// expect: accept
// note: The counter starts at an integer and grows by one, so it is an integer below the length.
/** @param {number[]} xs */
export function sum(xs) {
  let s = 0;
  for (let i = 0; i < xs.length; i++) s += xs[i];
  return s;
}

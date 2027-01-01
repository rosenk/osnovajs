// aspect: arrays
// expect: accept
// note: At most 1000 elements. The test is written so that NaN also becomes 1000.
/** @param {number} n */
export function squares(n) {
  if (!(n <= 1000)) n = 1000;
  const xs = [];
  for (let i = 0; i < n; i++) xs.push(i * i);
  return xs;
}

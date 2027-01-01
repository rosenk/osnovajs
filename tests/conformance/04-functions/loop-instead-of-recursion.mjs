// aspect: functions
// expect: accept
/** @param {number} n */
export function depth(n) {
  let d = 0;
  while (n > 0) {
    n = n - 1;
    d = d + 1;
  }
  return d;
}

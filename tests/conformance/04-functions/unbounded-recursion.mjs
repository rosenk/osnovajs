// aspect: functions
// expect: reject osnova A4
// note: The stack has no bound for an unknown n.
/** @param {number} n */
export function depth(n) {
  return n <= 0 ? 0 : 1 + depth(n - 1); //!
}

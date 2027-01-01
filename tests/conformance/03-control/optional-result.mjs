// aspect: control
// expect: accept
// note: The result is a number or undefined. That is a valid optional result, not an error.
/** @param {boolean} c */
export function maybe(c) {
  if (c) return 1;
}

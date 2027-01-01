// aspect: control
// expect: accept
// note: x is a number on every path that reaches the return.
/** @param {boolean} c */
export function pick(c) {
  let x;
  if (c) x = 1;
  else x = 2;
  return x;
}

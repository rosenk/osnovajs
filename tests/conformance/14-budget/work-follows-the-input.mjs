// aspect: budget
// expect: accept
// decision: open - the loop has one suspension point on each turn. Confirm that such a point never runs another JavaScript callback.
/** @param {Float32Array} xs */
export function sum(xs) {
  let s = 0;
  for (let i = 0; i < xs.length; i++) s += xs[i];
  return s;
}

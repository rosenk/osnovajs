// aspect: functions
// expect: reject osnovajs infer
// note: No caller is visible and no contract describes f and x.
export function apply(f, x) { //!
  return f(x);
}

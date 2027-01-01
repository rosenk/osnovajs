// aspect: dynamic
// expect: reject osnovajs infer
const ops = {
  add(a, b) {
    return a + b;
  },
  sub(a, b) {
    return a - b;
  },
};
/** @param {string} name */
export function apply(name) {
  return ops[name](4, 2); //!
}

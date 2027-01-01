// aspect: typed-arrays
// expect: accept
/** @param {Float32Array} m */
export function last(m) {
  if (m.length !== 9) return 0;
  return m[8] * 2;
}

// aspect: folding
// expect: accept
// note: The table is computed once. i & 15 is an integer from 0 to 15 for every number i.
const squares = new Float32Array(16);
for (let i = 0; i < 16; i++) squares[i] = i * i;
/** @param {number} i */
export function square(i) {
  return squares[i & 15];
}

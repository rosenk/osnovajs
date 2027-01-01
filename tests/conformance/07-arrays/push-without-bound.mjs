// aspect: arrays
// expect: reject osnova A4
// note: The memory of xs has no bound.
/** @param {number} n */
export function squares(n) {
  const xs = [];
  for (let i = 0; i < n; i++) xs.push(i * i); //!
  return xs;
}

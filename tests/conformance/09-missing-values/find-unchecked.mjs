// aspect: missing-values
// expect: reject osnova A3
// note: find returns undefined when nothing matches, and the read then throws TypeError.
/**
 * @param {{id: number, name: string}[]} list
 * @param {number} id
 */
export function nameOf(list, id) {
  const hit = list.find((x) => x.id === id);
  return hit.name; //!
}

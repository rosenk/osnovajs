// aspect: missing-values
// expect: accept
/**
 * @param {{id: number, name: string}[]} list
 * @param {number} id
 */
export function nameOf(list, id) {
  const hit = list.find((x) => x.id === id);
  if (!hit) return "";
  return hit.name;
}

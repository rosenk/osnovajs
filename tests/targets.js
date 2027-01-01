import * as ns from "m";
const url = import.meta.url;
outer: {
  for (let i = 0, j = 1; i < j; i++, j--) {
    if (ns.ok(i)) break outer;
  }
}
[x, y] = coords;
({ value: target.x } = ns.read());
class Box {
    field = [];
    *[Symbol.iterator]() { yield this.field; }
}

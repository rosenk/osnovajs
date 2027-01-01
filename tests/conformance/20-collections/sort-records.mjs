// aspect: collections
// expect: run
// env: args
// args: -1
// stdout: pine,oak,fir
// stdout: oak
// note: The order depends on the input. The original array keeps its order.
const items = [
  { id: 1, name: "oak", h: 12 },
  { id: 2, name: "pine", h: 20 },
  { id: 3, name: "fir", h: 7 },
];
const a = Number(process.argv[2]);
const sorted = items.slice().sort((p, q) => (p.h - q.h) * a);
console.log(sorted.map((x) => x.name).join(","));
console.log(items[0].name);

// aspect: collections
// expect: run
// env: args
// args: 10
// stdout: 2
// stdout: oak,pine
// stdout: 390
// note: The result of filter has at most three elements.
const items = [
  { id: 1, name: "oak", h: 12 },
  { id: 2, name: "pine", h: 20 },
  { id: 3, name: "fir", h: 7 },
];
const a = Number(process.argv[2]);
const tall = items.filter((x) => x.h > a);
console.log(tall.length);
console.log(tall.map((x) => x.name).join(","));
console.log(items.reduce((s, x) => s + x.h * a, 0));

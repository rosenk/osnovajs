// aspect: collections
// expect: run
// env: args
// args: 2
// stdout: pine
// stdout: true
// stdout: true
// stdout: -1
// stdout: true
// stdout: 1
const items = [
  { id: 1, name: "oak", h: 12 },
  { id: 2, name: "pine", h: 20 },
  { id: 3, name: "fir", h: 7 },
];
const a = Number(process.argv[2]);
const hit = items.find((x) => x.id === a);
console.log(hit ? hit.name : "none");
console.log(items.some((x) => x.h > a * 8));
console.log(items.every((x) => x.h > a));
console.log(items.findIndex((x) => x.id === a + 5));
console.log([1, 2, 3].includes(a));
console.log([1, 2, 3].indexOf(a));

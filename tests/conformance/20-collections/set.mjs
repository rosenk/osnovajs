// aspect: collections
// expect: run
// env: args
// args: 3
// stdout: 3
// stdout: true
// stdout: 4
// note: The set never has more than five elements.
const a = Number(process.argv[2]);
const seen = new Set([1, 2, 3, 2, 1]);
console.log(seen.size);
console.log(seen.has(a));
seen.add(a);
seen.add(a + 1);
console.log(seen.size);

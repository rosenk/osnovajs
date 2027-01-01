// aspect: input
// expect: reject osnova A4
// env: args
// note: The memory of xs has no bound.
const a = Number(process.argv[2]);
const xs = [];
for (let i = 0; i < a; i++) xs.push(i); //!
console.log(xs.length);

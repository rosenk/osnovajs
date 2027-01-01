// aspect: collections
// expect: reject osnova A4
// env: args
// note: a / 2 can be a fraction or outside the array.
const a = Number(process.argv[2]);
const xs = [10, 20, 30, 40];
console.log(xs[a / 2] + 1); //!

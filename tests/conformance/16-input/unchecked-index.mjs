// aspect: input
// expect: reject osnova A4
// env: args
// note: Nothing bounds the index that comes from the input.
const a = Number(process.argv[2]);
const xs = [10, 20, 30];
console.log(xs[a] + 1); //!

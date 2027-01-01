// aspect: input
// expect: run
// env: args
// args: 10
// stdout: 21,12,3
// note: The comparator depends on the input, so no fixed comparison can replace it.
const a = Number(process.argv[2]);
console.log([21, 12, 3].sort((x, y) => (x % a) - (y % a)).join(","));

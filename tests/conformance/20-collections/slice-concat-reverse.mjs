// aspect: collections
// expect: run
// env: args
// args: 1
// stdout: 20,30,40
// stdout: 40
// stdout: 1,30,20
// stdout: 4
// note: slice accepts every number, so no index check is needed here.
const a = Number(process.argv[2]);
const xs = [10, 20, 30, 40];
console.log(xs.slice(a).join(","));
console.log(xs.slice(-a).join(","));
console.log(xs.slice(a, a + 2).concat([a]).reverse().join(","));
console.log(xs.length);

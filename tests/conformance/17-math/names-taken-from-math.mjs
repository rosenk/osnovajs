// aspect: math
// expect: run
// env: args
// args: 0.5
// stdout: 1
// stdout: 0.8775825618903728
// note: Games take these names out of Math once at the top of a module.
const a = Number(process.argv[2]);
const { sin, cos, PI, max } = Math;
console.log(sin(a * PI));
console.log(max(cos(a), a));

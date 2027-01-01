// aspect: math
// expect: run
// env: args
// args: 1
// stdout: 0.8414709848078965
// stdout: 0.5403023058681398
// stdout: 1.5574077246549023
// note: The results match Node bit for bit. A system libm can differ in the last digit.
const a = Number(process.argv[2]);
console.log(Math.sin(a));
console.log(Math.cos(a));
console.log(Math.tan(a));

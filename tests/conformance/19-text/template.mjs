// aspect: text
// expect: run
// env: args
// args: 1.5 2
// stdout: 1.5 + 2 = 3.5
// stdout: speed 3 km/h
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
console.log(`${a} + ${b} = ${a + b}`);
console.log(`speed ${Math.round(a * b * 10) / 10} km/h`);

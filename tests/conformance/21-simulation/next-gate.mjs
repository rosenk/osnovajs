// aspect: simulation
// expect: run
// env: args
// args: 4.5
// stdout: 2
// stdout: 1.5
// stdout: -1
const a = Number(process.argv[2]);
const gates = [1, 3, 6, 10];
function next(position) {
  for (let i = 0; i < gates.length; i++) {
    if (gates[i] > position) return i;
  }
  return -1;
}
const i = next(a);
console.log(i);
console.log(i >= 0 ? gates[i] - a : 0);
console.log(next(a * 10));

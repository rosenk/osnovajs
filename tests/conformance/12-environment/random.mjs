// aspect: environment
// expect: run
// stdout: true
// env: random
// rights: output random
// note: The value is not known at compile time, so nothing that depends on it is folded.
const r = Math.random();
console.log(r >= 0 && r < 1);

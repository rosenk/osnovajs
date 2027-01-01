// aspect: environment
// expect: run
// stdout: number
// stdout: true
// env: clock
// rights: output clock
const t = Date.now();
console.log(typeof t);
console.log(t > 0);

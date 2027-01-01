// aspect: scope
// expect: reject either A3
// note: JavaScript throws TypeError here on every run.
const a = 1;
a = 2; //!
console.log(a);

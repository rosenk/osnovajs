// aspect: budget
// expect: run
// stdout: 12499997500000
// note: The compiler either evaluates this loop or emits it with suspension points. Both print the same number.
let s = 0;
for (let i = 0; i < 5000000; i++) s += i;
console.log(s);

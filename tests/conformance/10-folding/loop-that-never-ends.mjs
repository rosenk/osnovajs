// aspect: folding
// expect: reject either A4
// note: Compile-time evaluation must stop with an error that names this line. It must not hang.
let n = 0;
while (true) n++; //!
console.log(n);

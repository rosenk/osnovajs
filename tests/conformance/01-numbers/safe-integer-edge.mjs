// aspect: numbers
// expect: run
// stdout: 9007199254740992
// note: A 64-bit integer would print 9007199254740993. JavaScript has no such integer.
console.log(2 ** 53 + 1);

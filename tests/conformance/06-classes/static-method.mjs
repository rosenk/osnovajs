// aspect: classes
// expect: run
// stdout: 5
class M {
  static add(a, b) {
    return a + b;
  }
}
console.log(M.add(2, 3));

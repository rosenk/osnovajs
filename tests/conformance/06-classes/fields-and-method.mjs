// aspect: classes
// expect: run
// stdout: 25
class P {
  constructor(x, y) {
    this.x = x;
    this.y = y;
  }
  len2() {
    return this.x * this.x + this.y * this.y;
  }
}
console.log(new P(3, 4).len2());

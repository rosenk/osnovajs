// aspect: classes
// expect: run
// stdout: 8
// stdout: 8
// note: Each method returns the receiver, so a and b are one object.
class V {
  constructor(x) {
    this.x = x;
  }
  add(v) {
    this.x += v.x;
    return this;
  }
  scale(k) {
    this.x *= k;
    return this;
  }
}
const a = new V(1);
const b = a.add(new V(3)).scale(2);
console.log(a.x);
console.log(b.x);

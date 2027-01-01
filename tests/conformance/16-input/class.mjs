// aspect: input
// expect: run
// env: args
// args: 3 4
// stdout: 10
// stdout: 5
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
class V {
  constructor(x, y) {
    this.x = x;
    this.y = y;
  }
  scale(k) {
    this.x *= k;
    this.y *= k;
    return this;
  }
  length() {
    return Math.sqrt(this.x * this.x + this.y * this.y);
  }
}
const v = new V(a, b);
console.log(v.scale(2).length());
console.log(new V(a, b).length());

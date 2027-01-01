// aspect: classes
// expect: run
// stdout: 4
var Box = class {
  constructor(w) {
    this.w = w;
  }
  area() {
    return this.w * this.w;
  }
};
console.log(new Box(2).area());

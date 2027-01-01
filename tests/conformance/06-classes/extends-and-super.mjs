// aspect: classes
// expect: run
// stdout: base:1
// stdout: child:1:2
class Base {
  constructor(a) {
    this.a = a;
  }
  text() {
    return "base:" + this.a;
  }
}
class Child extends Base {
  constructor(a, b) {
    super(a);
    this.b = b;
  }
  text() {
    return "child:" + this.a + ":" + this.b;
  }
}
console.log(new Base(1).text());
console.log(new Child(1, 2).text());

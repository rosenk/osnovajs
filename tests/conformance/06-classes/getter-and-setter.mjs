// aspect: classes
// expect: run
// stdout: 10
// stdout: 4
class T {
  constructor() {
    this.c = 0;
  }
  get f() {
    return this.c * 2;
  }
  set f(v) {
    this.c = v / 2;
  }
}
const t = new T();
t.c = 5;
console.log(t.f);
t.f = 8;
console.log(t.c);

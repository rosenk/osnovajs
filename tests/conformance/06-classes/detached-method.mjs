// aspect: classes
// expect: reject either A3
// note: The method is called without a receiver. In a module this is undefined, and JavaScript throws TypeError.
class C {
  constructor() {
    this.n = 1;
  }
  get() {
    return this.n; //!
  }
}
const f = new C().get;
console.log(f());

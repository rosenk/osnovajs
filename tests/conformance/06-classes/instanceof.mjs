// aspect: classes
// expect: run
// stdout: true
// stdout: false
// stdout: true
class A {}
class B extends A {}
const b = new B();
console.log(b instanceof A);
console.log(new A() instanceof B);
console.log(b instanceof B);

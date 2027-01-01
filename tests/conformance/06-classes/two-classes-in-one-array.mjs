// aspect: classes
// expect: run
// stdout: 4
// note: The array holds two classes and the call picks the method by the class of each element.
class A {
  area() {
    return 1;
  }
}
class B {
  area() {
    return 2;
  }
}
function total(xs) {
  let s = 0;
  for (const x of xs) s += x.area();
  return s;
}
console.log(total([new A(), new B(), new A()]));

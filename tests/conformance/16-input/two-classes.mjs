// aspect: input
// expect: run
// env: args
// args: 1
// stdout: 5
// note: The classes in the array depend on the input.
const a = Number(process.argv[2]);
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
const xs = a > 0 ? [new A(), new B(), new B()] : [new A()];
let s = 0;
for (const x of xs) s += x.area();
console.log(s);

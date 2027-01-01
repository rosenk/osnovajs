// aspect: classes
// expect: run
// stdout: 3
class C {
  #n = 1;
  bump() {
    this.#n += 2;
    return this.#n;
  }
}
console.log(new C().bump());

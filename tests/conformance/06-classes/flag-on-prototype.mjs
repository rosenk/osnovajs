// aspect: classes
// expect: run
// stdout: true
// stdout: true
// note: Three.js marks its classes this way. The flag is a constant of the class.
class V {
  constructor() {
    V.prototype.isV = true;
    this.x = 0;
  }
}
const v = new V();
console.log(v.isV);
console.log(new V().isV === v.isV);

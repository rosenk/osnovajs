// aspect: vectors
// expect: run
// env: args
// args: 0 0 0
// stdout: 0
// stdout: 0
class V {
  constructor(x = 0, y = 0, z = 0) {
    this.x = x;
    this.y = y;
    this.z = z;
  }
  set(x, y, z) {
    this.x = x;
    this.y = y;
    this.z = z;
    return this;
  }
  copy(v) {
    return this.set(v.x, v.y, v.z);
  }
  add(v) {
    this.x += v.x;
    this.y += v.y;
    this.z += v.z;
    return this;
  }
  sub(v) {
    this.x -= v.x;
    this.y -= v.y;
    this.z -= v.z;
    return this;
  }
  scale(k) {
    this.x *= k;
    this.y *= k;
    this.z *= k;
    return this;
  }
  dot(v) {
    return this.x * v.x + this.y * v.y + this.z * v.z;
  }
  cross(v) {
    return this.set(this.y * v.z - this.z * v.y, this.z * v.x - this.x * v.z, this.x * v.y - this.y * v.x);
  }
  length() {
    return Math.sqrt(this.dot(this));
  }
  normalize() {
    const n = this.length();
    return n > 0 ? this.scale(1 / n) : this;
  }
}
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const c = Number(process.argv[4]);
const n = new V(a, b, c).normalize();
console.log(n.x);
console.log(n.length());

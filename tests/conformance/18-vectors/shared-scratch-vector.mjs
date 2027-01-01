// aspect: vectors
// expect: run
// env: args
// args: 1 2 3
// stdout: 3.7416573867739413
// stdout: 3
// stdout: 3
// note: One module-level object is reused by every call, as Three.js does.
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
const scratch = new V();
function distance(p, q) {
  return scratch.copy(p).sub(q).length();
}
const p = new V(a, b, c);
console.log(distance(p, new V()));
console.log(distance(p, new V(a, b, 0)));
console.log(scratch.z);

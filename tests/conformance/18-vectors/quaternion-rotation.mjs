// aspect: vectors
// expect: run
// env: args
// args: 1.5707963267948966
// stdout: 2.220446049250313e-16
// stdout: 1
// stdout: 0
const a = Number(process.argv[2]);
function fromAxisAngle(x, y, z, angle) {
  const h = angle / 2;
  const s = Math.sin(h);
  return { x: x * s, y: y * s, z: z * s, w: Math.cos(h) };
}
function rotate(q, v) {
  const ix = q.w * v.x + q.y * v.z - q.z * v.y;
  const iy = q.w * v.y + q.z * v.x - q.x * v.z;
  const iz = q.w * v.z + q.x * v.y - q.y * v.x;
  const iw = -q.x * v.x - q.y * v.y - q.z * v.z;
  return {
    x: ix * q.w + iw * -q.x + iy * -q.z - iz * -q.y,
    y: iy * q.w + iw * -q.y + iz * -q.x - ix * -q.z,
    z: iz * q.w + iw * -q.z + ix * -q.y - iy * -q.x,
  };
}
const r = rotate(fromAxisAngle(0, 0, 1, a), { x: 1, y: 0, z: 0 });
console.log(r.x);
console.log(r.y);
console.log(r.z);

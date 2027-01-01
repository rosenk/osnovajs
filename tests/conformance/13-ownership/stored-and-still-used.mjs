// aspect: ownership
// expect: reject osnova A1
// env: gl
// decision: open - ordinary JavaScript keeps one object in several places. This is the known limit of a single owner. The answer is a table that owns the objects, with indices in the other places.
function make(gl, data) {
  const b = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, b);
  gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
  return { buffer: b, count: data.length / 3 };
}
function draw(gl, m) {
  gl.bindBuffer(gl.ARRAY_BUFFER, m.buffer);
  gl.drawArrays(gl.TRIANGLES, 0, m.count);
}
function free(gl, m) {
  gl.deleteBuffer(m.buffer);
}
const scene = [];
/**
 * @param {WebGL2RenderingContext} gl
 * @param {Float32Array} data
 */
export function add(gl, data) {
  const m = make(gl, data);
  scene.push(m);
  draw(gl, m); //!
}

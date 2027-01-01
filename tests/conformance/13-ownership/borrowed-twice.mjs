// aspect: ownership
// expect: accept
// env: gl
// note: draw only reads m, so m is still there for the next call.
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
/**
 * @param {WebGL2RenderingContext} gl
 * @param {Float32Array} data
 */
export function once(gl, data) {
  const m = make(gl, data);
  draw(gl, m);
  draw(gl, m);
  free(gl, m);
}

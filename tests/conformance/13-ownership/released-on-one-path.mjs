// aspect: ownership
// expect: reject osnova A1
// env: gl
// decision: open - same question as buffer-not-released.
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
 * @param {boolean} keep
 */
export function once(gl, data, keep) {
  const m = make(gl, data); //!
  draw(gl, m);
  if (!keep) free(gl, m);
}

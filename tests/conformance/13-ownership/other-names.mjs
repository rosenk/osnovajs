// aspect: ownership
// expect: accept
// env: gl
// note: The same program as buffer-released with every name changed. The result must not depend on names.
function build(g, d) {
  const h = g.createBuffer();
  g.bindBuffer(g.ARRAY_BUFFER, h);
  g.bufferData(g.ARRAY_BUFFER, d, g.STATIC_DRAW);
  return { handle: h, n: d.length / 3 };
}
function show(g, x) {
  g.bindBuffer(g.ARRAY_BUFFER, x.handle);
  g.drawArrays(g.TRIANGLES, 0, x.n);
}
function cleanup(g, x) {
  g.deleteBuffer(x.handle);
}
/**
 * @param {WebGL2RenderingContext} g
 * @param {Float32Array} d
 */
export function frame(g, d) {
  const x = build(g, d);
  show(g, x);
  cleanup(g, x);
}

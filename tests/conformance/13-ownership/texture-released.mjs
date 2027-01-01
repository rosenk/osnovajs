// aspect: ownership
// expect: accept
// env: gl
// note: This needs two more lines in the contract of the environment and no change in the compiler.
/** @param {WebGL2RenderingContext} gl */
export function once(gl) {
  const t = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, t);
  gl.deleteTexture(t);
}

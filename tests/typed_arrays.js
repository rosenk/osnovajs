function length() { const data = new Float32Array(720); return data.length; }
function second() { const data = new Uint16Array([3,5]); return data[1]; }
function read(a) { return a[2]; }
read(new Uint16Array(3));
read(new Uint16Array([1,2,3]));
function outside(a) { return a[2]; }
outside(new Uint16Array(2));
function unequal(a) { return a[0]; }
unequal(new Float32Array(1));
unequal(new Uint16Array(1));
function changed(a) { return a.length; }
changed(new Uint16Array(2));
changed(new Uint16Array(3));
function missing(a) { return a[0]; }
missing(new Float32Array([]));
function dynamic(a) { return a[0]; }
dynamic(new Float32Array(size));
function holes(a) { return a[0]; }
holes(new Float32Array([1,,2]));

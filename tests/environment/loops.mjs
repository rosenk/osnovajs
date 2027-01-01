const out = [];
for (let i = 0; i < 4; i++) { switch (i) { case 0: continue; case 2: out.push("two"); break; default: out.push(i); } out.push("-"); }
console.log(out.join(""));
let a = [1, 2, 3], i = 0; a[i++] = i; a[i] += a[i++] * 10; console.log(a.join(), i);
let x = 1; const f = () => { x = 10; return 5; }; x += f(); console.log(x);
let y; let z = y = 7; console.log(y, z, y === z);
const gs = []; for (let k = 0; k < 3; k++) { gs.push(() => k); k += 0; } console.log(gs.map((g) => g()).join());
const hs = []; for (const v of ["a", "b"]) { let w = v + v; hs.push(() => w); } console.log(hs[0](), hs[1]());
let w = 10; do { w--; if (w === 7) continue; if (w < 4) break; } while (w); console.log(w);
let long = 0; for (let n = 0; n < 200000; n++) { if (n % 3 === 0) continue; long += n; } console.log(long);

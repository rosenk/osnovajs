const r = Math.random(), t = Date.now();
const big = r >= 0.5; const label = big ? "L" : "S";
console.log(label === "L" || label === "S", typeof r, -r <= 0, r - r === 0, r + 1 > 1 || r === 0, !(r < 0));
let count = 0; for (let i = 0; i < 4; i++) { if (Math.random() < 2) count++; }
console.log(count, r == Math.random(), r !== Math.random());
setTimeout(() => { console.log("later", Date.now() - t >= 20, t > 1600000000000); }, 25);
console.log(big !== undefined, r === null);

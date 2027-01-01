// aspect: folding
// expect: run
// stdout: 1
// stdout: 0.5
// stdout: 360
// note: The table is data in the package. The program has no loop at start.
const table = new Float32Array(360);
for (let i = 0; i < 360; i++) table[i] = Math.sin((i * Math.PI) / 180);
console.log(table[90]);
console.log(table[30]);
console.log(table.length);

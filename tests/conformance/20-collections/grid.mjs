// aspect: collections
// expect: run
// env: args
// args: 5
// stdout: 25
// stdout: 16
// note: The grid has at most 64 cells, and i * n + j is below n * n.
let n = Number(process.argv[2]);
if (!(Number.isInteger(n) && n >= 1 && n <= 8)) n = 8;
const cells = new Uint8Array(n * n);
for (let i = 0; i < n; i++) {
  for (let j = 0; j < n; j++) {
    if ((i * j) % 3 === 0) cells[i * n + j] = 1;
  }
}
let sum = 0;
for (const c of cells) sum += c;
console.log(cells.length);
console.log(sum);

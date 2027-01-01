// aspect: control
// expect: run
// stdout: 16
let sum = 0;
for (let i = 0; i < 100; i++) {
  if (i % 2 === 0) continue;
  if (sum > 10) break;
  sum += i;
}
console.log(sum);

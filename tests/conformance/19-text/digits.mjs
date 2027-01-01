// aspect: text
// expect: run
// env: args
// args: 12345
// stdout: 15
// note: The work follows the length of the input.
const s = process.argv[2];
let sum = 0;
for (let i = 0; i < s.length; i++) {
  const d = s.charCodeAt(i) - 48;
  if (d >= 0 && d <= 9) sum += d;
}
console.log(sum);

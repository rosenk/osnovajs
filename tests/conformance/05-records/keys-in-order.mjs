// aspect: records
// expect: run
// stdout: ab
// stdout: 3
// note: The keys of a closed record are known, so the loop has two fixed steps.
const o = { a: 1, b: 2 };
let names = "";
let total = 0;
for (const k in o) {
  names += k;
  total += o[k];
}
console.log(names);
console.log(total);

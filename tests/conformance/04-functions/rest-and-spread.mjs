// aspect: functions
// expect: run
// stdout: 6
// stdout: 9
function sum(...xs) {
  let s = 0;
  for (const x of xs) s += x;
  return s;
}
console.log(sum(1, 2, 3));
console.log(sum(...[4, 5]));

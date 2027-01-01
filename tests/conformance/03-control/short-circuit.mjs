// aspect: control
// expect: run
// stdout: 0
// stdout: 1
let n = 0;
function touch() {
  n++;
  return true;
}
false && touch();
true || touch();
console.log(n);
true && touch();
console.log(n);

// aspect: control
// expect: reject osnova A3
// note: The exception reaches the top of the program without a handler.
function check(x) {
  if (x < 0) throw new Error("negative"); //!
  return x;
}
console.log(check(-1));

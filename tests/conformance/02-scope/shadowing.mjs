// aspect: scope
// expect: run
// stdout: 2
// stdout: 1
let x = 1;
{
  let x = 2;
  console.log(x);
}
console.log(x);

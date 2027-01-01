// aspect: input
// expect: run
// env: args
// args: mid
// stdout: 2
function rank(s) {
  switch (s) {
    case "low":
      return 1;
    case "mid":
      return 2;
    default:
      return 3;
  }
}
console.log(rank(process.argv[2]));

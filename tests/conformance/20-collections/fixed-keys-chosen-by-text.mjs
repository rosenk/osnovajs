// aspect: collections
// expect: run
// env: args
// args: speed
// stdout: 90
// stdout: 3
const limits = { speed: 90, lean: 40, jump: 3 };
function limit(name) {
  switch (name) {
    case "speed":
      return limits.speed;
    case "lean":
      return limits.lean;
    default:
      return limits.jump;
  }
}
console.log(limit(process.argv[2]));
console.log(limit("other"));

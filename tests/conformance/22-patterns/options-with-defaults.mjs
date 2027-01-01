// aspect: patterns
// expect: run
// env: args
// args: 5
// stdout: rider:3
// stdout: rider:15
// stdout: ghost:5
const a = Number(process.argv[2]);
function configure({ speed = 1, lives = 3, name = "rider" } = {}) {
  return name + ":" + speed * lives;
}
console.log(configure());
console.log(configure({ speed: a }));
console.log(configure({ lives: a, name: "ghost" }));

// aspect: simulation
// expect: run
// env: args
// args: 0.016 0.1 0.034
// stdout: 9
// stdout: 3.469446951953614e-17
// note: The inner loop runs at most five times for each frame.
const dt = 1 / 60;
let accumulator = 0;
let steps = 0;
for (let i = 2; i < 5; i++) {
  let frame = Number(process.argv[i]);
  if (!(frame >= 0 && frame <= 0.25)) frame = 0.25;
  accumulator += frame;
  let guard = 0;
  while (accumulator >= dt && guard < 5) {
    accumulator -= dt;
    steps++;
    guard++;
  }
}
console.log(steps);
console.log(accumulator);

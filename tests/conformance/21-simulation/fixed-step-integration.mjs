// aspect: simulation
// expect: run
// env: args
// args: 120
// stdout: 8.418270270531437
// stdout: 3.822720872000959
// note: Every operation has the order of the source, so the sums match Node to the last bit.
let steps = Number(process.argv[2]);
if (!(steps >= 0 && steps <= 600)) steps = 600;
const dt = 1 / 60;
let position = 0;
let velocity = 0;
for (let i = 0; i < steps; i++) {
  const thrust = i < 60 ? 8 : 0;
  const drag = 0.5 * velocity;
  velocity += (thrust - drag) * dt;
  position += velocity * dt;
}
console.log(position);
console.log(velocity);

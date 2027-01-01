// aspect: patterns
// expect: run
// env: args timers
// args: 2
// stdout: started
// stdout: 3:6
// note: The first line printed is started, because a timer callback runs only after the current code ends.
const a = Number(process.argv[2]);
let frame = 0;
let position = 0;
function tick() {
  position += a;
  frame++;
  if (frame < 3) setTimeout(tick, 0);
  else console.log(frame + ":" + position);
}
setTimeout(tick, 0);
console.log("started");

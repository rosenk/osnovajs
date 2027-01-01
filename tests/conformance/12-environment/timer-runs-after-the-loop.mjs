// aspect: environment
// expect: run
// stdout: loop,timer
// env: timers
// rights: output timers
// note: A callback never runs in the middle of other JavaScript. A suspension point inside the loop must not run it.
const log = [];
setTimeout(() => {
  log.push("timer");
  console.log(log.join(","));
}, 0);
let s = 0;
for (let i = 0; i < 3000000; i++) s += i;
log.push("loop");

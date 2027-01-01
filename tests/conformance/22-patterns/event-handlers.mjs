// aspect: patterns
// expect: run
// env: args
// args: jump
// stdout: 2
// stdout: 1
// note: The handlers are functions kept in arrays and called later.
const handlers = { jump: [], brake: [] };
const state = { jumps: 0, brakes: 0 };
handlers.jump.push(() => state.jumps++);
handlers.jump.push(() => state.jumps++);
handlers.brake.push(() => state.brakes++);
function dispatch(name) {
  const list = name === "jump" ? handlers.jump : name === "brake" ? handlers.brake : [];
  for (const f of list) f();
}
dispatch(process.argv[2]);
dispatch("brake");
console.log(state.jumps);
console.log(state.brakes);

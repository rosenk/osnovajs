// aspect: simulation
// expect: run
// env: args
// args: sxsfs
// stdout: menu
// stdout: 1
// note: The state is one of three texts.
const input = process.argv[2];
let state = "menu";
let laps = 0;
for (let i = 0; i < input.length && i < 32; i++) {
  const key = input[i];
  if (state === "menu" && key === "s") state = "race";
  else if (state === "race" && key === "f") {
    state = "finish";
    laps++;
  } else if (state === "finish" && key === "s") state = "menu";
}
console.log(state);
console.log(laps);

// aspect: missing-values
// expect: reject either A3
// note: The program is closed and fails on every run.
const list = [{ id: 1, name: "a" }];
const hit = list.find((x) => x.id === 2);
console.log(hit.name); //!

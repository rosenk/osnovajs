// aspect: folding
// expect: run
// stdout: <0><1><2>
let s = "";
for (let i = 0; i < 3; i++) s += `<${i}>`;
console.log(s);

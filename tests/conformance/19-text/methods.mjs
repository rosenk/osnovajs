// aspect: text
// expect: run
// env: args
// args: ab-cd
// stdout: AB-CD
// stdout: ab cd
// stdout: b-
// stdout: 3
// stdout: true
// stdout: 97
// stdout: true
const s = process.argv[2];
console.log(s.toUpperCase());
console.log(s.split("-").join(" "));
console.log(s.slice(1, 3));
console.log(s.indexOf("c"));
console.log(s.includes("b-"));
console.log(s.charCodeAt(0));
console.log(s.startsWith("ab") && s.endsWith("cd"));

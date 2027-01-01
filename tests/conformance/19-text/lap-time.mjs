// aspect: text
// expect: run
// env: args
// args: 75.349
// stdout: 1:15.34
const a = Number(process.argv[2]);
const minutes = Math.floor(a / 60);
const seconds = Math.floor(a % 60);
const hundredths = Math.floor((a * 100) % 100);
console.log(minutes + ":" + String(seconds).padStart(2, "0") + "." + String(hundredths).padStart(2, "0"));

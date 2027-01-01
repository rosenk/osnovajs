// aspect: vectors
// expect: run
// env: args
// args: 0.2 0.4 0.6
// stdout: 3368601
// stdout: #336699
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
const c = Number(process.argv[4]);
const hex = (Math.round(a * 255) << 16) | (Math.round(b * 255) << 8) | Math.round(c * 255);
console.log(hex);
console.log("#" + hex.toString(16).padStart(6, "0"));

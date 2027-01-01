// aspect: modules
// expect: run
// stdout: 1
// stdout: 2
import { f as a } from "./a.mjs";
import { f as b } from "./b.mjs";
console.log(a());
console.log(b());

// aspect: modules
// expect: run
// stdout: 0
// stdout: 1
// note: The importer sees the current value of the exported variable, not a copy.
import { count, inc } from "./lib.mjs";
console.log(count);
inc();
console.log(count);

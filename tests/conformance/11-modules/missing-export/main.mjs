// aspect: modules
// expect: reject osnovajs syntax
// note: JavaScript refuses to link this module.
import { nope } from "./lib.mjs"; //!
console.log(nope);

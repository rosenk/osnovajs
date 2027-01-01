// aspect: environment
// expect: reject osnovajs unsupported
// note: No contract describes this module.
import fs from "node:fs"; //!
console.log(fs.existsSync("/"));

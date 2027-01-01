// aspect: dynamic
// expect: reject osnovajs unsupported
const add = new Function("a", "b", "return a + b"); //!
console.log(add(1, 2));

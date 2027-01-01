// aspect: dynamic
// expect: reject osnovajs unsupported
const p = new Proxy({}, { get: () => 1 }); //!
console.log(p.anything);

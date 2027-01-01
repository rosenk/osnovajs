// aspect: dynamic
// expect: reject osnovajs unsupported
// decision: open - recommended: reject, because the record loses its fixed shape.
const p = { x: 1, y: 2 };
delete p.x; //!
console.log(p.y);

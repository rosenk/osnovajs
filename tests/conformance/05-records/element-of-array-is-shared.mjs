// aspect: records
// expect: run
// stdout: 7
const ps = [{ v: 1 }, { v: 2 }];
const p = ps[1];
p.v = 7;
console.log(ps[1].v);

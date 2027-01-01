// aspect: records
// expect: run
// stdout: 2
const counter = {
  n: 0,
  inc() {
    this.n++;
    return this.n;
  },
};
counter.inc();
console.log(counter.inc());

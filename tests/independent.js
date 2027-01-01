export function equal(a,b) { return a === b; }
const positive = x => x > 0;
const label = function(x) { return x + "px"; };
function fixed(x) { return 7; }
function missing(x) { return; }
function escaped(x) { return typeof x; }
consume(escaped);
function caller() { return escaped(1); }
function input(x) { return x; }
function sum(x) { return x + 1; }
function secondary(x) { if (x) return 1; return "no"; }
async function promise(x) { return !x; }
function* lazy(x) { return !x; }
const deferred = async x => !x;
const block = x => { x === 1; };
class Sample {
    test(x) { return x === this.x; }
    async later(x) { return x === this.x; }
    *iterator(x) { return x === this.x; }
}

function choose(x) { let a = 1; if (x) { a = 2; } else { a = 3; } return a; }
choose(true); choose(false);
function both(x) { if (x) return 1; else return 2; }
both(false);
function count() { let n = 1; while (n < 9) { n = n + 1; } return n; }
function sum() { let n = 0; for (let i = 0; i < 5; i++) { n = n + i; } return n; }
function mismatch(x) { let a = 1; if (x) { a = "other"; } return a; }
mismatch(true);
function skip(x) { let a = 1; if (x) { a = "other"; return 0; } return a; }
skip(false);
function exit(x) { if (x) return 1; return "other"; }
exit(true);
function partial(x) { if (x) return 1; }
partial(true);
function badLoop() { let n = 1; while (n < 9) { n = "stop"; } return n; }
function local() { let n = 1; if (n) { const add = 3; n = n + add; } return n; }
function hidden() { if (true) { let data = 3; } return data; }
function ternary(x) { return x ? 1 : "two"; }
ternary(true);
function logical(x) { return x && 1; }
logical(true);
function stable(x) { return x || false; }
stable(true);
function same(x) { let a; if (x) a = 2; else a = 1; return a; }
same(true);
function control() { let n = 1; if (missing) n = 3; return n; }
function loopExit() { let n = 1; while (n < 9) { return 2; } return 3; }
function loopScope() { for (let i = 0; i < 5; i++) {} return i; }
function repeat() { let n = 0; for (let i = 0; i < 10; i++) { n = "new"; } return n; }
function changedCounter() { for (let i = 0; i < 10; i++) { i = "new"; } return true; }
function guardedReturn(x) { if (x) return 1; if (!x) return 2; return 3; }
guardedReturn(false);
function mixedReturns(x) { if (x) return 1; if (!x) return true; return 3; }
mixedReturns(false);
function compound(x) { if (x) { x += 2; } return x; }
compound(1);
function different(x) { if (x) return true; else return 1; }
different(false);
function scoped(x) { if (x) { const y = 4; return y; } else { const y = 1; return y; } }
scoped(true);
function nested(x) { if (x) { if (!x) return 1; } return true; }
nested(true);

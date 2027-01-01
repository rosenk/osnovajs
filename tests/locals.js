function total() { const n = 6; let y = n; y = y * 7; return y; }
function early() { return 1; return false; }
function declared() { let x; x = "ready"; return x; }
function nothing() { let x = true; x = false; }
function scaled(x) { const factor = 2; let y = x; y = factor * y; return y; }
scaled(21);
function absent() { const x = other; return x; }
function guarded() { let x = 1; if (flag) x = 2; return x; }
function complex() { let x = 1; x += 2; return x; }
function invalid() { const x = 1; x = 2; return x; }
function temporal() { let y = x; const x = 2; return y; }
class Jobs {
    async run() { let n = 1; return n; }
    *items() { const n = 2; return n; }
}
function *values() { const x = 1; return x; }

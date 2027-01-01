function html() { return "<div>" + render() + "</div>"; }
function caption(x) { const title = x + "!"; return title + icon(); }
caption("ok");
function suffix() { return config.value + "px"; }
function comparison() { return a === b; }
function less() { return size() < limit; }
function flag() { return !state.active; }
function kind() { return typeof state.active; }
function discard() { return void render(); }
function numeric() { return read() + 1; }
function opaque() { return a + b; }
function anonymous() { return get() || ""; }
function exposed(x) { return x + "px"; }
async function delayed() { return "hello" + render(); }
function* generator() { return !value; }
function conflict() { return (true ? "a" : 42) + "px"; }
function beforeWrite() { let x = "old"; return (x = 2) + x; }
function missingOperand() { let x = 1; return x + unknown(); }
function predicate() { const n = 4; return n !== model.value; }

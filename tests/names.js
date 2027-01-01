import { a as b, x } from "a";
export { x };
export { y as z } from "b";
class C {
    static { init(); }
    get size() { return this.items.length; }
    set size(n) { this.items.length = n; }
}
async function request() {
    try { return await fetch(url); }
    catch (err) { return err?.message; }
}

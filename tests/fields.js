class Point { x = 1; y = true; }
function x() { return new Point().x; }
const readY = () => new Point().y;
class Named extends Point { name = "hi"; }
function inherited() { return new Named().x; }
function nameOf() { return new Named().name; }
class Value { constructor(value) { this.value = value; } }
function assigned() { return new Value(42).value; }
function unset() { return new Value().value; }
function missing() { return new Point().z; }
class Dynamic { x = compute(); }
function dynamic() { return new Dynamic().x; }
class Shared { x = 1; }
consume(Shared);
function shared() { return new Shared().x; }
class Override { constructor() { return other; } }
function overridden() { return new Override().x; }
class Plain { x = 1; }
function shadow(Plain) { return new Plain().x; }
function hidden() { return new Plain().x; }

class Static { static x = 1; }
function missingStatic() { return new Static().x; }
class Computed { ["x"] = 1; }
function missingComputed() { return new Computed().x; }
class Complex { constructor(x) { this.x = x; this.y = 2; } }
function complex() { return new Complex(1).x; }
class Derived extends Complex { a = 1; }
function baseField() { return new Derived(3).x; }
function bound() { const instance = new Point(); return instance.y; }
function changed() { const instance = new Point(); instance.x = "s"; return instance.x; }
class Flag { enabled = true; read() { return this.enabled; } }
function flag() { return new Flag().read(); }
function extracted() { return new Flag().read; }
class Collision { read = 1; read() { return this.read; } }
function collision() { return new Collision().read(); }
class Broken { read() { return this.missing; } }
function broken() { return new Broken().read(); }

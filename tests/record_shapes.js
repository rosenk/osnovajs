function distance(p) { return p.pos.x + p.pos.y; }
distance({pos:{x:1,y:2}});
const caption = p => p.name;
caption({name:"hi",active:true});
function missing(p) { return p.z; }
missing({x:1});
function duplicate(p) { return p.x; }
duplicate({x:1,x:false});
function computed(p) { return p.x; }
computed({["x"]:1});
function escape(p) { send(p); return p.x; }
escape({x:2});
function mutate(p) { p.z = 2; return p.z; }
mutate({x:1});
function conflict(p) { return p.x; }
conflict({x:1});
conflict({x:"s"});
export function outside(p) { return p.x; }
outside({x:1});
distance({pos:{x:4,y:7}});
function local() { const point = {pos:{ok:true}}; return point.pos.ok; }
function changed(p) { return p.x; }
changed({x:1});
changed({y:1});
function removed(p) { delete p.x; return p.x; }
removed({x:2});
function dynamic(p) { return p["x"]; }
dynamic({x:3});
function exposed(p) { return p.x; }
exposed({x:2});
send(exposed);
function proto(p) { return p.x; }
proto({__proto__:{x:1}});
function second(a) { return a[1]; }
second(["one","two"]);
function count() { const list = [true,false]; return list.length; }
function row(p) { return p.cells[0] + p.cells[1]; }
row({cells:[20,22]});
function hole(a) { return a[1]; }
hole([1,,2]);
function mixed(a) { return a[0]; }
mixed([2,"b"]);
function beyond(a) { return a[2]; }
beyond([1,2]);
function sizes(a) { return a.length; }
sizes([1]);
sizes([2,3]);

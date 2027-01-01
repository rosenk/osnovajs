function sum(point) { return point.x + point.y; }
function pair() { const point = {x:3,y:4}; return sum(point); }
function first(list) { return list[0]; }
function read() { const names = ["a","b"]; return first(names); }
function label(model) { return model.name; }
const item = {name:"test"};
label(item);
function mutated(data) { return data.value; }
function change() { const data = {value:2}; data.value = "bad"; return mutated(data); }
function escaped(obj) { return obj.x; }
function send() { const obj = {x:2}; consume(obj); return escaped(obj); }
function dynamic(arg) { return arg.x; }
function reassigned() { let v = {x:2}; return dynamic(v); }
function external(arg) { return arg.x; }
export const exported = {x:2};
external(exported);
function ambiguous(arg) { return arg.x; }
function other() { const v = {x:2}; return ambiguous(v); }
ambiguous({x:"s"});
function unknownCall() { const point = {x:3}; return consume(point); }
function wrong() { const point = {x:3}; return unknownTarget(elsewhere); }

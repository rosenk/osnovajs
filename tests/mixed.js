function blend(n,a,b) { return n * a.x + b[0]; }
blend(1,{x:2},[5]);
blend(4,{x:1},[6]);
function two(a,b) { return a.x + b.x; }
two({x:"a"},{x:"b"});
const get = (flag,p) => p.data.value;
get(false,{data:{value:null}});
function swapped(x,y) { return x.value; }
swapped({value:2},1);
swapped(1,{value:2});
function changed(n,p) { return p.x; }
changed(1,{x:1});
changed(false,{x:2});
function wrong(n,p) { return p.x; }
wrong({x:1});
function longer(p) { return p.x; }
longer({x:1},2);
function mismatch(a,b) { return b.x; }
mismatch(2,{x:1});
mismatch(2,{x:false});
function leak(a,b) { return b.x; }
leak(1,{x:2});
register(leak);
function incomplete(a,b) { return a.x; }
incomplete({x:1},unknown);

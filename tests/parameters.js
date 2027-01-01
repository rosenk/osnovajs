function order(a,b,c) { return b; }
order("first", 2, false);
order("next", 2 + 3, true);
function label(text,n) { return text + n; }
label("ok",2);
function compare(a,b) { return a < b; }
compare(1,2);
function select(flag,a,b) { if (flag) return a; return b; }
select(true,1,2);
function disagree(a,b) { return a; }
disagree(1,2);
disagree(1,"different");
function arity(a,b) { return a; }
arity(1);
function extra(a,b) { return a; }
extra(1,2,3);
function leaked(a,b) { return a; }
leaked(1,2); store(leaked);
function rest(a,...b) { return a; }
rest(1,2);
function initial(a,b = 1) { return b; }
initial(1,2);
function indirect(a,b) { return b; }
indirect(1,external);
function forward(x,y) { return scale(x,y); }
function scale(x,y) { return x * y; }
forward(6,7);
function outer() { return sum(left(),right()); }
function sum(x,y) { return x + y; }
function right() { return 7; }
function left() { return 4; }
outer();
function cycle(a,b) { return cycle(b,a); }
cycle(1,2);
function reversed(x,y) { return reverseTarget(y,x); }
function reverseTarget(a,b) { return a; }
reversed("left", 42);
function first(a,b) { return second(a,b); }
function second(a,b) { return third(b,a); }
function third(a,b) { return b; }
first(true, "right");
function identity(a,b) { return a; }
function conflict(x) { return identity(x,2); }
identity(1,2);
conflict("wrong");
function mutual(x) { return partner(x); }
function partner(y) { return mutual(y); }
mutual(1);
function wrongArity() { return noArgs(1); }
function noArgs() { return true; }
function asValue(x) { return x; }
function escaped() { return asValue(3); }
const saved = asValue;
function caller(x) { const result = multiply(x, 2); return result + 1; }
function multiply(n, factor) { return n * factor; }
caller(20);
function literal() { const n = multiply(5,2); return n; }

function outer(n) { function even(k) { return k === 0 ? true : odd(k - 1); } function odd(k) { return k === 0 ? false : even(k - 1); } return even(n); }
console.log(outer(10), outer(7));
const fact = function (n) { return n <= 1 ? 1 : n * fact(n - 1); }; console.log(fact(20), fact(25), fact(171));
const o = { n: 0, list: [], f: (x) => x * 2 }; o.n++; o.n += 4; --o.n; o.list.push(o.n, 2); o.list[2] = 9;
console.log(o.n, o.list.join("|"), o.f(4), o.list.length);
const p = o; p.n = 50; console.log(o.n, p === o);
let c = 0; const next = () => ++c; const arr = [next(), next(), ...[7, 8], next()]; console.log(arr.join());
const add = (a, b = a + 1, g = () => a + b) => g(); console.log(add(1), add(1, 5), add("x", "y"));
down(3); function down(a) { if (a > 0) { const b = a * 2; console.log(a, b); down(a - 1); return; } console.log("end"); }
const counter = (() => { let n = 0; return { inc: () => ++n, get: () => n }; })(); counter.inc(); counter.inc(); console.log(counter.get());

// The old value of `x++` is the result of an arrow function.
const tickets = (() => { let next = 0; return () => next++; })();
tickets();
console.log(tickets(), tickets());
const countdown = ((left) => () => --left)(3);
console.log(countdown(), countdown());

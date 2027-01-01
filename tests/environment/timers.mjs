console.log("start");
setTimeout(() => console.log("t5"), 5); setTimeout(() => console.log("t0")); setTimeout(() => console.log("t1"), 1);
const id = setTimeout(() => console.log("no"), 2); setTimeout(() => clearTimeout(id), 1);
let left = 3; const tick = () => { console.log("tick", left); left--; if (left > 0) setTimeout(tick, 3); }; setTimeout(tick, 10);
console.log("end");

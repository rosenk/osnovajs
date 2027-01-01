const m = new Map([[1, "one"], ["1", "str"], [NaN, "nan"]]); m.set(0, "zero");
console.log(m.get(1), m.get("1"), m.get(NaN), m.get(-0), m.size, m.has(2), m.delete(1), m.delete(1), m.size, m.get(1) === undefined);
const k1 = {}, k2 = {}; const mm = new Map(); mm.set(k1, 1).set(k2, 2); console.log(mm.get(k1), mm.get(k2), mm.get({}) ?? "none");
const st = new Set([1, 1, 2, "2"]); console.log(st.size, st.has("2"), st.add(5).size);
console.log([1, NaN].includes(NaN), [1, NaN].indexOf(NaN), [3, 4, 5].pop(), [null, undefined, 1].join("-"));
const a = [5, 3, 8, 1]; console.log(a.filter((x, i) => i % 2 === 0).map((x) => x * 2).join(), a.findIndex((x) => x === 8), a.find((x) => x > 100) === undefined);
let sum = 0; a.forEach((x, i) => { sum += x * i; }); console.log(sum, a.some((x) => x < 2), a.every((x) => x > 0), [].every((x) => x), [].some((x) => x));
for (let i = 0; i < a.length; i++) for (let j = 0; j + 1 < a.length - i; j++) if (a[j] > a[j + 1]) { const t = a[j]; a[j] = a[j + 1]; a[j + 1] = t; }
console.log(a.join(" "));

// `filter` keeps the element that the function received.
const changing = [1, 2, 3];
const kept = changing.filter((x, i) => { changing[i] = x * 10; return x !== 2; });
console.log(kept.join(), changing.join());

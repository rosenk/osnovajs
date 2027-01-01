function* values(...items) { yield items[0]; }
const twice = n => n * 2;
const { x = 1, y: z = 2 } = point;
const table = { [name]: twice(x) };
const f = new table[name](z);
const size = table?.item?.size ?? 0;

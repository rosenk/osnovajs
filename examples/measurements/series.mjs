// Running statistics. Welford's method needs no list of the values.
export class Series {
  constructor() {
    this.count = 0;
    this.min = Infinity;
    this.max = -Infinity;
    this.mean = 0;
    this.squares = 0;
    this.smooth = 0;
  }

  add(value) {
    this.count += 1;
    const delta = value - this.mean;
    this.mean += delta / this.count;
    this.squares += delta * (value - this.mean);
    this.min = Math.min(this.min, value);
    this.max = Math.max(this.max, value);
    if (this.count === 1) {
      this.smooth = value;
    } else {
      this.smooth += 0.25 * (value - this.smooth);
    }
  }

  deviation() {
    return Math.sqrt(this.squares / Math.max(this.count - 1, 1));
  }
}

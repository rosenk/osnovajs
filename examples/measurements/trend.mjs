// Least-squares line through the measurements.
export class Trend {
  constructor() {
    this.n = 0;
    this.x = 0;
    this.y = 0;
    this.xx = 0;
    this.xy = 0;
  }

  add(x, y) {
    this.n += 1;
    this.x += x;
    this.y += y;
    this.xx += x * x;
    this.xy += x * y;
  }

  slope() {
    // The spread is an integer, and it is zero only without a second value.
    const spread = this.n * this.xx - this.x * this.x;
    return (this.n * this.xy - this.x * this.y) / Math.max(spread, 1);
  }
}

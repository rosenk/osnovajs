// Count the measurements below, inside and above the band.
export class Histogram {
  constructor(low, high) {
    this.low = low;
    this.high = high;
    this.below = 0;
    this.inside = 0;
    this.above = 0;
  }

  add(value) {
    if (value < this.low) {
      this.below += 1;
    } else if (value > this.high) {
      this.above += 1;
    } else {
      this.inside += 1;
    }
  }

  share() {
    const total = this.below + this.inside + this.above;
    return (100 * this.inside) / Math.max(total, 1);
  }
}

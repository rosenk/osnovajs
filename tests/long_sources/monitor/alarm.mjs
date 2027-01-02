// An alarm with hysteresis. It starts outside the band and stops
// only when the value is back in the middle half of the band.
export class Alarm {
  constructor(low, high) {
    this.low = low;
    this.high = high;
    this.margin = (high - low) / 4;
    this.active = 0;
    this.count = 0;
    this.length = 0;
    this.longest = 0;
  }

  update(value) {
    const distance = Math.min(value - this.low, this.high - value);
    if (this.active === 1) {
      if (distance > this.margin) {
        this.active = 0;
        this.length = 0;
      }
    } else if (distance < 0) {
      this.active = 1;
      this.count += 1;
    }
    if (this.active === 1) {
      this.length += 1;
      this.longest = Math.max(this.longest, this.length);
    }
  }
}

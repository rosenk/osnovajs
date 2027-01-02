// Simulate a water tank with a pump, a drain valve and a leak detector.
// Arguments: CAPACITY LOW HIGH FLOW... with at most 24 flows.
//
// Each flow is the consumption in litres for one hour. A negative flow is
// rain that enters the tank. The pump starts below LOW and stops above
// HIGH, so the level moves between the two marks and the motor does not
// start again each hour. The report shows the hours of work, the energy,
// the overflow and the hours when the consumers got less than they wanted.

const PUMP_LITRES = 120;
const PUMP_KILOWATTS = 1.5;
const LITRES_PER_MILLIMETRE = 12.5;

// The tank keeps the level between empty and full. It counts the water
// that did not fit and the water that was missing.
class Tank {
  constructor(capacity, level) {
    this.capacity = capacity;
    this.level = level;
    this.lowest = level;
    this.highest = level;
    this.overflow = 0;
    this.missing = 0;
    this.dryHours = 0;
  }

  change(litres) {
    this.level += litres;
    if (this.level > this.capacity) {
      this.overflow += this.level - this.capacity;
      this.level = this.capacity;
    } else if (this.level < 0) {
      this.missing -= this.level;
      this.dryHours += 1;
      this.level = 0;
    }
    if (this.level < this.lowest) {
      this.lowest = this.level;
    }
    if (this.level > this.highest) {
      this.highest = this.level;
    }
  }

  percent() {
    return (100 * this.level) / this.capacity;
  }
}

// The pump has two marks. Between them it keeps its last state.
class Pump {
  constructor(low, high) {
    this.low = low;
    this.high = high;
    this.running = 0;
    this.starts = 0;
    this.hours = 0;
  }

  decide(level) {
    if (this.running === 1) {
      if (level > this.high) {
        this.running = 0;
      }
    } else if (level < this.low) {
      this.running = 1;
      this.starts += 1;
    }
    if (this.running === 1) {
      this.hours += 1;
    }
  }
}

// A leak looks like a small consumption that never stops. The detector
// keeps the smallest flow of the day and the longest run of flows that
// stay close to it.
class Leak {
  constructor() {
    this.smallest = Infinity;
    this.run = 0;
    this.longest = 0;
  }

  watch(flow) {
    if (flow < this.smallest) {
      this.smallest = flow;
    }
    if (flow > 0 && flow < 10) {
      this.run += 1;
    } else {
      this.run = 0;
    }
    if (this.run > this.longest) {
      this.longest = this.run;
    }
  }
}

const capacity = Number(process.argv[2]);
const low = Number(process.argv[3]);
const high = Number(process.argv[4]);

const tank = new Tank(capacity, high);
const pump = new Pump(low, high);
const leak = new Leak();
const day = { hours: 0, used: 0, rain: 0, peak: 0, peakHour: 0 };

/* Помпата решава преди потреблението: първо нивото, после потокът.
   Невалидна стойност не променя нищо, но часът ѝ остава в номерацията. */
for (let i = 5; i < 29; i++) {
  const flow = Number(process.argv[i]);
  if (Number.isFinite(flow)) {
    pump.decide(tank.level);
    if (pump.running === 1) {
      tank.change(PUMP_LITRES);
    }
    tank.change(-flow);
    leak.watch(flow);
    day.hours += 1;
    if (flow < 0) {
      day.rain -= flow;
    } else {
      day.used += flow;
    }
    if (flow > day.peak) {
      day.peak = flow;
      day.peakHour = i - 4;
    }
  }
}

if (!Number.isFinite(capacity + low + high)) {
  console.log("употреба: tank CAPACITY LOW HIGH FLOW...");
} else if (day.hours > 0) {
  console.log("часове " + day.hours);
  console.log("потребление " + day.used + " л, дъжд " + day.rain + " л");
  console.log("връх " + day.peak + " л в час " + day.peakHour);
  console.log("ниво " + tank.level + " л, от " + tank.lowest + " до " + tank.highest);
  console.log("напълване " + tank.percent() + " %");
  console.log("височина " + tank.level / LITRES_PER_MILLIMETRE + " mm");
  console.log("прелив " + tank.overflow + " л, недостиг " + tank.missing + " л");
  console.log("сухи часове " + tank.dryHours);
  console.log("помпа " + pump.hours + " h, " + pump.starts + " старта, " + pump.hours * PUMP_KILOWATTS + " kWh");
  console.log("най-малък поток " + leak.smallest + " л");
  console.log(leak.longest > 5 ? "теч: възможен 💧" : "теч: няма");
} else {
  console.log("няма данни");
}

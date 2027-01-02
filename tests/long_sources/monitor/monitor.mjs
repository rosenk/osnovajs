// Report on a series of measurements and watch an alarm band.
// Arguments: LOW HIGH VALUE... with at most 32 values.
import { Alarm } from "./alarm.mjs";
import { Series } from "./series.mjs";
import { Trend } from "./trend.mjs";

import { Histogram } from "./histogram.mjs";

const first = Number(process.argv[2]);
const second = Number(process.argv[3]);
const low = Math.min(first, second);
const high = Math.max(first, second);

const series = new Series();
const alarm = new Alarm(low, high);
const trend = new Trend();
const bins = new Histogram(low, high);

// An invalid value keeps its place in time, but nothing counts it.
for (let i = 4; i < 36; i++) {
  const value = Number(process.argv[i]);
  if (Number.isFinite(value)) {
    series.add(value);
    bins.add(value);
    trend.add(i - 4, value);
    alarm.update(series.smooth);
  }
}

if (!Number.isFinite(high - low)) {
  console.log("usage: monitor LOW HIGH VALUE...");
} else if (series.count > 0) {
  console.log("values " + series.count);
  console.log("range " + series.min + " to " + series.max);
  console.log("mean " + series.mean);
  console.log("deviation " + series.deviation());
  console.log("smoothed " + series.smooth);
  console.log("slope " + trend.slope());
  console.log("alarms " + alarm.count);
  console.log("longest " + alarm.longest);
  console.log("bins " + bins.below + " " + bins.inside + " " + bins.above);
  console.log("share " + bins.share());
  console.log(alarm.active === 1 ? "state alarm" : "state normal");
} else {
  console.log("no values");
}
const extra = process.argv[36];
if (extra !== undefined) console.log("only the first 32 values are in this report");

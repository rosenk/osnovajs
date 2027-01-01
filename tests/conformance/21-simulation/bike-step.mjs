// aspect: simulation
// expect: run
// env: args
// args: 1 0.2
// stdout: 2.1279859297112766
// stdout: -4.059268924815318
// stdout: 0.9527296970042823
// stdout: 5.259203931063717
// note: A small copy of the step of a racing game: one object, four fields, 90 steps.
const a = Number(process.argv[2]);
const b = Number(process.argv[3]);
class Bike {
  constructor() {
    this.x = 0;
    this.z = 0;
    this.yaw = 0;
    this.speed = 0;
  }
  step(throttle, steer, dt) {
    this.speed += (throttle * 6 - this.speed * 0.8) * dt;
    this.yaw += steer * this.speed * dt;
    this.x += Math.sin(this.yaw) * this.speed * dt;
    this.z -= Math.cos(this.yaw) * this.speed * dt;
    return this;
  }
}
const bike = new Bike();
for (let i = 0; i < 90; i++) bike.step(a, b, 1 / 60);
console.log(bike.x);
console.log(bike.z);
console.log(bike.yaw);
console.log(bike.speed);

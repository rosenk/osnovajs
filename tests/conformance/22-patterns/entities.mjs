// aspect: patterns
// expect: run
// env: args
// args: 3
// stdout: 5
// stdout: 0
// note: The list only becomes shorter.
const a = Number(process.argv[2]);
class Spark {
  constructor(life) {
    this.life = life;
  }
  update() {
    this.life -= 1;
    return this.life > 0;
  }
}
let sparks = [new Spark(1), new Spark(a), new Spark(a + 2)];
let frames = 0;
while (sparks.length > 0 && frames < 16) {
  sparks = sparks.filter((s) => s.update());
  frames++;
}
console.log(frames);
console.log(sparks.length);

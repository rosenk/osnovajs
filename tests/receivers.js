class Example {
    empty() { return (this.radius < 0); }
    elapsed() { return this.time / 1000; }
    get scaled() { return 2 * this.value; }
    raw() { return this.value; }
    add() { return this.value + 1; }
    difference() { return this.x - this.y; }
    async delayed() { return this.x < 1; }
    *iterator() { return this.x < 1; }
    big() { return this.x / 2n; }
    opaque() { return this.x /* comment */ < 1; }
}

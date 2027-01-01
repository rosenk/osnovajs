function score(point, scale) {
    return (point.pos.x + point.pos.y) * scale;
}
console.log(score({pos: {x: 5, y: 2}}, 6));

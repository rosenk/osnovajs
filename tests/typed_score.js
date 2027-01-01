function total(samples, offsets) {
    return samples[0] * samples[1] + offsets[0] + offsets.length;
}
console.log(total(new Float32Array([5, 8]), new Uint16Array([65537])));

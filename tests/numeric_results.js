function fraction(x) { return x / 100; }
function half(x) { return 0.5 * x; }
function index(x) { return x & 255; }
function amount(x) { return (x - 1) ** 2; }
function size(x) { return x + 1; }
function both(x,y) { return x * y; }
function big(x) { return x / 2n; }
function uncertain(x) { return x /* comment */ * 2; }
function opaque() { return fetchValue() / 100; }

"""Call exported functions with actual arguments and compare their results."""
from concurrent.futures import ThreadPoolExecutor
from math import inf, nan
from pathlib import Path
from struct import pack, unpack_from
import math
import subprocess
import tempfile


def word(n):
    return pack("<Q", n)


def text(data):
    return word(len(data)) + data


LOC = pack("<III", 0, 1, 1)


class Caller:
    """Append an entry point that calls one function and checks its result."""

    def __init__(self, library, path):
        # The tail of a library: no handlers, its functions and its source.
        self.tail = word(1) + text(str(path).encode()) + bytes(16)
        assert library.endswith(self.tail)
        end = len(library) - len(self.tail) - 16
        count = next(n for n in range(1, 33)
                     if library[end - 8 * n - 8:end] == word(n) + b"".join(word(i) for i in range(n)))
        end -= 8 * count + 8 + 238
        start = next(p for p in range(44, end) if self.names(library, p) == end)
        enums = unpack_from("<Q", library, 20)[0]
        # An optional result adds one declaration of an enum.
        functions = library.index(text(b"Some")) + 12 + 45 + 16 if enums else 44
        self.optional = enums == 1
        self.head = library[:functions - 8]
        self.code = library[functions:start]
        self.count = count
        self.vars = unpack_from("<Q", library, start)[0]
        self.texts = library[start + 8:end]
        self.forever = False

    def names(self, data, p):
        n = unpack_from("<Q", data, p)[0]
        p += 8
        if not 0 < n < 4096:
            return -1
        for _ in range(n):
            if p + 8 > len(data):
                return -1
            p += 8 + unpack_from("<Q", data, p)[0]
        return p

    def var(self):
        self.vars += 1
        return self.vars - 1

    def at(self, i):
        return b"\0" + pack("<I", i)

    def whole(self, n, bits=64):
        return b"\1" + word(n) + bytes(8) + bytes([bits, 0])

    def real(self, x):
        return b"\3" + pack("<d", x) + b"\1"

    def let(self, i, expr, body):
        return b"\1" + pack("<I", i) + expr + LOC + body + LOC

    def say(self, msg):
        data, done = self.var(), self.var()
        op = b"\x1b" + text(b"write") + word(3) + self.whole(1, 32) + self.at(data) + self.whole(len(msg))
        return self.let(data, b"\x08" + text(msg), self.let(done, op, b"\0\5" + LOC))

    def test(self, op, a, b, body):
        c = self.var()
        return self.let(c, b"\3" + bytes([op]) + a + b, b"\2" + self.at(c) + body + self.say(b"bad") + LOC)

    def same(self, v, expected, body):
        if isinstance(expected, bool):
            return self.test(14, self.at(v), b"\4" + bytes([expected]), body)
        if math.isnan(expected):
            c = self.var()
            return self.let(c, b"\3\x0e" + self.at(v) + self.at(v), b"\2" + self.at(c) + self.say(b"bad") + body + LOC)
        bits = self.var()
        n = unpack_from("<Q", pack("<d", expected))[0]
        return self.let(bits, b"\5\2" + self.at(v), self.test(14, self.at(bits), self.whole(n), body))

    def check(self, v, expected):
        ok = self.say(b"ok")
        if isinstance(expected, list):
            body = ok
            for j, x in reversed(list(enumerate(expected))):
                item = self.var()
                body = self.let(item, b"\x10" + pack("<I", v) + self.whole(j), self.same(item, x, body))
            size = self.var()
            return self.let(size, b"\x0e" + pack("<I", v), self.test(14, self.at(size), self.whole(len(expected)), body))
        if self.optional:
            item = self.var()
            some = self.say(b"bad") if expected is None else self.same(item, expected, ok)
            none = ok if expected is None else self.say(b"bad")
            return (b"\x1d" + self.at(v) + word(2) + word(0) + word(0) + word(0) + none + LOC
                    + word(0) + word(1) + word(1) + pack("<I", item) + some + LOC + LOC)
        if expected is None:
            return ok
        return self.same(v, expected, ok)

    def package(self, function, args, expected):
        home, result = self.var(), self.var()
        atoms, lists = [], []
        for x in args:
            if isinstance(x, bool):
                atoms.append(b"\4" + bytes([x]))
            elif isinstance(x, (list, tuple)):
                lists.append((self.var(), self.var(), x))
                atoms.append(self.at(lists[-1][1]))
            else:
                atoms.append(self.real(x))
        if isinstance(expected, list):
            atoms.append(self.at(home))
        call = b"\x1e" + word(function) + word(0) + word(len(atoms)) + b"".join(atoms)
        for array, lent, _ in reversed(lists):
            call = b"\x15" + pack("<I", array) + b"\0" + pack("<I", lent) + call + LOC
        body = self.let(result, call, self.check(result, expected))
        for array, _, items in reversed(lists):
            single = isinstance(items, tuple)
            atom = (lambda x: b"\3" + word(unpack_from("<I", pack("<f", x))[0]) + b"\0") if single else self.real
            for j, x in reversed(list(enumerate(items))):
                body = self.let(self.var(), b"\x11" + pack("<I", array) + self.whole(j) + atom(x), body)
            body = self.let(array, b"\x0d" + self.at(home) + self.whole(len(items)) + atom(0.0), body)
        body = b"\x09" + pack("<I", home) + b"\0" + body + LOC
        row = bytes(40) + bytes([self.forever, 0, self.forever]) + bytes(32)
        entry = bytes(8) + text(b"(start)") + bytes(16) + b"\0" + row + body + LOC
        added = self.vars - unpack_from("<Q", word(self.vars))[0]
        assert not added
        return entry


def link(library, path, function, args, expected, forever=False):
    c = Caller(library, path)
    c.forever = forever
    before = c.vars
    entry = c.package(function, args, expected)
    names = word(c.vars) + c.texts + text(b"v") * (c.vars - before)
    metadata = bytes(8) + b"\1" + word(c.count) + bytes(18) + b"\1" + word(c.count) + bytes(62 + 144 + 4) + word(0) + bytes(16)
    return c.head + word(c.count + 1) + c.code + entry + names + metadata + c.tail


def run(source, calls, forever=False):
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        src, packet, linked = (Path(tmp) / name for name in ("input.mjs", "lib.osnc", "call.osnc"))
        src.write_text(source)
        made = subprocess.run(["target/osnovajs", src, packet], capture_output=True, text=True)
        assert not made.returncode, (source, made.stderr)
        checked = subprocess.run(["osnova", "check", packet], capture_output=True, text=True)
        assert not checked.returncode, (source, checked.stderr)
        library = packet.read_bytes()
        for function, args, expected in calls:
            linked.write_bytes(link(library, src, function, args, expected, forever))
            got = subprocess.run(["osnova", "run", linked], capture_output=True, text=True, timeout=30)
            assert got.stdout == "ok", (source, args, expected, got)


# The function, whether its loop has no bound that Osnova knows, the source,
# then the arguments and the result of each call. Node gave the results. A
# tuple stands for a Float32Array and None for undefined.
CASES = [
    (0, False, """/** @param {boolean} c */
export function f(c){if(c)return 1;}""", [
        ([True], 1.0),
        ([False], None),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){if(n>2)return n*2;if(n<0)return;if(n===1)return 7;}""", [
        ([-0.0], None),
        ([1.0], 7.0),
        ([2.5], 5.0),
        ([-3.7], None),
        ([15.0], 30.0),
        ([nan], None),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){if(n>2)return n>5;}""", [
        ([-0.0], None),
        ([1.0], None),
        ([2.5], False),
        ([-3.7], None),
        ([15.0], True),
        ([nan], None),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){}""", [
        ([-0.0], None),
        ([1.0], None),
        ([2.5], None),
        ([-3.7], None),
        ([15.0], None),
        ([nan], None),
    ]),
    (0, False, """/** @param {number[]} xs
 * @param {number} i */
export function f(xs,i){if(Number.isInteger(i)&&i>=0&&i<xs.length)return xs[i]+1;return 0;}""", [
        ([[], -0.0], 0.0),
        ([[], 2.5], 0.0),
        ([[], 15.0], 0.0),
        ([[1.5], -0.0], 2.5),
        ([[1.5], 2.5], 0.0),
        ([[1.5], 15.0], 0.0),
        ([[5.0, -1.0, 0.25, 7.0], -0.0], 6.0),
        ([[5.0, -1.0, 0.25, 7.0], 2.5], 0.0),
        ([[5.0, -1.0, 0.25, 7.0], 15.0], 0.0),
    ]),
    (0, False, """/** @param {number[]} xs
 * @param {number} i */
export function f(xs,i){if(!Number.isInteger(i)||i<0||i>=xs.length)return -1;return xs[i];}""", [
        ([[], -0.0], -1.0),
        ([[], 2.5], -1.0),
        ([[], 15.0], -1.0),
        ([[1.5], -0.0], 1.5),
        ([[1.5], 2.5], -1.0),
        ([[1.5], 15.0], -1.0),
        ([[5.0, -1.0, 0.25, 7.0], -0.0], 5.0),
        ([[5.0, -1.0, 0.25, 7.0], 2.5], -1.0),
        ([[5.0, -1.0, 0.25, 7.0], 15.0], -1.0),
    ]),
    (0, False, """/** @param {number[]} xs
 * @param {number} i */
export function f(xs,i){return Number.isInteger(i)&&i>=0&&i<xs.length?xs[i]:-5;}""", [
        ([[], -0.0], -5.0),
        ([[], 2.5], -5.0),
        ([[], 15.0], -5.0),
        ([[1.5], -0.0], 1.5),
        ([[1.5], 2.5], -5.0),
        ([[1.5], 15.0], -5.0),
        ([[5.0, -1.0, 0.25, 7.0], -0.0], 5.0),
        ([[5.0, -1.0, 0.25, 7.0], 2.5], -5.0),
        ([[5.0, -1.0, 0.25, 7.0], 15.0], -5.0),
    ]),
    (0, False, """/** @param {number[]} xs
 * @param {number} i */
export function f(xs,i){if(Number.isInteger(i)){if(0<=i){if(xs.length>i)return xs[i];else return 1;}else{return 2;}}return 3;}""", [
        ([[], -0.0], 1.0),
        ([[], 2.5], 3.0),
        ([[], 15.0], 1.0),
        ([[1.5], -0.0], 1.5),
        ([[1.5], 2.5], 3.0),
        ([[1.5], 15.0], 1.0),
        ([[5.0, -1.0, 0.25, 7.0], -0.0], 5.0),
        ([[5.0, -1.0, 0.25, 7.0], 2.5], 3.0),
        ([[5.0, -1.0, 0.25, 7.0], 15.0], 1.0),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){return Number.isInteger(n);}""", [
        ([-0.0], True),
        ([1.0], True),
        ([2.5], False),
        ([-3.7], False),
        ([15.0], True),
        ([nan], False),
    ]),
    (0, False, """/** @param {number[]} xs */
export function f(xs){let s=0;for(let i=0;i<xs.length;i++)s+=xs[i];return s;}""", [
        ([[]], 0.0),
        ([[1.5]], 1.5),
        ([[5.0, -1.0, 0.25, 7.0]], 11.25),
    ]),
    (0, False, """/** @param {number[]} xs */
export function f(xs){let s=0;for(const x of xs){const y=x*x;s+=y;}return s;}""", [
        ([[]], 0.0),
        ([[1.5]], 2.25),
        ([[5.0, -1.0, 0.25, 7.0]], 75.0625),
    ]),
    (0, False, """/** @param {Float32Array} xs */
export function f(xs){let s=0;for(let i=0;i<xs.length;i++){if(xs[i]>1)s+=xs[i];else s-=1;}return s;}""", [
        ([()], 0.0),
        ([(1.5,)], 1.5),
        ([(0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0,)], 33.0),
    ]),
    (0, False, """/** @param {Float32Array} m */
export function f(m){if(m.length!==9)return 0;return m[8]*2;}""", [
        ([()], 0.0),
        ([(1.5,)], 0.0),
        ([(0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0,)], 16.0),
    ]),
    (0, True, """/** @param {number[]} xs */
export function f(xs){let s=0;let i=0;while(i<xs.length){s+=xs[i];i++;}return s*i;}""", [
        ([[]], 0.0),
        ([[1.5]], 1.5),
        ([[5.0, -1.0, 0.25, 7.0]], 45.0),
    ]),
    (0, True, """/** @param {number[]} xs */
export function f(xs){let m=0;for(let i=1;i<xs.length;i+=1){m=m*2+xs[i];}return m;}""", [
        ([[]], 0.0),
        ([[1.5]], 0.0),
        ([[5.0, -1.0, 0.25, 7.0]], 3.5),
    ]),
    (0, True, """/** @param {number} n */
export function f(n){let d=0;const top=n<1000?n:1000;n=top;while(n>0){n=n-1;d=d+1;}return d;}""", [
        ([-0.0], 0.0),
        ([1.0], 1.0),
        ([2.5], 3.0),
        ([-3.7], 0.0),
        ([15.0], 15.0),
        ([nan], 1000.0),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){if(!(n<=1000))n=10;const xs=[];for(let i=0;i<n;i++)xs.push(i*i);return xs;}""", [
        ([-0.0], []),
        ([1.0], [0.0]),
        ([2.5], [0.0, 1.0, 4.0]),
        ([-3.7], []),
        ([15.0], [0.0, 1.0, 4.0, 9.0, 16.0, 25.0, 36.0, 49.0, 64.0, 81.0, 100.0, 121.0, 144.0, 169.0, 196.0]),
        ([nan], [0.0, 1.0, 4.0, 9.0, 16.0, 25.0, 36.0, 49.0, 64.0, 81.0]),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){const m=n<5?n:5;if(!(m<=5))return [];const xs=[];for(let i=0;i<m;i++){const k=i+n;xs.push(k*2);}return xs;}""", [
        ([-0.0], []),
        ([1.0], [2.0]),
        ([2.5], [5.0, 7.0, 9.0]),
        ([-3.7], []),
        ([15.0], [30.0, 32.0, 34.0, 36.0, 38.0]),
        ([nan], [nan, nan, nan, nan, nan]),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){const xs=[];for(let i=0;i<4;i++){let k=n;if(i>1)k=i;xs.push(k);}return xs;}""", [
        ([-0.0], [-0.0, -0.0, 2.0, 3.0]),
        ([1.0], [1.0, 1.0, 2.0, 3.0]),
        ([2.5], [2.5, 2.5, 2.0, 3.0]),
        ([-3.7], [-3.7, -3.7, 2.0, 3.0]),
        ([15.0], [15.0, 15.0, 2.0, 3.0]),
        ([nan], [nan, nan, 2.0, 3.0]),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){if(n<=1e3){let s=0;for(let i=0;i<n;i++)s+=i;return s;}return -1;}""", [
        ([-0.0], 0.0),
        ([1.0], 0.0),
        ([2.5], 3.0),
        ([-3.7], 0.0),
        ([15.0], 105.0),
        ([nan], -1.0),
    ]),
    (0, False, """const t=new Float32Array(16);for(let i=0;i<16;i++)t[i]=i*i+0.1;
/** @param {number} n */
export function f(n){return t[n&15];}""", [
        ([-0.0], 0.10000000149011612),
        ([1.0], 1.100000023841858),
        ([2.5], 4.099999904632568),
        ([-3.7], 169.10000610351562),
        ([15.0], 225.10000610351562),
        ([nan], 0.10000000149011612),
    ]),
    (0, False, """const t=[1.5,2.5,3.5,4.5];const k=3;
/** @param {number} n */
export function f(n){if(Number.isInteger(n)&&n>=0&&n<4)return t[n]*k;return t[n&3]+t.length;}""", [
        ([-0.0], 4.5),
        ([1.0], 7.5),
        ([2.5], 7.5),
        ([-3.7], 6.5),
        ([15.0], 8.5),
        ([nan], 5.5),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){return n&2147483647;}""", [
        ([-0.0], 0.0),
        ([1.0], 1.0),
        ([2.5], 2.0),
        ([-3.7], 2147483645.0),
        ([15.0], 15.0),
        ([nan], 0.0),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){return -(n*2+1)/3-(-n);}""", [
        ([-0.0], -0.3333333333333333),
        ([1.0], 0.0),
        ([2.5], 0.5),
        ([-3.7], -1.5666666666666669),
        ([15.0], 4.666666666666666),
        ([nan], nan),
    ]),
    (0, False, """/** @param {number} a
 * @param {number} b */
export function f(a,b){return (a<b)===(b>a)&&(a<=b)===(b>=a)&&!(a!==a&&a===a)||a===b;}""", [
        ([-0.0, -0.0], True),
        ([-0.0, 15.0], True),
        ([1.0, 2.5], True),
        ([2.5, -0.0], True),
        ([2.5, 15.0], True),
        ([-3.7, 2.5], True),
        ([15.0, -0.0], True),
        ([15.0, 15.0], True),
        ([nan, 2.5], True),
    ]),
    (0, False, """/** @param {number} a
 * @param {number} b */
export function f(a,b){let r=0;if(a<b)r+=1;if(a<=b)r+=2;if(a>b)r+=4;if(a>=b)r+=8;if(a===b)r+=16;if(a!==b)r+=32;return r;}""", [
        ([-0.0, -0.0], 26.0),
        ([-0.0, 15.0], 35.0),
        ([1.0, 2.5], 35.0),
        ([2.5, -0.0], 44.0),
        ([2.5, 15.0], 35.0),
        ([-3.7, 2.5], 35.0),
        ([15.0, -0.0], 44.0),
        ([15.0, 15.0], 26.0),
        ([nan, 2.5], 32.0),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){let r=0;if(n)r=1;else r=2;if(!n)r+=10;return n?r:-r;}""", [
        ([-0.0], -12.0),
        ([1.0], 1.0),
        ([2.5], 1.0),
        ([-3.7], 1.0),
        ([15.0], 1.0),
        ([nan], -12.0),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){return Math.abs(n)+Math.PI;}""", [
        ([-0.0], 3.141592653589793),
        ([1.0], 4.141592653589793),
        ([2.5], 5.641592653589793),
        ([-3.7], 6.841592653589793),
        ([15.0], 18.141592653589793),
        ([nan], nan),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){return Math.abs(n);}""", [
        ([-0.0], 0.0),
        ([1.0], 1.0),
        ([2.5], 2.5),
        ([-3.7], 3.7),
        ([15.0], 15.0),
        ([nan], nan),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){let s=0;if(n>0){if(n>10){s=1;}else{s=2;n=5;}s+=n;}else if(n<-1){s=3;}return s+n;}""", [
        ([-0.0], 0.0),
        ([1.0], 12.0),
        ([2.5], 12.0),
        ([-3.7], -0.7000000000000002),
        ([15.0], 31.0),
        ([nan], nan),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){let s=0;{const k=1;s+=k;}{const k=n;s+=k;}for(let i=0;i<3;i++)s+=i;for(let i=0;i<2;i++)s+=i*2;return s;}""", [
        ([-0.0], 6.0),
        ([1.0], 7.0),
        ([2.5], 8.5),
        ([-3.7], 2.3),
        ([15.0], 21.0),
        ([nan], nan),
    ]),
    (1, False, """/** @param {number} n */
export function g(n){return n*3;}
/** @param {number} n */
export function f(n){return g(n)+g(1);}""", [
        ([-0.0], 3.0),
        ([1.0], 6.0),
        ([2.5], 10.5),
        ([-3.7], -8.100000000000001),
        ([15.0], 48.0),
        ([nan], nan),
    ]),
    (0, False, """/** @param {boolean} a
 * @param {boolean} b */
export function f(a,b){let r=a;if(b)r=!r;return r||a===b;}""", [
        ([True, True], True),
        ([True, False], True),
        ([False, True], True),
        ([False, False], True),
    ]),
    (0, False, """/** @param {number[]} xs */
export function f(xs){let s=0;for(let i=0;i<xs.length;i++){for(let j=0;j<xs.length;j++){if(i<j)s+=xs[i]*xs[j];}}return s;}""", [
        ([[]], 0.0),
        ([[1.5]], 0.0),
        ([[5.0, -1.0, 0.25, 7.0]], 25.75),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){const m=n>3?3:2;const xs=[];for(let i=0;i<m;i++){for(let j=0;j<2;j++)n+=j;xs.push(n);}return xs;}""", [
        ([-0.0], [1.0, 2.0]),
        ([1.0], [2.0, 3.0]),
        ([2.5], [3.5, 4.5]),
        ([-3.7], [-2.7, -1.7000000000000002]),
        ([15.0], [16.0, 17.0, 18.0]),
        ([nan], [nan, nan]),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){return Math.floor(n)+0;}""", [
        ([-0.0], 0.0),
        ([1.0], 1.0),
        ([2.5], 2.0),
        ([-3.7], -4.0),
        ([15.0], 15.0),
        ([nan], nan),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){return Math.floor(n);}""", [
        ([-0.0], -0.0),
        ([1.0], 1.0),
        ([2.5], 2.0),
        ([-3.7], -4.0),
        ([15.0], 15.0),
        ([nan], nan),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){return Math.ceil(n);}""", [
        ([-0.0], -0.0),
        ([1.0], 1.0),
        ([2.5], 3.0),
        ([-3.7], -3.0),
        ([15.0], 15.0),
        ([nan], nan),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){return Math.trunc(n);}""", [
        ([-0.0], -0.0),
        ([1.0], 1.0),
        ([2.5], 2.0),
        ([-3.7], -3.0),
        ([15.0], 15.0),
        ([nan], nan),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){return Math.sqrt(n);}""", [
        ([-0.0], -0.0),
        ([1.0], 1.0),
        ([2.5], 1.5811388300841898),
        ([-3.7], nan),
        ([15.0], 3.872983346207417),
        ([nan], nan),
    ]),
    (0, False, """/** @param {number} a
 * @param {number} b */
export function f(a,b){return Math.min(a,b);}""", [
        ([-0.0, -0.0], -0.0),
        ([-0.0, 15.0], -0.0),
        ([1.0, 2.5], 1.0),
        ([2.5, -0.0], -0.0),
        ([2.5, 15.0], 2.5),
        ([-3.7, 2.5], -3.7),
        ([15.0, -0.0], -0.0),
        ([15.0, 15.0], 15.0),
        ([nan, 2.5], nan),
    ]),
    (0, False, """/** @param {number} a
 * @param {number} b */
export function f(a,b){return Math.max(a,b);}""", [
        ([-0.0, -0.0], -0.0),
        ([-0.0, 15.0], 15.0),
        ([1.0, 2.5], 2.5),
        ([2.5, -0.0], 2.5),
        ([2.5, 15.0], 15.0),
        ([-3.7, 2.5], 2.5),
        ([15.0, -0.0], 15.0),
        ([15.0, 15.0], 15.0),
        ([nan, 2.5], nan),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){let s=n;if(n>1){s=s+1;if(s>10)return s*100;s=s*2;const q=s;s=q+1;}else{if(n<-2){return;}s=7;}const q=s+3;if(q>20){if(n===15)return -1;}return q;}""", [
        ([-0.0], 10.0),
        ([1.0], 10.0),
        ([2.5], 11.0),
        ([-3.7], None),
        ([15.0], 1600.0),
        ([nan], 10.0),
    ]),
    (0, False, """/** @param {number[]} xs
 * @param {number} i */
export function f(xs,i){if(i>=0){if(Number.isInteger(i)){if(i<xs.length)return xs[i];}}return -1;}""", [
        ([[], -0.0], -1.0),
        ([[], 2.5], -1.0),
        ([[], 15.0], -1.0),
        ([[1.5], -0.0], 1.5),
        ([[1.5], 2.5], -1.0),
        ([[1.5], 15.0], -1.0),
        ([[5.0, -1.0, 0.25, 7.0], -0.0], 5.0),
        ([[5.0, -1.0, 0.25, 7.0], 2.5], -1.0),
        ([[5.0, -1.0, 0.25, 7.0], 15.0], -1.0),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){const m=n<7?n:7;const xs=[];for(let i=0;i<m;i++)xs.push(i+m);return xs;}""", [
        ([-0.0], []),
        ([1.0], [1.0]),
        ([2.5], [2.5, 3.5, 4.5]),
        ([-3.7], []),
        ([15.0], [7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0]),
        ([nan], [7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0]),
    ]),
    (0, False, """const t=[1,2,3];
/** @param {number} n */
export function f(n){return t[2]+t[0]*n;}""", [
        ([-0.0], 3.0),
        ([1.0], 4.0),
        ([2.5], 5.5),
        ([-3.7], -0.7000000000000002),
        ([15.0], 18.0),
        ([nan], nan),
    ]),
    (0, False, """const t=[1,2,3];
/** @param {number} n */
export function f(n){let s=0;for(let i=0;i<3;i++)s+=t[i]*n;return s;}""", [
        ([-0.0], 0.0),
        ([1.0], 6.0),
        ([2.5], 15.0),
        ([-3.7], -22.200000000000003),
        ([15.0], 90.0),
        ([nan], nan),
    ]),
    (0, False, """const t=[1,2,3];
/** @param {number} n */
export function f(n){let s=0;for(let i=0;i<t.length;i++)s+=t[i]*n;return s;}""", [
        ([-0.0], 0.0),
        ([1.0], 6.0),
        ([2.5], 15.0),
        ([-3.7], -22.200000000000003),
        ([15.0], 90.0),
        ([nan], nan),
    ]),
    (0, False, """/** @param {number} n */
export function f(n){if(n>1){const k=n*2;if(k>10)return k;}return n;}""", [
        ([-0.0], -0.0),
        ([1.0], 1.0),
        ([2.5], 2.5),
        ([-3.7], -3.7),
        ([15.0], 30.0),
        ([nan], nan),
    ]),
]

if __name__ == "__main__":
    def case(item):
        function, forever, source, calls = item
        run(source, [(function, args, expected) for args, expected in calls], forever)
        return len(calls)

    with ThreadPoolExecutor(4) as pool:
        total = sum(pool.map(case, CASES))
    print(f"{len(CASES)} exported functions and {total} calls passed")

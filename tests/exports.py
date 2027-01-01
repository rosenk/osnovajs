"""Call a compiled public function from a small Core test entry."""
from pathlib import Path
from struct import pack
import subprocess
import tempfile


def call(library, source, condition, expected):
    # Keep the exported function verbatim. Append a caller checking its
    # f64 result and printing the boolean through the ordinary host write.
    def word(n):
        return pack("<Q", n)

    def text(data):
        return word(len(data)) + data

    def var(i):
        return b"\0" + pack("<I", i)

    def integer(n, bits):
        return b"\1" + word(n) + bytes(8) + bytes([bits, 0])

    loc = pack("<III", 0, 1, 1)

    def bind(i, expr, body):
        return b"\1" + pack("<I", i) + expr + loc + body + loc

    def write(i, msg):
        op = b"\x1b" + text(b"write") + word(3) + integer(1, 32) + var(i) + integer(len(msg), 64)
        return bind(i, b"\x08" + text(msg), bind(i + 1, op, b"\0\5" + loc))

    tail = bytes(90) + bytes(144) + bytes(4) + word(1) + bytes(24) + word(1) + text(bytes(source)) + bytes(16)
    names = word(1) + text(b"c")
    assert library.endswith(names + tail)
    function = library[44:-len(names + tail)]
    invoke = b"\x1e" + bytes(16) + word(1) + bytes([4, condition])
    eq = b"\3\x0e" + var(1) + b"\3" + pack("<dB", expected, 1)
    body = bind(1, invoke, bind(2, eq, b"\2" + var(2) + write(3, b"ok") + write(5, b"bad") + loc))
    entry = bytes(8) + text(b"(start)") + bytes(16 + 1 + 75) + body + loc
    variables = word(7) + b"".join(text(x) for x in b"c v correct yes n no m".split())
    metadata = bytes(8) + b"\1" + word(1) + bytes(18) + b"\1" + word(1) + tail[28:]
    return library[:36] + word(2) + function + entry + variables + metadata


with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    source = Path("tests/conformance/03-control/join-branches.mjs")
    packet = folder / "export.osnc"
    subprocess.run(["target/osnovajs", source, packet], check=True, env={"PATH": ""})
    library = packet.read_bytes()
    for flag, expected in [(False, 2), (True, 1)]:
        linked = folder / "caller.osnc"
        linked.write_bytes(call(library, source, flag, expected))
        assert subprocess.check_output(["osnova", "run", linked]) == b"ok"

    for code, result in [
        ("if (flag) {return z;} else {return 3;}", "if flag"),
        ("return flag ? z : 3;", "if flag"),
        ("let n; if(flag) n=z; else n=5; return n;", "if flag"),
        ("let n; if(flag) n=z; return n;", None),
        ("let n; if(flag) n=z; else n=true; return n;", None),
        ("let n; if(flag) n=z; else n+=1; return n;", None),
        ("let n; if(flag) n=z; else return 1; return n;", None),
        ("return missing;", None),
    ]:
        src = folder / "input.mjs"
        src.write_text("/** @param {boolean} flag\n * @param {number} z */\nexport function f(flag,z){" + code + "}")
        packet.unlink(missing_ok=True)
        status = subprocess.run(["target/osnovajs", src, packet], capture_output=True)
        if result is None:
            assert status.returncode and not packet.exists(), code
        else:
            assert not status.returncode, status.stderr
            printed = subprocess.check_output(["osnova", "print", packet], text=True)
            assert result in printed and "flag: bool, z: f64" in printed, printed
print("Public function calls and branch joins passed")

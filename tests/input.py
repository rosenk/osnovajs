"""Compile each argv program once and exercise the binary with new inputs."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

wine = "--wine" in sys.argv
wine_env = {**os.environ, "WINEDEBUG": "-all"}

cases = {
    "closure": [(("5",), "10"), (("-1.5",), "-3"), ((), "NaN")],
    "try-catch": [(("-0",), "zero"), (("4",), "0.25"), ((), "NaN")],
    "two-classes": [(("1",), "5"), (("-1",), "1"), ((), "1")],
    "loop-with-clamped-count": [(("100",), "5050"), (("4.9",), "10"), (("-1",), "0"),
                                (("1001",), "500500"), (("NaN",), "500500"), ((), "500500")],
    "record": [(("2", "5"), "15"), (("-1", "5"), "0"), (("1.5", "-2"), "-5"), ((), "NaN")],
    "add": [(("4", "8"), "12"), (("-1.5", "2e1"), "18.5"), (("", "003"), "3"), (("1",), "NaN"),
            (("0x10", "0b010"), "18"), (("0o17", "0B1"), "16"), (("0xg", "3"), "NaN"),
            (("0x20000000000003", "0"), "9007199254740996")],
    "divide": [(("12", "4"), "3"), (("1", "3"), "0.3333333333333333"), (("5", "2"), "2.5"), (("1", "0"), "Infinity"),
               (("0", "0"), "NaN"), (("0", "-2"), "-0")],
    "missing-argument": [((), "none"), (("",), ""), (("value",), "value"), (('say "hi"',), 'say "hi"'), (("a b\\",), "a b\\")],
    "not-a-number": [(("x",), "not a number"), (("  -3.25 ",), "-6.5"), (("-0",), "-0"), ((), "not a number")],
    "text": [(("🌍а",), "3\n🌍а!"), (("",), "0\n!"), (("x" * 256,), "256\n" + "x" * 256 + "!")],
    "branch": [(("3", "2"), "first"), (("2", "3"), "second"), (("NaN", "1"), "second")],
    "number-formats": [(("1",), "1e+21\n1e-7\n-0\n0.1"), (("2",), "2e+21\n2e-7\n-0\n0.2")],
}
with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    for name, checks in cases.items():
        src = folder / "test.js"
        fixture = Path("tests/conformance/16-input") / (name + ".mjs")
        src.write_text("\n".join(s for s in fixture.read_text().splitlines() if not s.startswith("//")))
        packet = folder / (name + ".osnc")
        program = folder / name
        subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
        src.unlink()
        data = packet.read_bytes()
        assert b"std/" not in data and b"process.argv" not in data
        subprocess.run(["osnova", "build", "--forbid-busy", "-o", program, packet], check=True)
        assert b"ArgumentsUnavailable" not in data and b"js_init" not in data
        windows = program.with_suffix(".exe")
        if wine:
            subprocess.run(["osnova", "build", "--target", "windows", "--forbid-busy", "-o", windows, packet], check=True)
        packet.unlink()
        if name == "text":
            result = subprocess.run([program], capture_output=True)
            assert result.returncode and b"TypeError" in result.stderr and not result.stdout
            if wine:
                result = subprocess.run(["wine", windows], env=wine_env, capture_output=True, timeout=60)
                assert result.returncode and b"TypeError" in result.stderr and not result.stdout, result
        for args, expected in checks:
            got = subprocess.check_output([program, *args], env={"PATH": ""}, timeout=5).decode()
            assert got == expected + "\n", (name, args, got, expected)
            if wine:
                win = subprocess.check_output(["wine", windows, *args], env=wine_env, timeout=60)
                assert win == got.encode(), (name, args, win, got)
print("Runtime input checks passed", sum(map(len, cases.values())))

with tempfile.TemporaryDirectory(dir="target") as tmp:
    folder = Path(tmp)
    src, packet, program = folder / "mixed.js", folder / "mixed.osnc", folder / "mixed"
    src.write_text('const y=Number(process.argv[3]);const z=Number(process.argv[2]);'
                   'console.log((y+1)*(z-2));console.log(z>0?z*2:1-z);'
                   'console.log("label="+process.argv[4]+"!");')
    subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
    subprocess.run(["osnova", "build", "--forbid-busy", "-o", program, packet], check=True)
    for args, want in [(("4", "6", "hi"), "14\n8\nlabel=hi!\n"), (("-1", "2", ""), "-9\n2\nlabel=!\n")]:
        assert subprocess.check_output([program, *args], text=True) == want
    for code in [
        "const x=Number(process.argv[2]);x+=1;console.log(x);",
        "const p={x:process.argv[2]};p.y=1;console.log(p.x);",
        "const p={x:1,x:process.argv[2]};console.log(p.x);",
        "const p={__proto__:process.argv[2]};console.log(p.__proto__);",
        "let n=Number(process.argv[2]);if(n>5)n=5;let s=0;for(let i=0;i<n;i--)s+=i;console.log(s);",
        "const process=1;console.log(process.argv[2]);",
        "const Number=2;console.log(Number(process.argv[2]));",
        "const a=process.argv[2];console.log(a);unknown();",
        "console.log(process.argv[1]);",
        "const x=process.argv[2];console.log(x===undefined?0:x.length);",
    ]:
        packet.unlink(missing_ok=True)
        src.write_text(code)
        status = subprocess.run(["target/osnovajs", src, packet], capture_output=True)
        assert status.returncode and not packet.exists(), code
    for code, args, expected in [
        ("const x=process.argv[2];" + "console.log(x);" * 30, ["hi"], "hi\n" * 30),
        ("let n=Number(process.argv[2]);let s=0;for(let i=0;i<n;i++)s+=i;console.log(s);", ["4"], "6\n"),
        ("let n=Number(process.argv[2]);if(n>5)n=process.argv[3].length;console.log(n);", ["2"], "2\n"),
        ("let n=Number(process.argv[2]);let x=0;while(n>0){if(n>2){x+=2;}else x+=1;n-=1;}console.log(x);", ["4"], "6\n"),
    ]:
        src.write_text(code)
        subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
        busy = "for(" in code or "while(" in code
        if busy:
            denied = subprocess.run(["osnova", "check", "--forbid-busy", packet], capture_output=True)
            assert denied.returncode and b"Busy" in denied.stderr, denied
        policy = "--allow-busy" if busy else "--forbid-busy"
        subprocess.run(["osnova", "build", policy, "-o", program, packet], check=True)
        assert subprocess.check_output([program, *args], text=True, timeout=5) == expected
print("Grouped expressions, argument order and unsupported input cases passed")

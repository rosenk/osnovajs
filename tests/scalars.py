"""Run closed scalar packages through the native backend."""
from pathlib import Path
import tempfile
import subprocess

with tempfile.TemporaryDirectory(dir="target") as folder:
    base = Path(folder)
    source, packet, exe = base / "input.js", base / "out.osnc", base / "out"
    for src, output in [
        ("console.log(sum(4,5));function sum(a,b){return a+b;}", "9\n"),
        ("console.log(twice(8))\nfunction twice(x){return x*2;}", "16\n"),
        ("console.log((-2)**2);console.log(2**3**2)", "4\n512\n"),
        ("console.log(1e-6); console.log(1e20);", "0.000001\n100000000000000000000\n"),
        ("console.log(9007199254740993);console.log(9007199254740995)",
         "9007199254740992\n9007199254740996\n"),
        ("console.log(Math.round(-0.5));console.log(Math.trunc(-0.9));console.log(-6%2)", "-0\n-0\n-0\n"),
        ('const a=0.1; {let a="x";console.log(a+2);}console.log(a+0.2);', "x2\n0.30000000000000004\n"),
    ]:
        source.write_text(src)
        subprocess.run(["target/osnovajs", source, packet], check=True, env={"PATH": ""})
        subprocess.run(["osnova", "build", "-o", exe, packet], check=True)
        got = subprocess.check_output([exe], text=True)
        if got != output:
            raise AssertionError((src, got, output))
        packet.unlink()
    for src in ["console.log(-2**2)", "console.log(1.2**11)", "let n=1;let n=2;console.log(2)",
                "console.log(1);foo()", "console.log(1);if(false)console.log(2)"]:
        source.write_text(src)
        result = subprocess.run(["target/osnovajs", source, packet], capture_output=True)
        if not result.returncode or packet.exists() or b"error[" not in result.stderr:
            raise AssertionError(src)
print("Closed scalars and lexical blocks passed")

with tempfile.TemporaryDirectory(dir="target") as folder:
    base = Path(folder)
    source, packet = base / "scope.js", base / "scope.osnc"
    for src, effect, site in [
        ("const x=1; {console.log(x);let x=2;}", "ReferenceError", "1:25"),
        ("const rate=1;\n{ rate=3; }", "TypeError", "2:3"),
        ("{let rate=1;}\nconsole.log(rate);\nconst rate=2;", "ReferenceError", "2:13"),
    ]:
        source.write_text(src)
        subprocess.run(["target/osnovajs", source, packet], check=True)
        for command in ["check", "build"]:
            args = ["osnova", command, packet]
            if command == "build":
                args.extend(["-o", base / "rejected"])
            result = subprocess.run(args, text=True, capture_output=True)
            if (not result.returncode or "error[A3]" not in result.stderr or effect not in result.stderr
                    or f"scope.js:{site}" not in result.stderr or (base / "rejected").exists()):
                raise AssertionError((src, result.stderr))
        packet.unlink()
print("Unhandled lexical exceptions checked by Osnova")

"""Actual arguments are local to a call and separate from named parameters."""
from pathlib import Path
import subprocess
import tempfile

with tempfile.TemporaryDirectory(dir="target") as tmp:
    root = Path(tmp)
    src, packet, exe = root / "args.js", root / "args.osnc", root / "args"
    for source, expected in [
        ("function size(){return arguments.length;} console.log(size());console.log(size(1,2,3));", "0\n3\n"),
        ("function read(x){return arguments[1]+x;}console.log(read(2,3));", "5\n"),
        ("function size(x){return arguments.length+x;}console.log(size(2,3));", "4\n"),
        ("function bad(){return arguments;}console.log(bad(1));", None),
        ("function bad(){return arguments.callee;}console.log(bad(1));", None),
        ("function bad(){return arguments[1];}console.log(bad(1));", False),
    ]:
        src.write_text(source)
        packet.unlink(missing_ok=True)
        status = subprocess.run(["target/osnovajs", src, packet], capture_output=True)
        if expected is None:
            assert status.returncode > 0 and not packet.exists(), source
        elif expected is False:
            # The package is valid, but Osnova refuses the index.
            assert not status.returncode, status.stderr
            check = subprocess.run(["osnova", "check", packet], capture_output=True)
            assert check.returncode and b"error[A4]" in check.stderr, source
        else:
            assert not status.returncode, status.stderr
            subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
            assert subprocess.check_output([exe], text=True) == expected
print("Local arguments checks passed")

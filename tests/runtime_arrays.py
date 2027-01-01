"""Fixed numeric arrays preserve source values and Core index diagnostics."""
from pathlib import Path
import subprocess
import tempfile

with tempfile.TemporaryDirectory(dir="target") as tmp:
    root = Path(tmp)
    src, packet, exe = root / "array.js", root / "array.osnc", root / "array"
    for body, expected in [
        ("const a=new Float32Array([x,2,3,4]);console.log(a[0]);", "0.10000000149011612\n"),
        ("const a=[x,2,3,4];let s=0;for(let i=0;i<2;i++){for(let j=0;j<2;j++)s+=a[i*2+j];}console.log(s);", "9.1\n"),
        ("const a=[x,2,3];for(let i=0;i<2;i++){for(let j=0;j<2;j++)a[i*2+j]=x;}console.log(a[0]);", None),
        ("const a=[x,x+1,3];const before=a[1];a[1]=x*2;console.log(before);console.log(a[1]);console.log(a.length);", "1.1\n0.2\n3\n"),
        ("const a=new Float32Array(2);a[1]=x;console.log(a[0]);console.log(a[1]);console.log(a.length);", "0\n0.10000000149011612\n2\n"),
        ("const a=new Float32Array(7);for(let i=0;i<7;i++)a[i]=i+x;let s=0;for(let i=0;i<7;i+=3)s+=a[i];console.log(s);", "9.299999810755253\n"),
        ("const a=[x,2];const b=[a.length,a[1]];console.log(b[0]);", "2\n"),
        ("const a=[x,2];for(let i=0;i<3;i++)a[i]=x;console.log(a[0]);", None),
        ("const a=[x,2];console.log(a[2]);", None),
        ("const a=new Float32Array(2);a[2]=x;console.log(a[0]);", None),
        ("const a=[x,2];console.log(a[x]);", None),
    ]:
        src.write_text("const x=Number(process.argv[2]);\n" + body)
        packet.unlink(missing_ok=True)
        subprocess.run(["target/osnovajs", src, packet], check=True, env={"PATH": ""})
        checked = subprocess.run(["osnova", "check", "--forbid-busy", packet], capture_output=True)
        if expected is None:
            assert checked.returncode and b"error[A4]" in checked.stderr and b"array.js:2:" in checked.stderr, checked.stderr
        else:
            assert not checked.returncode, checked.stderr
            subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
            assert subprocess.check_output([exe, "0.1"], text=True) == expected
print("Numeric array checks passed")

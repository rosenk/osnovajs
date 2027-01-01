"""Run closed scalar packages through the native backend."""
from pathlib import Path
import tempfile
import subprocess

with tempfile.TemporaryDirectory(dir="target") as folder:
    base = Path(folder)
    source, packet, exe = base / "input.js", base / "out.osnc", base / "out"
    for src, output in [
        ("const a={v:1,p:{x:2}};const b={...a};b.v=5;const c=b.p;c.x=3;console.log(a.v);console.log(b.v);console.log(a.p.x);", "1\n5\n3\n"),
        ("const a={v:1};const b=a;b.v=5;console.log(a.v);", "5\n"),
        ("const a={v:1};const b={v:1};b.v=5;console.log(a.v);", "1\n"),
        ("const ps=[{v:1},{v:2}];const p=ps[1];p.v=7;console.log(ps[1].v);", "7\n"),
        ("const a={};a.p={x:4};const b=a.p;b.y=6;console.log(a.p.x+a.p.y);", "10\n"),
        ("const ps=[];for(let i=0;i<3;i++){ps.push({v:i});}console.log(ps[0].v+ps[2].v);", "2\n"),
        ("function find(xs){for(const x of xs){if(x>2)return x;}return -1;}console.log(find([1,4,8]));console.log(find([]));", "4\n-1\n"),
        ("function pick(n){for(let i=0;i<4;i++){for(let j=0;j<4;j++){if(j===n)return i*10+j;}}return 99;}console.log(pick(2));console.log(pick(6));", "2\n99\n"),
        ("let n=0;for(let i=0;i<5;i++){if(i===2)break;else n+=i;}console.log(n);", "1\n"),
        ("let n=0;for(let i=0;i<5;i++){if(i===2)continue;else n+=i;}console.log(n);", "8\n"),
        ("let s=0;for(const x of [1,2,3]){if(x===2)break;s+=x;}console.log(s);", "1\n"),
        ("let s=0;for(let i=0;i<3;i++){for(let j=0;j<2;j++){s+=1;}}console.log(s);", "6\n"),
        ("const a=[];for(let i=0;i<4;i++){a.push([i,i+1]);}console.log(a[2][1]);", "3\n"),
        ("const a=[1,2]; const b=a; b[1]=7; console.log(a[1]);", "7\n"),
        ("console.log(1);if(false)console.log(2)", "1\n"),
        ("let n=1;if(n>0){n+=2;}else{n=9;}console.log(n);", "3\n"),
        ("let n=0;for(let i=4;i>0;--i)if(i!==2)n+=i;console.log(n);", "8\n"),
        ("const a=[8,5,4,2];const b=a;b.push(7);console.log(a[0]);console.log(a[3]);console.log(a[4]);", "8\n2\n7\n"),
        ("const a=[[8,7],[6,5]];console.log(a[0][1]);console.log(a[1][0]);", "7\n6\n"),
        ("let s=0;for(const x of [3,2,1])s=s*10+x;console.log(s);", "321\n"),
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
    for src in ["const a={__proto__:{v:1}};console.log(a.v);",
                "const a={v:1};a.v+=3;console.log(a.v);",
                "const a={get v(){return 1;}};console.log(a.v);",
                "if(true)throw 1;console.log(2)", "if(true)while(true){}console.log(2)",
                "for(let i=0;i<5;i++)throw i;console.log(2)","console.log([1,,2].length)", "console.log([1,2][1.5])",
                "let s=0;for(let i=0;i<5;i++){i=0;s+=1;}console.log(s);",
                "if(external)console.log(2);console.log(1);", "console.log(-2**2)", "console.log(1.2**11)", "let n=1;let n=2;console.log(2)",
                "console.log(1);foo()"]:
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

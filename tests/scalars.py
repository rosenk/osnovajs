"""Run closed scalar packages through the native backend."""
from pathlib import Path
import tempfile
import subprocess

with tempfile.TemporaryDirectory(dir="target") as folder:
    base = Path(folder)
    source, packet, exe = base / "input.js", base / "out.osnc", base / "out"
    for src, output in [
        ('const a=new Uint8Array([1,2,3,4]);a.set(a.subarray(0,3),1);console.log(a.join(","));', "1,1,2,3\n"),
        ("const a=new Uint16Array([1,2,3,4]);a.set(a.subarray(1),0);console.log(a.join());", "2,3,4,4\n"),
        ("const a=new Float32Array(2);a[0]=0.1;a[1]=16777217;console.log(a[0]);console.log(a[1]);",
         "0.10000000149011612\n16777216\n"),
        ('const a=new Uint8Array([300,-1,257.99,-1.7]);console.log(a.join(":"));', "44:255:1:255\n"),
        ("const a=new Uint8Array([1,2,3,4]);const b=a.subarray(-3).subarray(1,2);b.fill(8);console.log(a.join());", "1,2,8,4\n"),
        ("const a=new Uint8Array([1]);const b=new Uint8Array(a);b[0]=9;console.log(a[0]);", "1\n"),
        ("const a=new Uint16Array([65537,-1]);console.log(a.join());", "1,65535\n"),
        ("console.log(new Uint8Array(2)[0]);", "0\n"),
        ("const x=9;const k=4;console.log([1,2].map((x,i)=>x*k+i).join());console.log(x);", "4,9\n9\n"),
        ("console.log([1,2,3].filter((x)=>x>1).reduce((a,b)=>a+b,10));", "15\n"),
        ("console.log([].reduce((a,b)=>a+b,7));console.log([].map((a)=>a+1).length);", "7\n0\n"),
        ("const a=[2,-1,7,2];const b=a.sort((x,y)=>y-x);console.log(a.join());console.log(b.join());",
         "7,2,2,-1\n7,2,2,-1\n"),
        ("class C{get x(){return 3;}}console.log(new C().x);", "3\n"),
        ("class C{#x=1;bump(){this.#x+=1;return this.#x;}}const a=new C();const b=new C();"
         "console.log(a.bump());console.log(a.bump());console.log(b.bump());", "2\n3\n2\n"),
        ("class C{get x(){return this.v*2;}set x(n){this.v=n/2;}}const a=new C();a.x=6;console.log(a.x);", "6\n"),
        ("class C{}const a=new C();const b=new C();C.prototype.flag=true;a.flag=false;"
         "console.log(a.flag);console.log(b.flag);", "false\ntrue\n"),
        ("class P{constructor(n){this.x=n;}add(y){this.x+=y;return this;}value(){return this.x;}}"
         "const a=new P(3);const b=new P(6);console.log(a.add(4).value());console.log(b.value());", "7\n6\n"),
        ("class A{constructor(n){this.n=n;}get(){return this.n;}}class B extends A{}"
         "const b=new B(6);console.log(b.get());console.log(b instanceof A);console.log(new A(2) instanceof B);", "6\ntrue\nfalse\n"),
        ("class M{static f(x){return x*2;}f(x){return x*3;}}console.log(M.f(4));console.log(new M().f(4));", "8\n12\n"),
        ("class A{constructor(n){this.n=n;}}class B extends A{constructor(n){super(n);this.m=2;}"
         "sum(){return this.m+this.n;}}console.log(new B(4).sum());", "6\n"),
        ("class A{f(){return 4;}}class B{f(){return 2;}}function sum(xs){let n=0;"
         "for(const x of xs)n+=x.f();return n;}console.log(sum([new A(),new B()]));", "6\n"),
        ("class C{value(){return 7;}}const f=new C().value;console.log(f());", "7\n"),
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
        ("console.log([1].map((x)=>x++).length);", "1\n"),
        ("const a={v:1};a.v+=3;console.log(a.v);", "4\n"),
        ("console.log([1,2].map((x)=>x*2).reverse().join());", "4,2\n"),
        ('const a=0.1; {let a="x";console.log(a+2);}console.log(a+0.2);', "x2\n0.30000000000000004\n"),
    ]:
        source.write_text(src)
        subprocess.run(["target/osnovajs", source, packet], check=True, env={"PATH": ""})
        subprocess.run(["osnova", "build", "-o", exe, packet], check=True)
        got = subprocess.check_output([exe], text=True)
        if got != output:
            raise AssertionError((src, got, output))
        packet.unlink()
    for src in ["const a=new Uint8Array(1);a.push(1);console.log(a.length);",
                "const a=new Uint8Array(2);a.set([2,3],1);console.log(a.join());",
                "const Uint8Array=2;console.log(new Uint8Array(1).length);",
                "console.log([1].map(async (x)=>x).length);",
                "console.log([1].map((x)=>{x+1;}).join());",
                "console.log([1,2].sort((a,b)=>a+b).join());",
                "class C{f(){return this.f();}}console.log(new C().f());",
                "class C{get x(){return 3;}}const c=new C();c.x=7;console.log(c.x);",
                "class C{#n=2;get(){return this.#m;}}console.log(new C().get());",
                "class C{constructor(x){this.x=x;}}console.log(new C().x);",
                "class C extends Missing{}console.log(1);",
                "const a={__proto__:{v:1}};console.log(a.v);",
                "const a={get v(){return 1;}};console.log(a.v);",
                "if(true)while(true){}console.log(2)",
                "console.log([1,,2].length)",
                "let s=0;for(let i=0;i<5;i++){i=0;s+=1;}console.log(s);",
                "if(external)console.log(2);console.log(1);", "console.log(-2**2)", "console.log(1.2**11)", "let n=1;let n=2;console.log(2)",
                "console.log(1);foo()"]:
        source.write_text(src)
        result = subprocess.run(["target/osnovajs", source, packet], capture_output=True)
        if not result.returncode or packet.exists() or b"error[" not in result.stderr:
            raise AssertionError(src)
    for expr, key in [("[1,2].sort((a,b)=>a+b).join()", "sort")]:
        src = f"console.log({expr});"
        source.write_text(src)
        result = subprocess.run(["target/osnovajs", source, packet], text=True, capture_output=True)
        if (not result.returncode or packet.exists() or "error[unsupported]" not in result.stderr
                or f"input.js:1:{src.index(key) + 1}" not in result.stderr):
            raise AssertionError((src, result.stderr))
print("Closed scalars and lexical blocks passed")

with tempfile.TemporaryDirectory(dir="target") as folder:
    base = Path(folder)
    source, packet = base / "scope.js", base / "scope.osnc"
    for src, effect, site, code in [
        ("class C{f(){\nreturn this.x;}}const f=new C().f;console.log(f());", "TypeError", "2:8", "A3"),
        ("const x=1; {console.log(x);let x=2;}", "ReferenceError", "1:25", "A3"),
        ("const rate=1;\n{ rate=3; }", "TypeError", "2:3", "A3"),
        ("{let rate=1;}\nconsole.log(rate);\nconst rate=2;", "ReferenceError", "2:13", "A3"),
        ("if(true)throw 1;console.log(2)", "Exception", "1:9", "A3"),
        ("for(let i=0;i<5;i++)throw i;console.log(2)", "Exception", "1:21", "A3"),
        ("console.log([1,2][1.5])", "outside the array", "1:19", "A4"),
    ]:
        source.write_text(src)
        subprocess.run(["target/osnovajs", source, packet], check=True)
        for command in ["check", "build"]:
            args = ["osnova", command, packet]
            if command == "build":
                args.extend(["-o", base / "rejected"])
            result = subprocess.run(args, text=True, capture_output=True)
            if (not result.returncode or f"error[{code}]" not in result.stderr or effect not in result.stderr
                    or f"scope.js:{site}" not in result.stderr or (base / "rejected").exists()):
                raise AssertionError((src, result.stderr))
        packet.unlink()
print("Unhandled lexical exceptions checked by Osnova")

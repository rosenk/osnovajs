"""Closed programs that are evaluated before Core; Node gave the outputs."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile

PROGRAMS = [
    ("if (true) console.log(1); else console.log(2);", "1\n"),
    ("if (true) console.log(1)\nelse console.log(2);", "1\n"),
    ("console.log((1 || 2) ?? 3);", "1\n"),
    ("switch (1) { default: switch(2) { default: console.log(3); } }", "3\n"),
    ('let a=1;{let a=2;a++;console.log(a);}console.log(a);',
     '3\n1\n'),
    ('function mk(){let n=0;return {inc:()=>++n,dec(){n--;return n;},get:function(){return n;}};}const c=mk(),d=mk();c.inc();c.inc();d.dec();console.log(c.get(),d.get());',
     '2 -1\n'),
    ('const fs=[];for(let i=0;i<3;i++){fs.push(()=>{i+=10;return i;});}console.log(fs[0](),fs[0](),fs[1](),fs[2]());',
     '10 20 11 12\n'),
    ('const fs=[];for(const x of [1,2,3]){fs.push(()=>x*2);}let s="";for(const f of fs)s+=f()+";";console.log(s);',
     '2;4;6;\n'),
    ('function f(n){switch(n){case 0:return "zero";case 1:case 2:{let r="few";return r;}default:return "many";case 9:return "nine";}}console.log(f(0),f(1),f(2),f(5),f(9));',
     'zero few few many nine\n'),
    ('function f(n){let s="";switch(n){default:s+="d";case 1:s+="1";break;case 2:s+="2";}return s;}console.log(f(0),f(1),f(2));',
     'd1 1 2\n'),
    ('function f(x){try{if(x)throw new Error("bad "+x);return "ok";}catch(e){return e.message;}finally{console.log("fin",x);}}console.log(f(0));console.log(f(7));',
     'fin 0\nok\nfin 7\nbad 7\n'),
    ('function f(){try{return 1;}finally{return 2;}}console.log(f());',
     '2\n'),
    ('function f(){for(let i=0;i<5;i++){try{if(i===1)continue;if(i===3)break;console.log(i);}finally{console.log("f"+i);}}return "end";}console.log(f());',
     '0\nf0\nf1\n2\nf2\nf3\nend\n'),
    ('try{throw "text";}catch(e){console.log(e+"!");}',
     'text!\n'),
    ('const fib=n=>n<2?n:fib(n-1)+fib(n-2);console.log(fib(15));',
     '610\n'),
    ('function even(n){return n===0||odd(n-1);}function odd(n){return n!==0&&even(n-1);}console.log(even(20),odd(7),even(7));',
     'true true false\n'),
    ('function f(a,b=a+1,...r){return a+b+r.length;}console.log(f(1),f(1,5),f(1,5,6,7),f(1,undefined,3));',
     '3 6 8 4\n'),
    ('function sum(...xs){return xs.reduce((a,b)=>a+b,0);}const q=[1,2,3];console.log(sum(...q,4,...[5,6]));',
     '21\n'),
    ('const o={};o.x=1;o.y=2;for(const k in o)console.log(k,o[k]);',
     'x 1\ny 2\n'),
    ('const a=[3,1,2];a.sort((x,y)=>x-y);console.log(a.join());a.sort((x,y)=>y-x);console.log(a.join("-"));',
     '1,2,3\n3-2-1\n'),
    ('const a=["b","a","c"];a.sort();console.log(a.join());console.log([10,9,1].sort().join());',
     'a,b,c\n1,10,9\n'),
    ('const a=[{k:1,v:"a"},{k:0,v:"b"},{k:1,v:"c"},{k:0,v:"d"}];a.sort((x,y)=>x.k-y.k);console.log(a.map(x=>x.v).join(""));',
     'bdac\n'),
    ('const a=[1,2,3,4,5];console.log(a.slice(1,3).join(),a.slice(-2).join(),a.slice(2).length,a.indexOf(3),a.includes(9),a.indexOf(9));',
     '2,3 4,5 3 2 false -1\n'),
    ('const a=[1,2,3];console.log(a.pop(),a.shift(),a.length,a.unshift(7,8),a.join());',
     '3 1 1 3 7,8,2\n'),
    ('const a=[1,2,3];console.log(a.concat([4,5],6).join(),a.reverse().join(),a.fill(0).join());',
     '1,2,3,4,5,6 3,2,1 0,0,0\n'),
    ('const a=[1,2,3,4];console.log(a.some(x=>x>3),a.every(x=>x>1),a.find(x=>x>2),a.findIndex(x=>x>2),a.filter((x,i)=>i%2===0).join());',
     'true false 3 2 1,3\n'),
    ('const a=[];for(let i=0;i<20;i++)a.push(i*i);console.log(a.length,a[19]);a.length=3;console.log(a.join());',
     '20 361\n0,1,4\n'),
    ('const u=new Uint8Array([1,2,300]);u[0]=-1;console.log(u.join());const i8=new Int8Array(2);i8[0]=200;i8[1]=-129;console.log(i8[0],i8[1]);',
     '255,2,44\n-56 127\n'),
    ('const f=new Float32Array(3);f[0]=0.1;f[1]=1e40;f[2]=16777217;console.log(f[0],f[1],f[2]);',
     '0.10000000149011612 Infinity 16777216\n'),
    ('const u=new Uint32Array(1);u[0]=-1;const i=new Int32Array(1);i[0]=4294967295;const s=new Int16Array(1);s[0]=40000;console.log(u[0],i[0],s[0]);',
     '4294967295 -1 -25536\n'),
    ('const a=new Float64Array(6);const b=a.subarray(2,5);b[0]=7;b.set([1,2],1);console.log(a.join(),b.length);',
     '0,0,7,1,2,0 3\n'),
    ('console.log(5%3,-5%3,5%-3,5.5%2,-0%1,0.1+0.2,1/3,1e21,1e-7,123456789012345680000);',
     '2 -2 2 1.5 -0 0.30000000000000004 0.3333333333333333 1e+21 1e-7 123456789012345680000\n'),
    ('console.log(1<<31,1<<32,-1>>>0,-1>>1,5&3,5|3,5^3,~5,2**10,2**-1);',
     '-2147483648 1 4294967295 -1 1 7 6 -6 1024 0.5\n'),
    ('console.log(7>>>1,-7>>>28,-7>>28,1.9|0,-1.9|0,4294967296.5|0,1e10|0);',
     '3 15 -1 1 -1 0 1410065408\n'),
    ('console.log(Math.max(1,3,2),Math.min(),Math.max(),Math.min(-0,0),Math.max(-0,0),Math.sign(-3),Math.abs(-2.5),Math.round(-0.4));',
     '3 Infinity -Infinity -0 0 -1 2.5 -0\n'),
    ('console.log("a"<"b","a"<"B","abc"<"abd","ab"<"abc",1<2,2<=2,NaN<1,NaN===NaN,0===-0);',
     'true false true true true true false false true\n'),
    ('console.log(null??"d",undefined??0,0??1,0||"x",""&&1,null==undefined,null===undefined,null==0);',
     'd 0 0 x  true false false\n'),
    ('const o={f(){return this.n;},n:4};console.log(o.f(),o.f?.());const g=null;console.log(g?.(1));',
     '4 4\nundefined\n'),
    ('console.log(typeof 1,typeof "a",typeof true,typeof undefined,typeof null,typeof {},typeof [],typeof (()=>1));',
     'number string boolean undefined object object object function\n'),
    ('let s="";for(let i=0;i<5;i++)s+=`${i}:${i*i},`;console.log(s,s.length);',
     '0:0,1:1,2:4,3:9,4:16, 21\n'),
    ('console.log(`a${1+1}b${"c"}${true}${null}`);console.log("x\\ty\\\\n\\u0041\\x42");',
     'a2bctruenull\nx\ty\\nAB\n'),
    ('let i=0;while(true){if(++i>5)break;if(i%2)continue;console.log(i);}do{i--;}while(i>0);console.log(i);',
     '2\n4\n0\n'),
    ('let x=5;x+=2;x-=1;x*=3;x/=2;x%=5;x**=2;x<<=2;x>>=1;x|=8;x&=12;x^=3;console.log(x);let y=null;y??=3;y||=4;y&&=5;console.log(y);',
     '11\n5\n'),
    ('const a=[1,2];a[0]+=5;a[1]++;--a[0];console.log(a[0],a[1]++,a[1]);const o={n:1};o.n++;o.n*=4;console.log(o.n);',
     '5 3 4\n8\n'),
    ('function f(){return arguments.length+arguments[0];}console.log(f(1,2,3));',
     '4\n'),
    ('let n=0;const a=[n++,n++,n++];console.log(a.join(),n,(n++,n));',
     '0,1,2 3 4\n'),
    ('console.log([1,2,3].map((x,i,a)=>x*i+a.length).join());',
     '3,5,9\n'),
    ('let t=0;[1,2,3].forEach(x=>{t+=x;});console.log(t);console.log([1,2,3].reduce((a,x)=>a*x));',
     '6\n6\n'),
    ('console.log("hello".slice(1,3),"hello".indexOf("l"),"hello".includes("ell"),"ab".repeat(3),"hello".startsWith("he"),"hello".endsWith("lo"),"abc".charCodeAt(1),"abc"[1]);',
     'el 2 true ababab true true 98 b\n'),
    ('const o={a:1};const p={...o,b:2,a:3};console.log(p.a,p.b,o.a);',
     '3 2 1\n'),
    ('const k="dyn";const o={[k]:1,[k+"2"]:2};console.log(o.dyn,o.dyn2,o[k]);',
     '1 2 1\n'),
    ('function f({a,b=2},[c,d=4]){return a+b+c+d;}console.log(f({a:1},[3]));',
     '10\n'),
    ('let [a,b]=[1,2];console.log(a,b);',
     '1 2\n'),
    ('console.log(Number.isInteger(5),Number.isInteger(5.5),Number.isFinite(1/0),Number.isNaN(NaN),Number(true),Number(null),String(5)+1,Boolean(""));',
     'true false false true 1 0 51 false\n'),
    ('console.log(-2,- -2,+3,!0,!!"a",-(-0),1/-0);',
     '-2 2 3 true true 0 -Infinity\n'),
    ('const a=(1,2);console.log(a);',
     '2\n'),
    ('if(0)console.log("no");else if(1)console.log("yes");else console.log("never");',
     'yes\n'),
    ('function f(){}console.log(f());console.log(undefined,null);',
     'undefined\nundefined null\n'),
    ('const x=10;function g(){return x;}{const x=20;console.log(g(),x);}',
     '10 20\n'),
    ('console.log(f());function f(){return h()+1;}function h(){return 1;}',
     '2\n'),
    ('function f(a){a=a+1;return a;}let z=1;f(z);console.log(z);',
     '1\n'),
    ('const a=[1];const b=a;b.push(2);console.log(a.length,a===b,[1]===[1]);',
     '2 true false\n'),
    ('const self=function me(n){return n?n+me(n-1):0;};console.log(self(4));',
     '10\n'),
    ('let r=0;for(let i=0,j=10;i<j;i++,j--)r+=j-i;console.log(r);',
     '30\n'),
    ('for(const c of "abc")console.log(c);',
     'a\nb\nc\n'),
    ('console.log("é".length,"é");console.log("日本");',
     '1 é\n日本\n'),
    ('const q=[1,2,3];while(q.length>0){const h=q.shift();if(h===2)q.push(9);console.log(h);}',
     '1\n2\n3\n9\n'),
    ('const m=[];for(let i=0;i<3;i++){m.push([]);for(let j=0;j<3;j++)m[i].push(i*j);}console.log(m[2][2],m.map(r=>r.join(",")).join("|"));',
     '4 0,0,0|0,1,2|0,2,4\n'),
    ('let s=0;for(let i=0;i<1000;i++){for(let j=0;j<100;j++)s+=i^j;}console.log(s);',
     '50042160\n'),
    ('console.log(1.0000000000000002,5e-324,1.7976931348623157e308,0.000001,1e-7,100,1e5,123.456);',
     '1.0000000000000002 5e-324 1.7976931348623157e+308 0.000001 1e-7 100 100000 123.456\n'),
    ('const fs=[];for(const x of [1,2]){const y=x+1;fs.push(()=>x+y);}for(let i=0;i<2;i++){const z=100;const w=200;console.log(fs[i](),z,w);}',
     '3 100 200\n5 100 200\n'),
]

# The parser accepts these texts, but they are not JavaScript.
INVALID = [
    "console.log(1 ?? 2 /* mix */ && 3);",
    "console.log(1 && 2 ?? 3);",
    "console.log(1 * * 2);",
    "console.log(0 && 1null);",
    "console.log(3a);",
    "const a = 1; console.log(a b);",
    "if (true) console.log(1) else console.log(2);",
    "let let = 1; console.log(let);",
    "console.log(-2 ** 2);",
    "console.log(1 || 2 ?? 3);",
    "return 1;",
    "break;",
    "function f(...a, b) { return b; } console.log(f(1, 2));",
    "switch (1) { default: default: console.log(1); }",
]

# Osnova refuses these valid packages. The code and the line are given.
REFUSED = [
    ("const a = [1, 2];\nfor (let i = 0; i < 3; i++) console.log(a[i]);", "A4", 2),
    ("console.log(1);\nthrow new TypeError('x');", "A3", 2),
    ("let n = 1;\nwhile (n > 0) { n++; }\nconsole.log(n);", "A4", 2),
]


def compile_to(folder, source):
    src, packet = folder / "input.js", folder / "out.osnc"
    src.write_text(source)
    return packet, subprocess.run(["target/osnovajs", src, packet], capture_output=True, text=True, env={"PATH": ""})


def check(item):
    kind, (source, *expected) = item
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        folder = Path(tmp)
        packet, made = compile_to(folder, source)
        if kind == "invalid":
            assert made.returncode and not packet.exists() and "error[" in made.stderr, source
            return
        if kind == "refused":
            code, line = expected
            errors = made.stderr
            if not made.returncode:
                errors = subprocess.run(["osnova", "check", packet], capture_output=True, text=True).stderr
            assert f"error[{code}]" in errors and f"input.js:{line}:" in errors, (source, errors)
            return
        assert not made.returncode, (source, made.stderr)
        exe = folder / "out"
        subprocess.run(["osnova", "build", "--forbid-busy", "-o", exe, packet], check=True)
        assert subprocess.check_output([exe], text=True) == expected[0], source


if __name__ == "__main__":
    cases = [("output", p) for p in PROGRAMS] + [("invalid", (s,)) for s in INVALID] + [("refused", r) for r in REFUSED]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(check, cases))
    print(f"{len(PROGRAMS)} outputs and {len(INVALID) + len(REFUSED)} refusals passed")

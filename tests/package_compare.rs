// Maintainer tool only. Compare the packages of two compilers whose
// embedded runtime differs. tests/package_compare.py runs it.
//
// A package with the runtime is the runtime image plus the body of main,
// the functions of the program and its source labels. Remove these three
// parts with the decoder and encode the rest. Only when the result equals
// the image of its own compiler byte for byte is the rest proven to be the
// runtime. The removed parts are then compared in full, with every ID
// written as the thing it names. Without the proof there is no verdict.
use osnova::core::{Span, ast::*, package};
use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::fs;

const HEAD: &[u8] = b"OSNC\x01\0\0\0DATA";
const MARKER: &str = "JS_INPUT_SOURCE";

/// A runtime library as runtime/pack.rs writes it, with an empty main.
struct Image {
    lib: Vec<u8>,
    split: usize,
    end: usize,
    /// The same program without and with Busy in the host handlers.
    plain: Vec<u8>,
    busy: Vec<u8>,
    program: Program,
    base: u32,
    files: usize,
}

fn marker() -> Expr {
    Expr { kind: ExprKind::Atom(Atom::Unit), span: Span { file: 0, line: 987654, col: 123456 } }
}

impl Image {
    fn read(path: &str) -> Result<Image, String> {
        let data = fs::read(path).map_err(|e| format!("{path}: {e}"))?;
        Self::parse(&data).map_err(|e| format!("{path}: {e}"))
    }

    // The header has a fixed list of numbers and then the patches. Its
    // length follows from the start of the library, so a new helper in
    // the list needs no change here.
    fn parse(data: &[u8]) -> Result<Image, String> {
        let mut heads = data.windows(HEAD.len()).enumerate().filter(|(_, w)| *w == HEAD).map(|x| x.0);
        let start = heads.next().ok_or("no Core library in the image")?;
        if heads.next().is_some() || start % 8 != 0 {
            return Err("the start of the library is not clear".into());
        }
        let slots: Vec<usize> = data[..start].chunks(8).map(|b| u64::from_le_bytes(b.try_into().unwrap()) as usize).collect();
        let lib = data[start..].to_vec();
        if slots.len() < 20 || slots[13] == 0 || slots[13] > slots.len() - 20 {
            return Err("unknown header".into());
        }
        let patches = slots[slots.len() - slots[13]..].to_vec();
        let (split, end) = (slots[11], slots[11].saturating_add(slots[12]));
        if split > end || end > lib.len() || patches.iter().any(|&at| lib.get(at) != Some(&0)) || patches.windows(2).any(|w| w[0] >= w[1]) {
            return Err("the header does not match the library".into());
        }
        let assemble = |lib: &[u8]| {
            let mut out = lib[..split].to_vec();
            out.extend([0, 5]);
            for n in [0u32, 987654, 123456] {
                out.extend(n.to_le_bytes());
            }
            out.extend(&lib[split..end]);
            out.extend((MARKER.len() as u64).to_le_bytes());
            out.extend(MARKER.as_bytes());
            out.extend(&lib[end..]);
            out
        };
        let plain = assemble(&lib);
        let mut changed = lib.clone();
        patches.iter().for_each(|&at| changed[at] = 1);
        let busy = assemble(&changed);
        let program = package::decode(&plain).map_err(|e| e.to_string())?;
        package::decode(&busy).map_err(|e| e.to_string())?;
        let (base, files) = (slots[9], slots[10]);
        let main = program.main.ok_or("no main")?;
        let free = program.vars.get(base..).unwrap_or_default();
        if encode(&program)? != plain
            || program.fns.len() != slots[17]
            || program.source_files.len() != files + 1
            || program.source_files[files] != MARKER
            || free.is_empty()
            || free.iter().any(|v| v != "js")
            || program.fns[main].body.span != marker().span
        {
            return Err("the header does not describe the library".into());
        }
        Ok(Image { lib, split, end, plain, busy, program, base: base as u32, files })
    }

    fn count(&self) -> usize {
        self.program.fns.len()
    }

    /// Is everything except the code of the program this image? The answer
    /// tells whether the package has the variant with Busy.
    fn proves(&self, p: &Program) -> Option<bool> {
        if p.fns.len() < self.count() || p.main != self.program.main || p.source_files.len() <= self.files {
            return None;
        }
        let mut rest = p.clone();
        rest.fns.truncate(self.count());
        rest.fns[p.main?].body = marker();
        rest.source_files.truncate(self.files);
        rest.source_files.push(MARKER.into());
        let bytes = encode(&rest).ok()?;
        if bytes == self.plain {
            Some(false)
        } else if bytes == self.busy {
            Some(true)
        } else {
            None
        }
    }
}

fn encode(p: &Program) -> Result<Vec<u8>, String> {
    package::encode(p).map_err(|e| e.to_string())
}

/// Something that the code names by its number.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
enum Ref {
    Fn(usize),
    Enum(usize),
    Effect(usize),
    Op(usize, usize),
    Interface(usize),
}

#[derive(Clone, Copy, PartialEq)]
enum View<'a> {
    /// The code of a JavaScript program next to this image.
    User(&'a Image),
    /// Declarations of the runtime itself.
    Runtime,
    /// A package without the runtime.
    Closed,
}

impl PartialEq for Image {
    fn eq(&self, other: &Self) -> bool {
        std::ptr::eq(self, other)
    }
}

/// Write a part of a program as lines. Every pattern lists all fields, so a
/// new field in Osnova stops the build of this tool until it is compared too.
/// Each line says how many parts follow it. So equal lines mean equal code.
struct Canon<'a> {
    p: &'a Program,
    view: View<'a>,
    /// Number the variables by their first use instead of their ID.
    renumber: bool,
    places: bool,
    vars: HashMap<u32, usize>,
    fields: HashMap<u32, String>,
    used: BTreeSet<Ref>,
    unclear: BTreeSet<String>,
    out: Vec<String>,
}

fn list(items: impl IntoIterator<Item = String>) -> String {
    format!("[{}]", items.into_iter().collect::<Vec<_>>().join(", "))
}

fn option(item: Option<String>) -> String {
    item.map_or("none".into(), |s| format!("some({s})"))
}

impl<'a> Canon<'a> {
    fn new(p: &'a Program, view: View<'a>) -> Self {
        let mut fields = HashMap::new();
        for d in &p.enums {
            for f in &d.fields {
                fields.insert(f.0, format!("{:?}.{:?}", d.name, p.vars[f.0 as usize]));
            }
        }
        Canon { p, view, renumber: false, places: true, vars: HashMap::new(), fields, used: BTreeSet::new(), unclear: BTreeSet::new(), out: vec![] }
    }

    fn line(&mut self, depth: usize, text: String) {
        self.out.push(format!("{}{text}", "  ".repeat(depth)));
    }

    /// Outside a closed package a number can move, so only a name that
    /// occurs once identifies the declaration.
    fn named(&mut self, what: &str, id: usize, names: &[&str]) -> String {
        let Some(name) = names.get(id) else {
            self.unclear.insert(format!("{what} {id} does not exist"));
            return format!("{what} ?{id}");
        };
        if self.view == View::Closed {
            return format!("{what} #{id} {name:?}");
        }
        if names.iter().filter(|n| *n == name).count() != 1 {
            self.unclear.insert(format!("the runtime has more than one {what} {name:?}"));
        }
        format!("{what} {name:?}")
    }

    fn function(&mut self, id: FnId) -> String {
        if let View::User(image) = self.view && id >= image.count() {
            return format!("program function {} {:?}", id - image.count(), self.p.fns.get(id).map(|f| &f.name));
        }
        self.used.insert(Ref::Fn(id));
        let count = if let View::User(image) = self.view { image.count() } else { self.p.fns.len() };
        let names: Vec<_> = self.p.fns[..count].iter().map(|f| f.name.as_str()).collect();
        self.named("function", id, &names)
    }

    fn enumeration(&mut self, id: EnumId) -> String {
        self.used.insert(Ref::Enum(id));
        let names: Vec<_> = self.p.enums.iter().map(|d| d.name.as_str()).collect();
        self.named("type", id, &names)
    }

    fn effect(&mut self, id: EffectId) -> String {
        if id == EVERY {
            return "every effect".into();
        }
        self.used.insert(Ref::Effect(id));
        let names: Vec<_> = self.p.effects.iter().map(|d| d.name.as_str()).collect();
        self.named("effect", id, &names)
    }

    fn operation(&mut self, effect: EffectId, op: usize) -> String {
        self.used.insert(Ref::Op(effect, op));
        let name = self.p.effects[effect].ops[op].name.clone();
        // Two operations with one name would hide a change of the number.
        if self.p.effects[effect].ops.iter().filter(|o| o.name == name).count() != 1 {
            self.unclear.insert(format!("more than one operation {name:?}"));
        }
        format!("{} operation {name:?}", self.effect(effect))
    }

    fn interface(&mut self, id: InterfaceId) -> String {
        self.used.insert(Ref::Interface(id.0));
        let names: Vec<_> = self.p.interfaces.iter().map(|d| d.name.as_str()).collect();
        self.named("interface", id.0, &names)
    }

    fn var(&mut self, x: VarId) -> String {
        let name = self.p.vars.get(x.0 as usize).cloned().unwrap_or_default();
        if let Some(field) = self.fields.get(&x.0) {
            return format!("field {field}");
        }
        let first = match self.view {
            View::User(image) if x.0 < image.base => {
                self.unclear.insert(format!("the program uses variable {} {name:?} of the runtime", x.0));
                return format!("runtime variable {} {name:?}", x.0);
            }
            View::User(image) => image.base,
            View::Runtime | View::Closed => 0,
        };
        let number = if self.renumber {
            let next = self.vars.len();
            *self.vars.entry(x.0).or_insert(next)
        } else {
            (x.0 - first) as usize
        };
        format!("v{number}:{name:?}")
    }

    fn var_list(&mut self, xs: &[VarId]) -> String {
        list(xs.iter().map(|x| self.var(*x)).collect::<Vec<_>>())
    }

    fn place(&mut self, s: Span) -> String {
        if !self.places {
            return String::new();
        }
        let Span { file, line, col } = s;
        let files = &self.p.source_files;
        let label = files.get(file as usize);
        let file = match self.view {
            View::User(image) if file as usize >= image.files => format!("source {}", file as usize - image.files),
            View::Closed => format!("source {file}"),
            _ => {
                if files.iter().filter(|f| Some(*f) == label).count() != 1 {
                    self.unclear.insert(format!("source file {label:?} of the runtime is not unique"));
                }
                format!("runtime source {label:?}")
            }
        };
        format!(" @ {file}:{line}:{col}")
    }

    fn integer(&mut self, i: &Int) -> String {
        let Int { bits, signed } = i;
        format!("{}{bits}", if *signed { 'i' } else { 'u' })
    }

    fn float(&mut self, f: &Float) -> &'static str {
        match f {
            Float::F32 => "f32",
            Float::F64 => "f64",
        }
    }

    fn region(&mut self, r: &Region) -> String {
        match r {
            Region::Local(x) => format!("local {}", self.var(*x)),
            Region::Static => "static".into(),
            Region::Bound(i) => format!("bound {i}"),
            Region::Param(i) => format!("parameter {i}"),
        }
    }

    fn ty(&mut self, t: &Type) -> String {
        match t {
            Type::CAddr(r, unique, t) => format!("CAddr({}, {unique}, {})", self.region(r), self.ty(t)),
            Type::CPtr => "CPtr".into(),
            Type::CFn(params, result) => format!("CFn({}, {})", self.types(params), self.ty(result)),
            Type::Unit => "unit".into(),
            Type::Bool => "bool".into(),
            Type::Int(i) => self.integer(i),
            Type::Float(f) => self.float(f).into(),
            Type::Wide => "u8x16".into(),
            Type::Mask => "boolx16".into(),
            Type::Region(r) => format!("Region({})", self.region(r)),
            Type::Mem(m, r, t) => {
                let m = match m {
                    Mem::Cell => "Cell",
                    Mem::Slot => "Slot",
                    Mem::Array => "Array",
                    Mem::Ref => "Ref",
                    Mem::Mut => "Mut",
                };
                format!("{m}({}, {})", self.region(r), self.ty(t))
            }
            Type::Enum(id, args) => format!("{}{}", self.enumeration(*id), self.args(args)),
            Type::Cont(times, params, result, row) => {
                let times = self.times(*times);
                format!("Cont({times}, {}, {}, {})", self.types(params), self.ty(result), self.row(row))
            }
            Type::Answer => "Answer".into(),
            Type::Pack(t) => format!("Pack({})", self.ty(t)),
            Type::Var(i) => format!("type parameter {i}"),
        }
    }

    fn times(&mut self, t: Times) -> &'static str {
        match t {
            Times::Once => "once",
            Times::Many => "many",
        }
    }

    fn types(&mut self, ts: &[Type]) -> String {
        list(ts.iter().map(|t| self.ty(t)).collect::<Vec<_>>())
    }

    fn args(&mut self, args: &[Arg]) -> String {
        list(args.iter().map(|a| match a {
            Arg::Ty(t) => format!("type {}", self.ty(t)),
            Arg::Region(r) => format!("region {}", self.region(r)),
            Arg::Row(r) => format!("row {}", self.row(r)),
        }).collect::<Vec<_>>())
    }

    fn row(&mut self, r: &Row) -> String {
        let Row { inferred, labels, relevant, vars, cleanup, div, grow, busy, floor, send, stays, spot } = r;
        // The tables are sorted by number, so sort the names again.
        let sorted = |mut items: Vec<String>| {
            items.sort();
            list(items)
        };
        let inferred = sorted(inferred.iter().map(|(i, id)| format!("{i} {}", self.interface(*id))).collect());
        let labels = sorted(labels.iter().map(|(e, args)| format!("{}{}", self.effect(*e), self.args(args))).collect());
        let relevant = sorted(relevant.iter().map(|e| self.effect(*e)).collect());
        let floor = sorted(floor.iter().map(|r| self.region(r)).collect());
        // Debug and == of Spot hide its number.
        let Spot(spot) = spot;
        format!("{{inferred {inferred}, labels {labels}, relevant {relevant}, vars {vars:?}, cleanup {cleanup:?}, div {div}, grow {grow}, busy {busy}, floor {floor}, send {send}, stays {stays}, spot {spot}}}")
    }

    fn bound(&mut self, b: &KindBound) -> String {
        let KindBound { req: Kind(req), forbid: Kind(forbid) } = b;
        format!("requires {req} forbids {forbid}")
    }

    fn params(&mut self, ps: &[Param]) -> String {
        list(ps.iter().map(|Param { name, sort }| {
            let sort = match sort {
                Sort::Type(b) => format!("type {}", self.bound(b)),
                Sort::Region => "region".into(),
                Sort::Row(lacks) => {
                    let mut all: Vec<_> = lacks.iter().map(|(e, args)| format!("{}{}", self.effect(*e), self.args(args))).collect();
                    all.sort();
                    format!("row without {}", list(all))
                }
            };
            format!("{name:?} {sort}")
        }).collect::<Vec<_>>())
    }

    fn node(&mut self, n: Node) -> String {
        match n {
            Node::Zero => "0".into(),
            Node::Var(x) => self.var(x),
            Node::Len(x) => format!("len {}", self.var(x)),
            Node::Part(x, f) => format!("part {} {}", self.var(x), self.var(f)),
            Node::PartLen(x, f) => format!("part len {} {}", self.var(x), self.var(f)),
        }
    }

    fn conds(&mut self, cs: &[Cond]) -> String {
        list(cs.iter().map(|Cond { a, b, rel }| {
            let rel = match rel {
                Rel::Most(c) => format!("<= {c}"),
                Rel::Every(m, r) => format!("% {m} == {r}"),
            };
            format!("{} - {} {rel}", self.node(*a), self.node(*b))
        }).collect::<Vec<_>>())
    }

    fn atom(&mut self, a: &Atom) -> String {
        match a {
            Atom::Var(x) => self.var(*x),
            Atom::Int(n, t) => format!("{n}{}", self.integer(t)),
            Atom::Number(n, i) => format!("number {n} #{i}"),
            Atom::Float(bits, f) => {
                let value = match f {
                    Float::F32 => f32::from_bits(*bits as u32) as f64,
                    Float::F64 => f64::from_bits(*bits),
                };
                format!("{} {bits:#x} ({value:?})", self.float(f))
            }
            Atom::Bool(b) => format!("{b}"),
            Atom::Null => "null".into(),
            Atom::Unit => "()".into(),
        }
    }

    fn atoms(&mut self, xs: &[Atom]) -> String {
        list(xs.iter().map(|a| self.atom(a)).collect::<Vec<_>>())
    }

    fn part(&mut self, p: &Part) -> String {
        match p {
            Part::Named(name, from) => format!("named {name:?} {from:?}"),
            Part::At(id, field) => {
                let names = self.p.enums.get(*id).map(|d| d.fields.clone()).unwrap_or_default();
                let name = names.get(*field).map(|x| self.var(*x));
                format!("{} field {field} {name:?}", self.enumeration(*id))
            }
        }
    }

    fn ctor(&mut self, id: EnumId, ctor: usize) -> String {
        let name = self.p.enums[id].ctors[ctor].0.clone();
        format!("{} constructor {ctor} {name:?}", self.enumeration(id))
    }

    fn expr(&mut self, mut e: &Expr, d: usize) {
        loop {
            let Expr { kind, span } = e;
            let at = self.place(*span);
            if let ExprKind::Let(x, value, rest) = kind {
                let x = self.var(*x);
                self.line(d, format!("let {x}{at}"));
                self.expr(value, d + 1);
                e = rest;
                continue;
            }
            let mut below: Vec<&Expr> = vec![];
            let text = match kind {
                ExprKind::Let(..) => unreachable!(),
                ExprKind::Atom(a) => self.atom(a),
                ExprKind::If(a, yes, no) => {
                    below.extend([&**yes, &**no]);
                    format!("if {}", self.atom(a))
                }
                ExprKind::Prim(op, a, b) => {
                    let op = match op {
                        PrimOp::Add => "add",
                        PrimOp::Sub => "sub",
                        PrimOp::Mul => "mul",
                        PrimOp::Div => "div",
                        PrimOp::Rem => "rem",
                        PrimOp::And => "and",
                        PrimOp::Or => "or",
                        PrimOp::Xor => "xor",
                        PrimOp::Shl => "shl",
                        PrimOp::Shr => "shr",
                        PrimOp::Neg => "neg",
                        PrimOp::AddWrap => "add wrap",
                        PrimOp::SubWrap => "sub wrap",
                        PrimOp::MulWrap => "mul wrap",
                        PrimOp::Eq => "eq",
                        PrimOp::Lt => "lt",
                        PrimOp::Le => "le",
                        PrimOp::Sample { binding, channel } => &format!("sample {binding} {channel}"),
                    };
                    format!("{op} {} {}", self.atom(a), self.atom(b))
                }
                ExprKind::Convert(a, t, wrap) => format!("convert {} {} wrap {wrap}", self.atom(a), self.integer(t)),
                ExprKind::Float(op, a) => {
                    let op = match op {
                        FloatOp::Round(f) => format!("round {}", self.float(f)),
                        FloatOp::Sqrt => "sqrt".into(),
                        FloatOp::Bits => "bits".into(),
                        FloatOp::FromBits(f) => format!("from bits {}", self.float(f)),
                    };
                    format!("float {op} {}", self.atom(a))
                }
                ExprKind::Wide(a) => format!("wide {}", self.atom(a)),
                ExprKind::CAddr(a) => format!("c address {}", self.atom(a)),
                ExprKind::Callback(f) => format!("callback {}", self.function(*f)),
                ExprKind::CSize(id) => format!("c size {}", self.enumeration(*id)),
                ExprKind::First(a) => format!("first {}", self.atom(a)),
                ExprKind::Text(bytes) => format!("text {} \"{}\"", bytes.len(), bytes.escape_ascii()),
                ExprKind::Region(x, out, body) => {
                    below.push(body);
                    format!("region {} leaves {out}", self.var(*x))
                }
                ExprKind::Adopt(a, b) => format!("adopt {} {}", self.atom(a), self.atom(b)),
                ExprKind::Freeze(a, b) => format!("freeze {} {}", self.atom(a), self.atom(b)),
                ExprKind::New(a, b) => format!("new {} {}", self.atom(a), self.atom(b)),
                ExprKind::Array(a, b, c) => format!("array {} {} {}", self.atom(a), self.atom(b), self.atom(c)),
                ExprKind::Len(x) => format!("len {}", self.var(*x)),
                ExprKind::Field(x, part) => format!("field {} {}", self.var(*x), self.part(part)),
                ExprKind::Index(x, a) => format!("index {} {}", self.var(*x), self.atom(a)),
                ExprKind::SetIndex(x, a, b) => format!("set index {} {} {}", self.var(*x), self.atom(a), self.atom(b)),
                ExprKind::SwapIndex(x, a, b) => format!("swap index {} {} {}", self.var(*x), self.atom(a), self.atom(b)),
                ExprKind::Slice(a, b, c) => format!("slice {} {} {}", self.atom(a), self.atom(b), self.atom(c)),
                ExprKind::SetSlice(x, a, b, c) => format!("set slice {} {} {} {}", self.var(*x), self.atom(a), self.atom(b), self.atom(c)),
                ExprKind::Borrow(x, unique, y, body) => {
                    below.push(body);
                    format!("borrow {} unique {unique} as {}", self.var(*x), self.var(*y))
                }
                ExprKind::Get(x) => format!("get {}", self.var(*x)),
                ExprKind::Set(x, a) => format!("set {} {}", self.var(*x), self.atom(a)),
                ExprKind::Fill(x, a) => format!("fill {} {}", self.var(*x), self.atom(a)),
                ExprKind::Take(x) => format!("take {}", self.var(*x)),
                ExprKind::Put(a, b) => format!("put {} {}", self.atom(a), self.atom(b)),
                ExprKind::Host(call, xs) => format!("host {:?} {}", call.name(), self.atoms(xs)),
                ExprKind::Ctor(id, i, args, xs) => format!("{}{} {}", self.ctor(*id, *i), self.args(args), self.atoms(xs)),
                ExprKind::Match(a, arms) => {
                    let a = self.atom(a);
                    self.line(d, format!("match {a} arms {}{at}", arms.len()));
                    for Arm { enum_id, ctor, vars, body, span } in arms {
                        let text = format!("arm {} {}{}", self.ctor(*enum_id, *ctor), self.var_list(vars), self.place(*span));
                        self.line(d + 1, text);
                        self.expr(body, d + 2);
                    }
                    return;
                }
                ExprKind::Call(f, args, xs) => format!("call {} {} {}", self.function(*f), self.args(args), self.atoms(xs)),
                ExprKind::Method(id, args, i, xs) => format!("method {i} {} {} {}", self.interface(*id), self.args(args), self.atoms(xs)),
                ExprKind::Perform(id, args, op, xs) => format!("perform {} {} {}", self.operation(*id, *op), self.args(args), self.atoms(xs)),
                ExprKind::Handle(h) => {
                    self.handler(h, d, at);
                    return;
                }
                ExprKind::Resume(a, xs) => format!("resume {} {}", self.atom(a), self.atoms(xs)),
                ExprKind::Abort(a) => format!("abort {}", self.atom(a)),
                ExprKind::Suspend(s) => {
                    let Suspend { times, region, params, ty, hint, captures, body, cleanup } = &**s;
                    below.push(body);
                    below.extend(cleanup);
                    let region = option(region.as_ref().map(|a| self.atom(a)));
                    let params = list(params.iter().map(|(x, t)| format!("{} {}", self.var(*x), option(t.as_ref().map(|t| self.ty(t))))).collect::<Vec<_>>());
                    let ty = option(ty.as_ref().map(|(t, r)| format!("{} {}", self.ty(t), self.row(r))));
                    let hint = option(hint.as_ref().map(|t| self.ty(t)));
                    format!("suspend {} region {region} {params} type {ty} hint {hint} captures {}", self.times(*times), self.var_list(captures))
                }
                ExprKind::Guard(xs, a, b) => {
                    below.extend([&**a, &**b]);
                    format!("guard {}", self.var_list(xs))
                }
                ExprKind::Drop(a) => format!("drop {}", self.atom(a)),
                ExprKind::For(l) => {
                    let Loop { i, from, to, state, start, next, holds, open, drain, body } = &**l;
                    below.push(body);
                    let drain = option(drain.map(|(a, b)| format!("{} {}", self.var(a), self.var(b))));
                    format!("for {} from {} to {} state {} start {} next {} holds {} open {open} drain {drain}",
                        self.var(*i), self.atom(from), self.atom(to), self.var(*state), self.atom(start), self.var(*next), self.conds(holds))
                }
            };
            self.line(d, format!("{text} parts {}{at}", below.len()));
            for e in below {
                self.expr(e, d + 1);
            }
            return;
        }
    }

    fn handler(&mut self, h: &Handler, d: usize, at: String) {
        let Handler { effect, args, result, row, state, ret, clauses, abort, body } = h;
        let text = format!("handle {}{} result {} row {} state {} return {} clauses {} abort {}{at}",
            self.effect(*effect), self.args(args), self.ty(result), self.row(row),
            option(state.as_ref().map(|(t, a)| format!("{} {}", self.ty(t), self.atom(a)))), ret.is_some(), clauses.len(), abort.is_some());
        self.line(d, text);
        if let Some((x, y, e)) = ret {
            let text = format!("return {} {}", self.var(*x), option(y.map(|y| self.var(y))));
            self.line(d + 1, text);
            self.expr(e, d + 2);
        }
        for Clause { op, args, k, state, body, span } in clauses {
            let text = format!("clause {} {} {} {}{}", self.operation(*effect, *op), self.var_list(args), self.var(*k), option(state.map(|x| self.var(x))), self.place(*span));
            self.line(d + 1, text);
            self.expr(body, d + 2);
        }
        if let Some((x, e)) = abort {
            let text = format!("abort {}", self.var(*x));
            self.line(d + 1, text);
            self.expr(e, d + 2);
        }
        self.expr(body, d + 1);
    }

    fn signature(&mut self, f: &FnDecl) {
        let FnDecl { bounds, name: _, generics, params, result, row, requires, ensures, result_var, decreases, body: _, span: _ } = f;
        let bounds = list(bounds.iter().map(|(i, id)| format!("{i} {}", self.interface(*id))).collect::<Vec<_>>());
        let decreases = option(decreases.map(|m| match m {
            Measure::Param(i) => format!("parameter {i}"),
            Measure::Gap(a, b) => format!("{} - {}", self.node(a), self.node(b)),
        }));
        let params = list(params.iter().map(|(x, t)| format!("{} {}", self.var(*x), self.ty(t))).collect::<Vec<_>>());
        for text in [
            format!("generics {} bounds {bounds}", self.params(generics)),
            format!("parameters {params}"),
            format!("result {} {}", self.ty(result), option(result_var.map(|x| self.var(x)))),
            format!("row {}", self.row(row)),
            format!("requires {} ensures {} decreases {decreases}", self.conds(requires), self.conds(ensures)),
        ] {
            self.line(1, text);
        }
    }

    fn declaration(&mut self, f: &FnDecl) {
        let text = format!("function {:?}{}", f.name, self.place(f.span));
        self.line(0, text);
        self.signature(f);
        self.expr(&f.body, 1);
    }

    fn op(&mut self, o: &OpDecl) {
        let OpDecl { name, regions, params, names, result, result_var, requires, ensures } = o;
        let text = format!("operation {name:?} {} {} {} {} {} requires {} ensures {}", self.params(regions), self.types(params), self.var_list(names),
            self.ty(result), option(result_var.map(|x| self.var(x))), self.conds(requires), self.conds(ensures));
        self.line(0, text);
    }

    /// What code can rely on when it names a declaration of the runtime.
    fn contract(&mut self, r: Ref) {
        match r {
            Ref::Fn(i) => self.signature(&self.p.fns[i]),
            Ref::Op(e, i) => self.op(&self.p.effects[e].ops[i]),
            Ref::Effect(i) => {
                let EffectDecl { name: _, params, always, ops: _, span: _ } = &self.p.effects[i];
                let text = format!("always {always} {}", self.params(params));
                self.line(0, text);
            }
            Ref::Enum(i) => {
                let EnumDecl { repr_c, name: _, params, bound, ctors, fields, requires, span: _ } = &self.p.enums[i];
                let ctors = list(ctors.iter().map(|(n, ts)| format!("{n:?} {}", self.types(ts))).collect::<Vec<_>>());
                let text = format!("repr_c {repr_c} {} {} {ctors} {} {}", self.params(params), self.bound(bound), self.var_list(fields), self.conds(requires));
                self.line(0, text);
            }
            Ref::Interface(i) => {
                // No runtime uses one yet. Compare the numbers too.
                let text = format!("{:?}", self.p.interfaces[i]);
                self.line(0, text);
            }
        }
    }
}

fn label(p: &Program, r: Ref) -> String {
    match r {
        Ref::Fn(i) => format!("function {:?}", p.fns[i].name),
        Ref::Enum(i) => format!("type {:?}", p.enums[i].name),
        Ref::Effect(i) => format!("effect {:?}", p.effects[i].name),
        Ref::Op(e, i) => format!("operation {:?} {:?}", p.effects[e].name, p.effects[e].ops[i].name),
        Ref::Interface(i) => format!("interface {:?}", p.interfaces[i].name),
    }
}

/// The contracts of these declarations and of all that they name.
fn contracts(p: &Program, roots: &BTreeSet<Ref>, unclear: &mut BTreeSet<String>) -> BTreeMap<String, String> {
    let mut out = BTreeMap::new();
    let mut seen = roots.clone();
    let mut todo: Vec<_> = roots.iter().copied().collect();
    while let Some(r) = todo.pop() {
        let mut c = Canon::new(p, View::Runtime);
        (c.renumber, c.places) = (true, false);
        c.contract(r);
        todo.extend(c.used.iter().filter(|r| seen.insert(**r)));
        unclear.append(&mut c.unclear);
        out.insert(label(p, r), c.out.join("\n"));
    }
    out
}

/// The part of a package that came from the JavaScript program.
struct Code {
    lines: Vec<String>,
    used: BTreeSet<Ref>,
    unclear: BTreeSet<String>,
}

fn user_code(p: &Program, image: &Image, busy: bool, renumber: bool) -> Code {
    let mut c = Canon::new(p, View::User(image));
    c.renumber = renumber;
    c.line(0, format!("busy {busy}"));
    c.line(0, format!("sources {:?}", &p.source_files[image.files..]));
    c.line(0, format!("functions {}", p.fns.len() - image.count()));
    for f in &p.fns[image.count()..] {
        c.declaration(f);
    }
    let main = p.main.unwrap();
    c.used.insert(Ref::Fn(main));
    c.line(0, "body of main".into());
    c.expr(&p.fns[main].body, 1);
    Code { lines: c.out, used: c.used, unclear: c.unclear }
}

/// The code of a package without the runtime, to show a difference.
fn closed_code(p: &Program) -> Vec<String> {
    let mut c = Canon::new(p, View::Closed);
    c.line(0, format!("functions {}", p.fns.len()));
    for f in &p.fns {
        c.declaration(f);
    }
    c.out
}

enum Package {
    Runtime(Program, bool),
    Closed(Program),
}

fn classify(path: &str, bytes: &[u8], image: &Image) -> Result<Package, String> {
    let p = package::decode(bytes).map_err(|e| format!("{path}: {e}"))?;
    if encode(&p)? != bytes {
        return Err(format!("{path}: the decoder does not keep all bytes"));
    }
    if let Some(busy) = image.proves(&p) {
        return Ok(Package::Runtime(p, busy));
    }
    // Every function of the runtime except main has a name of its own.
    let main = image.program.main;
    let own: BTreeSet<_> = image.program.fns.iter().enumerate().filter(|(i, _)| Some(*i) != main).map(|(_, f)| f.name.as_str()).collect();
    match p.fns.iter().filter(|f| own.contains(f.name.as_str()) && f.name.starts_with("js_")).count() {
        0 => Ok(Package::Closed(p)),
        n => Err(format!("{path}: {n} functions have names of the runtime, but the rest of the package is not the runtime image of its compiler")),
    }
}

#[derive(Default)]
struct Verdict {
    name: &'static str,
    kind: &'static str,
    notes: Vec<String>,
    lines: usize,
    functions: usize,
    helpers: BTreeSet<String>,
}

fn first_difference(a: &[String], b: &[String]) -> Vec<String> {
    let at = a.iter().zip(b).position(|(x, y)| x != y).unwrap_or(a.len().min(b.len()));
    let count = a.iter().zip(b).filter(|(x, y)| x != y).count() + a.len().abs_diff(b.len());
    let show = |s: Option<&String>| s.map_or("end of the code".into(), |s| s.trim().to_string());
    vec![format!("code line {} of {} and {}, {count} lines differ", at + 1, a.len(), b.len()), format!("old: {}", show(a.get(at))), format!("new: {}", show(b.get(at)))]
}

fn compare(old: (&str, &Image), new: (&str, &Image)) -> Verdict {
    let unclear = |kind, notes| Verdict { name: "unclear", kind, notes, ..Verdict::default() };
    let read = |(path, image): (&str, &Image)| {
        let bytes = fs::read(path).map_err(|e| format!("{path}: {e}"))?;
        let p = classify(path, &bytes, image)?;
        Ok::<_, String>((bytes, p))
    };
    let ((a, p), (b, q)) = match (read(old), read(new)) {
        (Ok(a), Ok(b)) => (a, b),
        (a, b) => return unclear("unknown", a.err().into_iter().chain(b.err()).collect()),
    };
    match (p, q) {
        (Package::Runtime(p, x), Package::Runtime(q, y)) => {
            let (c, d) = (user_code(&p, old.1, x, false), user_code(&q, new.1, y, false));
            // The code around main runs in every program.
            let always = [q.main, q.around, q.start].into_iter().flatten();
            let helpers = d.used.iter().filter_map(|r| if let Ref::Fn(i) = r { Some(*i) } else { None }).chain(always).map(|i| q.fns[i].name.clone()).collect();
            let mut v = Verdict { name: "same", kind: "runtime", notes: vec![], lines: d.lines.len(), functions: q.fns.len() - new.1.count(), helpers };
            if c.lines != d.lines {
                let (e, f) = (user_code(&p, old.1, x, true), user_code(&q, new.1, y, true));
                if e.lines != f.lines {
                    v.name = "different";
                    v.notes = first_difference(&c.lines, &d.lines);
                    return v;
                }
                v.name = "renumbered";
            }
            // Equal code can still mean something else, if a declaration
            // that it names has another contract in the new runtime.
            let mut doubts: BTreeSet<_> = c.unclear.union(&d.unclear).cloned().collect();
            let (s, t) = (contracts(&p, &c.used, &mut doubts), contracts(&q, &d.used, &mut doubts));
            for name in s.keys().chain(t.keys()).collect::<BTreeSet<_>>() {
                if s.get(name) != t.get(name) {
                    doubts.insert(format!("the program uses {name}, and its contract in the runtime changed"));
                }
            }
            if !doubts.is_empty() {
                v.name = "unclear";
                v.notes = doubts.into_iter().collect();
            } else if a == b {
                v.name = "identical";
            }
            v
        }
        (Package::Closed(p), Package::Closed(q)) => {
            let mut v = Verdict { name: "identical", kind: "closed", functions: q.fns.len(), ..Verdict::default() };
            if a == b {
                return v;
            }
            // No runtime moves an ID here. So any other byte is a difference.
            v.name = "different";
            let (c, d) = (closed_code(&p), closed_code(&q));
            v.lines = d.len();
            v.notes = if c == d { vec!["only the tables outside the code differ".into()] } else { first_difference(&c, &d) };
            v
        }
        (p, _) => {
            let (x, y) = if matches!(p, Package::Runtime(..)) { ("with", "without") } else { ("without", "with") };
            Verdict { name: "different", kind: "mixed", notes: vec![format!("the old package is {x} the runtime and the new one is {y} it")], ..Verdict::default() }
        }
    }
}

/// The functions of a runtime by name: signature and body, and what they call.
fn runtime_functions(p: &Program, places: bool) -> BTreeMap<String, Vec<(String, BTreeSet<String>)>> {
    let mut out = BTreeMap::<_, Vec<_>>::new();
    for (i, f) in p.fns.iter().enumerate() {
        let mut c = Canon::new(p, View::Runtime);
        (c.renumber, c.places) = (true, places);
        if Some(i) == p.main {
            c.signature(f);
        } else {
            c.declaration(f);
        }
        let calls = c.used.iter().filter_map(|r| if let Ref::Fn(i) = r { Some(p.fns[*i].name.clone()) } else { None }).collect();
        out.entry(f.name.clone()).or_default().push((c.out.join("\n"), calls));
    }
    out
}

/// The runtime change itself. It does not take part in the verdicts.
fn runtime_change(old: &Image, new: &Image) -> BTreeSet<String> {
    let (a, b) = (runtime_functions(&old.program, false), runtime_functions(&new.program, false));
    let (c, d) = (runtime_functions(&old.program, true), runtime_functions(&new.program, true));
    let mut touched = BTreeSet::new();
    let mut moved = 0;
    for name in a.keys().chain(b.keys()).collect::<BTreeSet<_>>() {
        let what = match (a.get(name), b.get(name)) {
            (Some(_), None) => "removed",
            (None, Some(_)) => "added",
            (x, y) if x != y => "changed",
            _ => {
                moved += usize::from(c.get(name) != d.get(name));
                continue;
            }
        };
        println!("runtime\t{what}\t{name:?}");
        touched.insert(name.clone());
    }
    println!("runtime\tmoved\t{moved}");
    for (what, x, y) in [("types", table(&old.program, Ref::Enum, old.program.enums.len()), table(&new.program, Ref::Enum, new.program.enums.len())),
        ("effects", table(&old.program, Ref::Effect, old.program.effects.len()), table(&new.program, Ref::Effect, new.program.effects.len()))] {
        println!("runtime\t{what}\t{}", if x == y { "same" } else { "different" });
    }
    // A caller of a changed function can behave in another way.
    loop {
        let more: Vec<_> = b.iter().filter(|(n, fs)| !touched.contains(*n) && fs.iter().any(|(_, calls)| !calls.is_disjoint(&touched))).map(|(n, _)| n.clone()).collect();
        if more.is_empty() {
            break;
        }
        touched.extend(more);
    }
    touched
}

fn table(p: &Program, make: impl Fn(usize) -> Ref, count: usize) -> Vec<String> {
    (0..count).map(|i| {
        let mut c = Canon::new(p, View::Runtime);
        (c.renumber, c.places) = (true, false);
        c.contract(make(i));
        if let Ref::Effect(e) = make(i) {
            (0..p.effects[e].ops.len()).for_each(|o| c.contract(Ref::Op(e, o)));
        }
        format!("{} {}", label(p, make(i)), c.out.join("\n"))
    }).collect()
}

// The rest makes wrong packages for tests/package_compare_check.py.

fn visit_mut(e: &mut Expr, f: &mut dyn FnMut(&mut Expr) -> bool) -> bool {
    if f(e) {
        return true;
    }
    match &mut e.kind {
        ExprKind::Let(_, a, b) | ExprKind::If(_, a, b) | ExprKind::Guard(_, a, b) => visit_mut(a, f) || visit_mut(b, f),
        ExprKind::Region(_, _, a) | ExprKind::Borrow(_, _, _, a) => visit_mut(a, f),
        ExprKind::For(l) => visit_mut(&mut l.body, f),
        ExprKind::Match(_, arms) => arms.iter_mut().any(|a| visit_mut(&mut a.body, f)),
        _ => false,
    }
}

fn shape(p: &Program, i: FnId) -> Vec<String> {
    let mut c = Canon::new(p, View::Runtime);
    (c.renumber, c.places) = (true, false);
    let f = &p.fns[i];
    let types: Vec<_> = f.params.iter().map(|x| x.1.clone()).collect();
    vec![c.params(&f.generics), c.types(&types), c.ty(&f.result), c.row(&f.row)]
}

/// Another parameter type of a helper, with the same size of the library.
fn change_contract(p: &mut Program) {
    let f = p.fns.iter_mut().find(|f| f.name == "js_print_number").unwrap();
    assert_eq!(f.params[0].1, Type::Float(Float::F64));
    f.params[0].1 = Type::Float(Float::F32);
}

fn contract(from: &str, to: &str) -> Result<(), String> {
    let image = Image::read(from)?;
    let mut p = image.program.clone();
    change_contract(&mut p);
    let changed = encode(&p)?;
    let at: Vec<_> = (0..changed.len()).filter(|&i| changed[i] != image.plain[i]).collect();
    let mut data = fs::read(from).map_err(|e| e.to_string())?;
    let start = data.len() - image.lib.len();
    for i in at {
        // The body of the empty main has 14 bytes.
        data[start + if i < image.split { i } else { i - 14 }] = changed[i];
    }
    Image::parse(&data)?;
    fs::write(to, data).map_err(|e| e.to_string())
}

fn mutate(kind: &str, image: &Image, p: &mut Program) -> Result<(), String> {
    let count = image.count();
    let main = p.main.unwrap();
    let whole = p.clone();
    let twin = |f: FnId, from: usize, to: usize| (from..to).find(|&g| g != f && g != main && shape(&whole, g) == shape(&whole, f));
    let mut change: Box<dyn FnMut(&mut Expr) -> bool> = match kind {
        // The smallest change of a number: one unit in the last place.
        "constant" => Box::new(|e| if let ExprKind::Atom(Atom::Float(bits, _)) = &mut e.kind { *bits ^= 1; true } else { false }),
        "integer" => Box::new(|e| if let ExprKind::Call(_, _, xs) = &mut e.kind && let Some(Atom::Int(n, _)) = xs.iter_mut().find(|a| matches!(a, Atom::Int(..))) { *n ^= 1; true } else { false }),
        "text" => Box::new(|e| if let ExprKind::Text(bytes) = &mut e.kind && let Some(b) = bytes.first_mut() { *b ^= 1; true } else { false }),
        "type" => Box::new(|e| if let ExprKind::Call(_, _, xs) = &mut e.kind && let Some(Atom::Int(_, t)) = xs.iter_mut().find(|a| matches!(a, Atom::Int(..))) { t.signed = !t.signed; true } else { false }),
        "operands" => Box::new(|e| if let ExprKind::Prim(_, a, b) = &mut e.kind && a != b { std::mem::swap(a, b); true } else { false }),
        "operator" => Box::new(|e| if let ExprKind::Prim(op @ (PrimOp::Add | PrimOp::Mul | PrimOp::Div), ..) = &mut e.kind { *op = PrimOp::Sub; true } else { false }),
        "call" => Box::new(|e| if let ExprKind::Call(f, ..) = &mut e.kind && *f < count && let Some(g) = twin(*f, 0, count) { eprintln!("{:?} becomes {:?}", whole.fns[*f].name, whole.fns[g].name); *f = g; true } else { false }),
        "program-call" => Box::new(|e| if let ExprKind::Call(f, ..) = &mut e.kind && *f >= count && let Some(g) = twin(*f, count, whole.fns.len()) { eprintln!("{:?} becomes {:?}", whole.fns[*f].name, whole.fns[g].name); *f = g; true } else { false }),
        "place" => Box::new(|e| { e.span.col += 1; true }),
        "label" => { p.source_files.last_mut().unwrap().push('x'); Box::new(|_| true) }
        "signature" => { p.fns.get_mut(count).ok_or("no function of the program")?.params[0].1 = Type::Bool; Box::new(|_| true) }
        "function" => { let f = p.fns.last().unwrap().clone(); p.fns.push(f); Box::new(|_| true) }
        "busy" => {
            let busy = package::decode(&image.busy).map_err(|e| e.to_string())?;
            for (i, mut f) in busy.fns.into_iter().enumerate() {
                if i == main { f.body = p.fns[i].body.clone(); }
                p.fns[i] = f;
            }
            Box::new(|_| true)
        }
        // The package of an image with the same change, see `contract`.
        "contract" => { change_contract(p); Box::new(|_| true) }
        // This one changes the runtime part. Nothing proves it any more.
        "helper" => {
            let f = p.fns[..count].iter_mut().enumerate().find(|(i, f)| *i != main && f.name.starts_with("js_")).unwrap().1;
            f.body.span.col += 1;
            Box::new(|_| true)
        }
        _ => return Err(format!("unknown change {kind}")),
    };
    let done = visit_mut(&mut p.fns[main].body, &mut change) || p.fns[count..].iter_mut().any(|f| visit_mut(&mut f.body, &mut change));
    if done { Ok(()) } else { Err(format!("nothing to change for {kind}")) }
}

/// The bytes of the parts that came from the program: the body of main, its
/// functions and its source labels.
fn program_ranges(image: &Image, p: &Program, bytes: &[u8]) -> Result<[std::ops::Range<usize>; 3], String> {
    let mut rest = p.clone();
    rest.fns.truncate(image.count());
    let functions = bytes.len() - encode(&rest)?.len();
    let labels: usize = p.source_files[image.files..].iter().map(|s| 8 + s.len()).sum();
    let body = image.split..image.split + bytes.len() - image.lib.len() - functions - labels;
    let end = bytes.len() - (image.lib.len() - image.end);
    // Only the function count stands between the library functions and its
    // own table, so find the added functions by their encoding.
    let mut one = p.clone();
    let mut at = body.end;
    if functions > 0 {
        one.fns[image.count()].span.line ^= 1;
        one.fns[image.count()].name.insert(0, 'x');
        let changed = encode(&one)?;
        // The first changed byte is the length of the name, after `bounds`.
        at = bytes.iter().zip(&changed).position(|(a, b)| a != b).unwrap() - 8;
    }
    Ok([body, at..at + functions, end - labels..end])
}

/// Change the number of one variable: everywhere, or only at its last use.
fn rename(image: &Image, p: &Program, bytes: &mut [u8], everywhere: bool) -> Result<(), String> {
    let [body, ..] = program_ranges(image, p, bytes)?;
    let lines = user_code(p, image, false, false).lines;
    let fresh = p.vars.len() as u32 - 1;
    for id in image.base..fresh {
        let name = format!("v{}:", id - image.base);
        let uses: usize = lines.iter().map(|l| l.match_indices(&name).filter(|(i, _)| !l[..*i].ends_with(|c: char| c.is_alphanumeric())).count()).sum();
        let at: Vec<_> = body.clone().filter(|&i| bytes[i..body.end].starts_with(&id.to_le_bytes())).collect();
        if uses > 1 && at.len() == uses {
            for &i in if everywhere { &at[..] } else { &at[at.len() - 1..] } {
                bytes[i..i + 4].copy_from_slice(&fresh.to_le_bytes());
            }
            return Ok(());
        }
    }
    Err("no variable with more than one use".into())
}

/// Change every byte of the program part in two ways. A package that still
/// decodes must not compare as the same code.
fn sweep(image: &Image, path: &str) -> Result<(), String> {
    let bytes = fs::read(path).map_err(|e| e.to_string())?;
    let Package::Runtime(p, busy) = classify(path, &bytes, image)? else { return Err("the package has no runtime".into()) };
    let (strict, loose) = (user_code(&p, image, busy, false).lines, user_code(&p, image, busy, true).lines);
    let (mut tried, mut invalid, mut different, mut renamed, mut unproven) = (0, 0, 0, 0, 0);
    let ranges = program_ranges(image, &p, &bytes)?;
    for at in ranges.iter().cloned().flatten() {
        for bit in [1, 128] {
            let mut changed = bytes.clone();
            changed[at] ^= bit;
            tried += 1;
            let Ok(q) = package::decode(&changed) else { invalid += 1; continue };
            let Some(other) = image.proves(&q) else { unproven += 1; continue };
            let now = user_code(&q, image, other, false).lines;
            if now == strict {
                return Err(format!("the change of byte {at} by {bit} is not visible"));
            }
            if user_code(&q, image, other, true).lines == loose {
                // Only a variable with a single use can change alone.
                let differ: Vec<_> = now.iter().zip(&strict).filter(|(a, b)| a != b).collect();
                let [(a, b)] = differ[..] else { return Err(format!("byte {at}: more than one line changed")) };
                let split = |s: &String| s.split_whitespace().map(String::from).collect::<Vec<_>>();
                let words: Vec<_> = split(a).into_iter().zip(split(b)).filter(|(a, b)| a != b).collect();
                let [(a, b)] = &words[..] else { return Err(format!("byte {at}: more than one word changed")) };
                let uses = |lines: &[String], w: &String| lines.iter().flat_map(split).filter(|x| x == w).count();
                if !a.starts_with('v') || !b.starts_with('v') || uses(&strict, b) != 1 || uses(&strict, a) != 0 {
                    return Err(format!("byte {at}: {b} became {a} without a difference"));
                }
                renamed += 1;
            } else {
                different += 1;
            }
        }
    }
    // The same for the runtime part, at places spread over all of it.
    let outside: Vec<_> = (0..bytes.len()).filter(|at| !ranges.iter().any(|r| r.contains(at))).collect();
    let mut runtime = 0;
    for &at in outside.iter().step_by(outside.len() / 1000) {
        let mut changed = bytes.clone();
        changed[at] ^= 1;
        runtime += 1;
        if package::decode(&changed).is_ok_and(|q| image.proves(&q).is_some()) {
            return Err(format!("the change of runtime byte {at} is not visible"));
        }
    }
    println!("{tried} changes in {} bytes of the program: {invalid} do not decode, {different} different, {renamed} rename a variable with one use, {unproven} unproven", tried / 2);
    println!("{runtime} changes in the runtime part: none is accepted");
    Ok(())
}

fn run(args: &[&str]) -> Result<(), String> {
    match args {
        ["compare", old, new, pairs] => {
            let (old, new) = (Image::read(old)?, Image::read(new)?);
            for (side, image) in [("old", &old), ("new", &new)] {
                println!("image\t{side}\t{} functions, {} types, {} effects, first free variable {}, {} bytes", image.count(), image.program.enums.len(), image.program.effects.len(), image.base, image.lib.len());
            }
            let touched = runtime_change(&old, &new);
            println!("runtime\treach\t{}", touched.len());
            for line in fs::read_to_string(pairs).map_err(|e| e.to_string())?.lines() {
                let [id, a, b] = line.split('\t').collect::<Vec<_>>()[..] else { return Err("bad list of pairs".into()) };
                let v = compare((a, &old), (b, &new));
                let changed: Vec<_> = v.helpers.intersection(&touched).cloned().collect();
                println!("pair\t{id}\t{}\t{}\t{}\t{}\t{}\t{}", v.name, v.kind, v.lines, v.functions, v.helpers.len(), changed.join(","));
                v.notes.iter().for_each(|n| println!("note\t{id}\t{}", n.replace(['\t', '\n'], " ")));
            }
            Ok(())
        }
        ["mutate", kind, image, from, to] => {
            let image = Image::read(image)?;
            let bytes = fs::read(from).map_err(|e| e.to_string())?;
            let Package::Runtime(mut p, _) = classify(from, &bytes, &image)? else { return Err("the package has no runtime".into()) };
            let mut out = bytes.clone();
            match *kind {
                "renumber" | "reference" => rename(&image, &p, &mut out, *kind == "renumber")?,
                "runtime-byte" => *out.last_mut().unwrap() ^= 1,
                _ => {
                    mutate(kind, &image, &mut p)?;
                    out = encode(&p)?;
                }
            }
            if out == bytes {
                return Err("the package did not change".into());
            }
            fs::write(to, out).map_err(|e| e.to_string())
        }
        ["contract", from, to] => contract(from, to),
        ["sweep", image, package] => sweep(&Image::read(image)?, package),
        _ => Err("usage: package_compare compare OLD_IMAGE NEW_IMAGE PAIRS | mutate KIND IMAGE IN OUT | contract IMAGE OUT | sweep IMAGE PACKAGE".into()),
    }
}

fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let args: Vec<_> = args.iter().map(String::as_str).collect();
    if let Err(message) = osnova::threads::deep(|| run(&args)) {
        eprintln!("package_compare: {message}");
        std::process::exit(2);
    }
}

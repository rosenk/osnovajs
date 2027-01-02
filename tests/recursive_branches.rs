// Developer test only. Decode before checking, since "osnova print" also
// checks the program and rejects the unbounded call before printing it.
use osnova::core::ast::{walk, Expr, ExprKind};
use osnova::core::package::decode;

fn calls(expr: &Expr, id: usize) -> usize {
    let mut count = 0;
    walk(expr, &mut |e| {
        if matches!(e.kind, ExprKind::Call(target, ..) if target == id) {
            count += 1;
        }
    });
    count
}

fn main() {
    let mut args = std::env::args().skip(1);
    let bytes = std::fs::read(args.next().unwrap()).unwrap();
    let name = args.next().unwrap();
    let arm = args.next().unwrap();
    let program = decode(&bytes).unwrap();
    let id = program.fns.iter().position(|f| f.name == name).unwrap();
    let body = &program.fns[id].body;
    assert_eq!(calls(body, id), 1);
    let mut branches = Vec::new();
    walk(body, &mut |e| {
        if let ExprKind::If(_, yes, no) = &e.kind {
            branches.push((calls(yes, id), calls(no, id)));
        }
    });
    assert_eq!(branches, [if arm == "yes" { (1, 0) } else { (0, 1) }]);
}

use oxc_ast_visit::Visit;
use oxc_parser::Parser;
use oxc_span::{GetSpan, SourceType};
struct Dump;
impl<'a> Visit<'a> for Dump {
    fn enter_node(&mut self, k: oxc_ast::AstKind<'a>) {
        let t = k.span();
        println!("{:?}\t{}\t{}", k.ty(), t.start, t.end);
    }
}
fn main() {
    let a = oxc_allocator::Allocator::default();
    let s = std::fs::read_to_string(std::env::args().nth(1).unwrap()).unwrap();
    let p = Parser::new(&a, &s, SourceType::mjs()).parse();
    assert!(p.diagnostics.is_empty(), "{:?}", p.diagnostics);
    Dump.visit_program(&p.program);
}

use oxc_ast_visit::Visit;
use oxc_parser::Parser;
use oxc_span::{GetSpan, SourceType};
use std::io::{BufWriter, Write};

struct Dump {
    stack: Vec<usize>,
    parents: BufWriter<std::fs::File>,
    next: usize,
}
impl<'a> Visit<'a> for Dump {
    fn enter_node(&mut self, k: oxc_ast::AstKind<'a>) {
        writeln!(self.parents, "{}", self.stack.last().copied().unwrap_or(0)).unwrap();
        self.next += 1;
        self.stack.push(self.next);
        let t = k.span();
        println!("{:?}\t{}\t{}", k.ty(), t.start, t.end);
    }
    fn leave_node(&mut self, _: oxc_ast::AstKind<'a>) {
        self.stack.pop().unwrap();
    }
}

fn main() {
    let a = oxc_allocator::Allocator::default();
    let s = std::fs::read_to_string(std::env::args().nth(1).unwrap()).unwrap();
    let p = Parser::new(&a, &s, SourceType::mjs()).parse();
    assert!(p.diagnostics.is_empty(), "{:?}", p.diagnostics);
    let file = std::fs::File::create(std::env::args().nth(2).unwrap()).unwrap();
    let mut dump = Dump {
        stack: Vec::new(),
        parents: BufWriter::new(file),
        next: 0,
    };
    dump.visit_program(&p.program);
    dump.parents.flush().unwrap();
}

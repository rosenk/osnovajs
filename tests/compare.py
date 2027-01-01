import argparse
from pathlib import Path
from collections import Counter
import bisect
import subprocess
import struct

kinds = "None Program IdentifierReference IdentifierName ThisExpression BooleanLiteral NullLiteral Super BindingIdentifier NumericLiteral StringLiteral ParenthesizedExpression CallExpression ComputedMemberExpression ArrayExpression NewExpression ObjectExpression FunctionBody BlockStatement FormalParameters RegExpLiteral StaticMemberExpression FormalParameter VariableDeclaration VariableDeclarator ReturnStatement BinaryExpression AssignmentExpression LogicalExpression UnaryExpression UpdateExpression ConditionalExpression ExpressionStatement Function Class ClassBody MethodDefinition ArrowFunctionExpression ObjectProperty ImportDeclaration ExportNamedDeclaration ImportSpecifier ExportSpecifier ObjectPattern BindingProperty StaticBlock ArrayPattern IfStatement ForStatement ForInStatement ForOfStatement WhileStatement BreakStatement ContinueStatement ThrowStatement SequenceExpression TemplateElement TemplateLiteral SwitchStatement SwitchCase TryStatement CatchClause DoWhileStatement SpreadElement CatchParameter ChainExpression AwaitExpression YieldExpression AssignmentPattern BindingRestElement FormalParameterRest PropertyDefinition ArrayAssignmentTarget ObjectAssignmentTarget AssignmentTargetPropertyProperty ImportNamespaceSpecifier MetaProperty LabelIdentifier LabeledStatement ExportDefaultDeclaration BigIntLiteral Elision PrivateIdentifier PrivateFieldExpression".split()

parser = argparse.ArgumentParser()
parser.add_argument("--strict", action="store_true")
parser.add_argument("sources", nargs="+", type=Path)
args = parser.parse_args()
sources = args.sources
if not __debug__:
    raise RuntimeError("run without -O to validate subtrees")
refs = Path("target/refs")
refs.mkdir(exist_ok=True, parents=True)
if len(set(p.name for p in sources)) != len(sources):
    raise ValueError("input basenames must be unique")
tot = Counter()
hit = Counter()
extra = Counter()
parent_errors = 0
edges = open("target/parent-mismatches.tsv", "w")
f = open("target/mismatches.tsv", "w")
print("file expected matched extra")
for p in sources:
    parents = refs / (p.name + ".parents")
    with (refs / (p.name + ".tsv")).open("wb") as stream:
        subprocess.run(
            ["target/debug/osnovajs-oracle", p, parents], stdout=stream, check=True
        )
    src = p.read_bytes()
    lines = [i for i, c in enumerate(src) if c == 10]
    ordered = list(
        (k, int(a), int(b))
        for k, a, b in (
            row.split()
            for row in Path("target/refs/" + p.name + ".tsv").read_text().splitlines()
        )
    )
    ref = Counter(ordered)
    expected_edges = Counter()
    for child, parent in zip(
        ordered, map(int, parents.read_text().splitlines()), strict=True
    ):
        if parent:
            expected_edges[child, ordered[parent - 1]] += 1
    actual_edges = Counter()
    raw = subprocess.run(
        ["target/osnovajs", "--nodes", p], stdout=subprocess.PIPE, check=True
    ).stdout
    nodes = list(struct.iter_unpack("<IIII", raw))
    assert nodes and nodes[-1] == (1, 0, len(src), 0), p
    actual = Counter()
    for i, (k, a, b, first) in enumerate(nodes):
        assert 0 <= first <= i and a <= b <= len(src), (p, i, k, a, b, first)
        j = i - 1
        while j >= first:
            child, x, y, n = nodes[j]
            actual_edges[(kinds[child], x, y), (kinds[k], a, b)] += 1
            assert first <= n <= j and a <= x <= y <= b, (
                p,
                i,
                k,
                a,
                b,
                first,
                j,
                x,
                y,
                n,
            )
            j = n - 1
        actual[kinds[k], a, b] += 1
    for label, delta in [
        ("missing", expected_edges - actual_edges),
        ("extra", actual_edges - expected_edges),
    ]:
        parent_errors += delta.total()
        for child, parent in delta.elements():
            print(p.name, label, *child, *parent, sep="\t", file=edges)
    print(p.name, ref.total(), (ref & actual).total(), (actual - ref).total())
    tot.update(e[0] for e in ref.elements())
    hit.update(e[0] for e in (ref & actual).elements())
    extra.update(e[0] for e in (actual - ref).elements())
    for status, diff in [("missing", ref - actual), ("extra", actual - ref)]:
        for k, a, b in diff.elements():
            line = bisect.bisect_left(lines, a)
            print(
                p.name,
                line + 1,
                a - lines[line - 1] if line else a + 1,
                status,
                k,
                a,
                b,
                sep="\t",
                file=f,
            )
f.close()
edges.close()
print("parent edge differences", parent_errors)
print("total", tot.total(), hit.total(), extra.total())
print("kind expected matched extra")
for k in sorted(tot.keys() | extra.keys()):
    print(k, tot[k], hit[k], extra[k])
if args.strict and (tot != hit or extra or parent_errors):
    raise SystemExit(
        "Node mismatch. See target/mismatches.tsv and target/parent-mismatches.tsv"
    )

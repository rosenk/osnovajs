"""The typed Core builder without JavaScript: Osnova decodes, checks and runs its output."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def osnova(*args):
    return subprocess.run(["osnova", *args], text=True, capture_output=True, timeout=60)


# Osnova prints this text from the decoded package.
EXPECTED = """
fn main() -> u64 / {} { region v {
    let v_2 = v.array(4, 5);
    let v_3 = v_2.len;
    let v_4 = 2 < v_3;
    let v_5 = if v_4 { v_2[2] = 9 } else { () };
    let v_6 = v_2.len;
    let v_7 = 4 < v_6;
    let v_8 = if v_7 { v_2[4] = 9 } else { () };
    let v_9 = v_2.len;
    let v_10 = 2 < v_9;
    let v_11 = if v_10 { v_2[2] } else { 0 };
    v_11
} }
"""
READ = "either(index.below(xs.length()), fn() { xs.get(index) }) { literal(0) }"
LARGEST = "fold(literal(0), xs.length(), literal(0), fn(i, most) { let x = xs.get(i); select(most.below(x), x, most) })"
LOOP = """
    let v_9 = v_2.len;
    let v_10 = for v_10 in 0..v_9 with v_11 = 0 {
        let v_12 = v_2[v_10];
        let v_13 = v_11 < v_12;
        let v_14 = if v_13 { v_12 } else { v_11 };
        v_14
    };
    v_10
"""
STORE = "when(index.below(xs.length())) { xs.set(index, literal(9)) }"


def variant(folder, before, after):
    """Change one fragment of the program and check or build it."""
    main = folder / "main.osn"
    good = main.read_text()
    assert good.count(before) == 1, before
    main.write_text(good.replace(before, after))
    try:
        exe = folder.parent / "variant"
        run = osnova("build", "--forbid-busy", "-o", exe, folder)
        return run.stderr if run.returncode else subprocess.check_output([exe], timeout=5)
    finally:
        main.write_text(good)


def main():
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        root = Path(tmp)
        folder = root / "src"
        # The builder needs only the format and the number bytes.
        for package in ("core", "osnc", "numbers"):
            shutil.copytree(Path("src") / package, folder / package, ignore=shutil.ignore_patterns("*_tests.osn"))
        shutil.copy("tests/core_builder/main.osn", folder)
        exe, packet = root / "builder", root / "out.osnc"
        built = osnova("build", "--forbid-busy", "-o", exe, folder)
        assert built.returncode == 0, built.stderr
        packet.write_bytes(subprocess.check_output([exe], timeout=5))

        text = osnova("print", packet)
        assert text.returncode == 0 and text.stdout.split() == EXPECTED.split(), text
        checked = osnova("check", "--forbid-busy", packet)
        assert checked.returncode == 0, checked.stderr
        run = osnova("run", packet)
        assert run.returncode == 0 and run.stdout.split()[-1:] == ["9"], run
        print("Decoded Core, its check and its result passed")

        # Core finds the store without a guard at the position of its fragment.
        packet.write_bytes(variant(folder, STORE, "xs.set(index, literal(9))"))
        refused = osnova("check", packet)
        assert refused.returncode == 1 and "error[A4]" in refused.stderr, refused
        assert "builder.core:3:5" in refused.stderr, refused.stderr
        print("An unguarded store is refused at its own line")

        # The body of a loop is appended once. The program runs it for each index.
        for body, result in [
            (LARGEST, "9"),
            ("repeat(literal(0), xs.length(), fn(i) { xs.set(i, i) }); " + LARGEST, "3"),
            ("fold(literal(0), literal(0), literal(7), fn(i, s) { i })", "7"), # no turns
            ("fold(literal(2), xs.length(), literal(7), fn(i, s) { i })", "3"),
            ("""fold(literal(0), literal(3), literal(0), fn(i, s) {
                fold(literal(0), xs.length(), s, fn(j, t) { let k = i.plus(j); select(t.below(k), k, t) })
            })""", "5"),
        ]:
            packet.write_bytes(variant(folder, READ, body))
            if body == LARGEST:
                text = osnova("print", packet).stdout
                assert " ".join(LOOP.split()) in " ".join(text.split()), text
            checked = osnova("check", "--forbid-busy", packet)
            assert checked.returncode == 0, (body, checked.stderr)
            run = osnova("run", packet)
            assert run.returncode == 0 and run.stdout.split()[-1:] == [result], (body, run)
        print("5 loops passed: result, store, no turns, later start and nesting")

        # Core does not trust the builder about the bounds of a loop.
        packet.write_bytes(variant(folder, READ, "fold(literal(0), literal(5), literal(0), fn(i, s) { xs.get(i) })"))
        refused = osnova("check", packet)
        assert refused.returncode == 1 and "error[A4]" in refused.stderr and "builder.core:4:5" in refused.stderr, refused
        print("A loop past the end of its array is refused at its own line")

        # The builder refuses these fragments itself and says why.
        for body, reason in [
            ("""let mut size = literal(0);
        when(index.below(xs.length())) { size = xs.length(); xs.set(index, size) };
        when(index.below(size)) { xs.set(index, size) }""", b"out of scope"),
            ("variable[Array[U64]](32).set(index, literal(9))", b"name invalid"),
            ("let mut n = index; for i in 0..20 { n = n.plus(literal(1)); } xs.set(index, n)", b"names short"),
        ]:
            assert variant(folder, STORE, body) == reason, body
        print("3 fragments with wrong names refused")

        # The types of operands are an error in Osnova, before any bytes.
        for after, message in [
            ("when(index.below(xs.length())) { xs.set(index, literal(9u8)) }", "U8"),
            ("when(index.below(xs)) { xs.set(index, literal(9)) }", "below"),
            ("when(index) { xs.set(index, literal(9)) }", "Bool"),
            ("when(index.below(xs.length())) { xs.length() }", "Unit"),
        ]:
            error = variant(folder, STORE, after)
            assert isinstance(error, str) and "error[" in error and message in error, (after, error)
            print(error.splitlines()[0])
        for after, message in [
            ("fold(literal(0), xs.length(), literal(0), fn(i, s) { i.below(s) })", "Bool"),
            ("fold(literal(0), xs.length(), literal(0.0), fn(i, s) { i })", "F64"),
            ("fold(literal(0), xs, literal(0), fn(i, s) { s })", "Array"),
        ]:
            error = variant(folder, READ, after)
            assert isinstance(error, str) and "error[" in error and message in error, (after, error)
            print(error.splitlines()[0])
        print("7 operands and results of a wrong type refused")


main()

"""Compare two compilers whose embedded runtime differs.

usage: python3 tests/package_compare.py OLD NEW ROOT... [--report FILE] [--jobs N]

OLD and NEW are compilers in their source trees, TREE/target/osnovajs. The
runtime of each one comes from TREE/runtime and TREE/src/lower/runtime_image.osn.
The sources are all .js and .mjs files under ROOT. Each one gets a status,
a diagnostic and a package from both compilers, and all of these must agree.

The size of a package proves nothing. tests/package_compare.rs decodes both
packages with Osnova. It proves byte for byte that the library part is the
runtime of its own compiler and then compares all code of the program. The
change of the runtime appears in its own section of the report.

Keep REPORT.sha256.json next to REPORT. It binds the exact TSV bytes to
the ordered compiler and source hashes for runtime_behavior.py. This detects
stale or edited files. The pair must come from a trusted comparison run.

Exit status: 0 no difference, 1 a difference, 2 no verdict.
This needs rustc and OSNOVA_RELEASE, like runtime/prepare.sh.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from runtime_sections import joined

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT = 120


class Refused(Exception):
    """There is no basis for a verdict."""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build_tool(folder):
    release = Path(os.environ.get("OSNOVA_RELEASE", ROOT / "../osnova/target/release")).resolve()
    tool = folder / "package_compare"
    result = subprocess.run(["rustc", "--edition", "2024", "-C", "opt-level=2", ROOT / "tests/package_compare.rs",
                             "--extern", f"osnova={release}/libosnova.rlib", "-L", f"dependency={release}/deps", "-o", tool],
                            capture_output=True, text=True)
    if result.returncode:
        raise Refused(f"the decoder does not build with {release}\n{result.stderr}")
    return tool


def read_runtime(compiler):
    tree = compiler.parent.parent
    try:
        return joined(tree / "src/lower/runtime_image.osn", tree)
    except (AssertionError, OSError, ValueError) as error:
        raise Refused(f"{tree}: no consistent runtime sections: {error}") from None


def find_sources(roots):
    found = {}
    for root in roots:
        if not root.is_dir():
            raise Refused(f"{root} is not a folder")
        for path in sorted(root.rglob("*")):
            if path.suffix in (".js", ".mjs") and path.is_file() and not {"target", ".osnova"} & set(path.relative_to(root).parts):
                found.setdefault(path.resolve(), path.relative_to(root))
    if not found:
        raise Refused("no sources")
    return list(found)


def translate(compiler, source, output):
    """Return status, standard output, diagnostic and whether a package exists."""
    if len(os.fsencode(output)) > 256:
        raise Refused(f"the compiler reads at most 256 bytes of a path: {output}")
    if output.exists():
        raise Refused(f"{output} exists before the run")
    try:
        result = subprocess.run([compiler, source.name, output], cwd=source.parent, capture_output=True,
                                env={"PATH": ""}, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return "timeout", b"", b"", output.exists()
    return result.returncode, result.stdout, result.stderr, output.exists()


def valid(outcome):
    """A package without an error, or an error without a package."""
    status, _, error, package = outcome
    return status == 0 and package or status == 1 and not package and b"error" in error


def outcome_changes(old, new):
    names = ("status", "standard output", "diagnostic", "package")
    return [f"{name}: {a!r} became {b!r}" for name, a, b in zip(names, old, new) if a != b]


def compare(old, new, roots, jobs=4, folder=None, tool=None):
    """Return the rows (source, verdict, kind, details, notes) and the facts."""
    compilers = [Path(old).resolve(), Path(new).resolve()]
    if compilers[0] == compilers[1]:
        raise Refused("both compilers are the same file")
    for path in compilers:
        if not path.is_file():
            raise Refused(f"{path} does not exist")
    images = [read_runtime(path) for path in compilers]
    before = [digest(path.read_bytes()) for path in compilers]
    sources = find_sources([Path(root) for root in roots])
    corpus = {path: digest(path.read_bytes()) for path in sources}

    folder = folder or os.environ.get("TMPDIR") or ROOT / "target"
    with tempfile.TemporaryDirectory(dir=folder, prefix="pc") as name:
        work = Path(name).resolve()
        tool = tool or build_tool(work)
        # The folder depends on the side, never on a name in the path of the
        # compiler. Two trees can have the same name.
        sides = [work / "old", work / "new"]
        for side, image in zip(sides, images):
            side.mkdir()
            (work / f"{side.name}.image").write_bytes(image)

        def both(job):
            number, source = job
            return [translate(compiler, source, side / f"{number}.osnc") for compiler, side in zip(compilers, sides)]

        with ThreadPoolExecutor(jobs) as pool:
            outcomes = list(pool.map(both, enumerate(sources)))
        pairs = [i for i, (a, b) in enumerate(outcomes) if a[3] and b[3]]
        (work / "pairs").write_text("".join(f"{i}\t{sides[0]}/{i}.osnc\t{sides[1]}/{i}.osnc\n" for i in pairs))
        result = subprocess.run([tool, "compare", work / "old.image", work / "new.image", work / "pairs"],
                                capture_output=True, text=True)
        if result.returncode:
            raise Refused(f"the decoder stopped: {result.stderr}")
        facts = {"image": [], "runtime": [], "images": [digest(i) for i in images], "compilers": before}
        decoded, notes = {}, {}
        for line in result.stdout.splitlines():
            kind, *rest = line.split("\t")
            if kind == "pair":
                decoded[int(rest[0])] = rest[1:]
            elif kind == "note":
                notes.setdefault(int(rest[0]), []).append(rest[1])
            else:
                facts[kind].append(rest)
        sizes = {i: min((side / f"{i}.osnc").stat().st_size for side in sides) for i in pairs}

    if [digest(path.read_bytes()) for path in compilers] != before or [read_runtime(path) for path in compilers] != images \
            or any(digest(path.read_bytes()) != value for path, value in corpus.items()):
        raise Refused("a compiler, its runtime or a source changed during the run")
    if set(decoded) != set(pairs):
        raise Refused("the decoder did not answer for every pair")

    facts["sources"] = [corpus[path] for path in sources]
    rows = []
    for i, (source, (a, b)) in enumerate(zip(sources, outcomes)):
        changes = outcome_changes(a, b)
        verdict, kind, *details = decoded.get(i, ["identical", "refusal"])
        if changes:
            verdict = "different"
        elif not (valid(a) and valid(b)):
            verdict, kind = "unclear", "invalid"
            changes = [f"the same invalid outcome from both compilers: {a[:3]!r}"]
        rows.append({"source": source, "verdict": verdict, "kind": kind, "details": details,
                     "size": sizes.get(i, 0), "notes": changes + notes.get(i, [])})
    return rows, facts


def status(rows):
    verdicts = {row["verdict"] for row in rows}
    return 1 if "different" in verdicts else 2 if verdicts - {"identical", "same", "renumbered"} else 0


def show(rows, facts):
    print("== Runtime, apart from the programs")
    for side, compiler, image, (_, text) in zip(("old", "new"), facts["compilers"], facts["images"], facts["image"]):
        print(f"{side}: compiler {compiler}\n     sections {image}\n     {text}")
    groups = {}
    for what, value in facts["runtime"]:
        groups.setdefault(what, []).append(value)
    for what in ("added", "removed", "changed"):
        print(f"functions {what}: {', '.join(groups.get(what, [])) or 'none'}")
    print(f"functions that only moved in their files: {groups['moved'][0]}")
    print(f"types: {groups['types'][0]}, effects: {groups['effects'][0]}")
    print(f"functions that are or reach an added or changed one: {groups['reach'][0]}")

    print("== Programs")
    for row in rows:
        if row["verdict"] in ("different", "unclear"):
            print(f"{row['verdict'].upper()} {row['source']}")
            for note in row["notes"]:
                print(f"    {note}")
    count = Counter((row["kind"], row["verdict"]) for row in rows)
    texts = {
        ("refusal", "identical"): "refusals with the same status and diagnostic",
        ("closed", "identical"): "packages without the runtime, identical bytes",
        ("runtime", "identical"): "packages with the runtime, identical bytes",
        ("runtime", "same"): "packages with the runtime, proven runtime and equal program code",
        ("runtime", "renumbered"): "packages with the runtime, program code equal up to variable numbers",
    }
    for key, text in texts.items():
        print(f"{count[key]:5} {text}")
    for verdict in ("different", "unclear"):
        print(f"{sum(n for (_, v), n in count.items() if v == verdict):5} {verdict}")
    runtime = [row for row in rows if row["kind"] == "runtime" and row["details"]]
    lines, functions = (sum(int(row["details"][i]) for row in runtime) for i in (0, 1))
    print(f"{len(rows):5} sources")
    print(f"compared in the packages with the runtime: {lines} lines of code, {functions} functions besides main")
    touched = [row for row in runtime if row["details"][3]]
    print(f"{len(touched)} of these packages can reach a changed runtime function, so run them too:")
    for row in touched:
        print(f"    {row['source']}: {row['details'][3]}")


def write_comparison(path, data, compilers, sources):
    # Source hashes follow row order, so a report can move between checkouts.
    manifest = {"tsv": digest(data), "compilers": compilers, "sources": sources}
    path.write_bytes(data)
    path.with_name(path.name + ".sha256.json").write_text(json.dumps(manifest) + "\n")


def main():
    parser = argparse.ArgumentParser(usage=__doc__.split("\n\n")[1].removeprefix("usage: "))
    parser.add_argument("old")
    parser.add_argument("new")
    parser.add_argument("roots", nargs="+")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    options = parser.parse_args()
    try:
        rows, facts = compare(options.old, options.new, options.roots, options.jobs)
    except Refused as reason:
        print(f"REFUSED: {reason}", file=sys.stderr)
        return 2
    show(rows, facts)
    if options.report:
        header = "source\tverdict\tkind\tsmaller package\tcode lines\tfunctions\thelpers\tchanged helpers\tnotes\n"
        data = (header + "".join("\t".join(map(str, [
            row["source"], row["verdict"], row["kind"], row["size"], *(row["details"] + [""] * 4)[:4], " | ".join(row["notes"])])) + "\n"
            for row in rows)).encode("utf-8")
        write_comparison(options.report, data, facts["compilers"], facts["sources"])
    return status(rows)


if __name__ == "__main__":
    sys.exit(main())

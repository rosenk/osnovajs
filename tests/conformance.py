"""Measure the JavaScript fixtures without executing the input or invoking Node."""
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path("tests/conformance")
CONTRACTS = Path("contracts")

# The fixture policy is independent of the contracts compiled into the
# frontend. Broadening a contract and its implementation together must
# still fail the test.
EXPECTED_HOST = {
    "output": {"write"},
    "clock": {"wall_clock"},
    "random": {"clock"},
    "timers": {"close", "new_poll", "wait"},
}



def invoke(*args):
    return subprocess.run(args, capture_output=True, timeout=30)


def takes_args(lines):
    return any("args" in line[7:].split() for line in lines if line.startswith("// env:"))


def host_calls(rights):
    """Expand the rights of a fixture into the calls of the system.

    A right names a contract. Its `host` line lists the calls that Osnova
    reports for the services of this contract.
    """
    calls = set()
    for right in rights:
        contract = CONTRACTS / f"{right}.txt"
        lines = contract.read_text().splitlines() if contract.is_file() else []
        host = [line.split()[1:] for line in lines if line.startswith("host ")]
        if right == "output" and not host:
            host = [["write"]]
        if len(host) != 1 or set(host[0]) != EXPECTED_HOST.get(right):
            raise ValueError(f"{contract}: unexpected host operations {host}")
        calls.update(host[0])
    return calls


def check(path, work, lines, expectation):
    package, program = work / "case.osnc", work / "case"
    kind, *reject = expectation.split()
    source_path = path
    if takes_args(lines):
        # Neither the argument values nor the oracle belong in compiler input.
        source_path = work / path.name
        source_path.write_text("\n".join("" if line.startswith(("// args:", "// stdout:")) else line
                                         for line in lines) + "\n")
    for tool, cmd, output in [
        ("osnovajs", ["target/osnovajs", source_path, package], package),
        ("osnova", ["osnova", "build", "-o", program, package] if kind == "run"
         else ["osnova", "check", package], program),
    ]:
        result = invoke(*cmd)
        if not result.returncode:
            if output == package and not package.is_file():
                return "failed", "missing package"
            continue
        error = re.sub(r"\x1b\[[0-9;]*m", "", result.stderr.decode(errors="replace"))
        diag = re.search(r"error\[([^]]+)\][^\n]*\n\s*--> (.+?):(\d+):\d+", error)
        if result.returncode < 0 or output.exists() or not diag:
            return "failed", f"{tool} exit {result.returncode} or unexpected artifact/diagnostic"
        code, source, line = diag.groups()
        if source == str(source_path):
            source = str(path)
        message = error[diag.start():].splitlines()[0].partition("]: ")[2]
        reason = f"{tool} {code} at {source}:{line} — {message}"
        if kind == "reject":
            owner, expected = reject
            marked = [i for i, s in enumerate(lines, 1) if s.rstrip().endswith("//!")]
            if owner not in (tool, "either"):
                return "failed", f"wrong tool (expected {owner}): {reason}"
            if expected not in (code, "-"):
                return "failed", f"wrong code (expected {expected}): {reason}"
            if Path(source).resolve() != path.resolve() or int(line) not in marked:
                return "failed", f"wrong location (expected {path}:{marked}): {reason}"
            return "passed", ""
        if tool == "osnovajs" and code in {"syntax", "unsupported", "infer", "precision", "binding"}:
            return "unsupported", reason
        return "failed", reason
    if kind == "reject":
        return "failed", "unexpected acceptance"
    rights = next((s[11:].split() for s in lines if s.startswith("// rights: ")), None)
    if rights is not None:
        trust = invoke("osnova", "trust", "--json", package)
        if trust.returncode:
            return "failed", "trust rejected"
        cert = json.loads(trust.stdout)[0]
        if set(cert["outside"]) != host_calls(rights) or cert["rights"]:
            return "failed", "unexpected rights"
    if kind == "run":
        want = "".join(s[11:] + "\n" for s in lines if s.startswith("// stdout: ")).encode()
        args = next((s[8:].split() for s in lines if s.startswith("// args:")), [])
        got = invoke(program, *args)
        if got.returncode or got.stdout != want:
            return "failed", f"wrong output: exit {got.returncode}, expected {want!r}, got {got.stdout[:160]!r}"
    return "passed", ""


def main():
    total, pending, details = Counter(), Counter(), []
    failures = Counter()
    runtime = Counter()
    decisions = (ROOT / "README.md").read_text().split("## Decisions")[1]
    runtime_missing = Counter()
    print("aspect examples passed failed unsupported")
    for folder in sorted(p for p in ROOT.iterdir() if p.is_dir()):
        counts = Counter()
        for path in sorted(folder.rglob("*.mjs")):
            lines = path.read_text().splitlines()
            expect = next((s[11:] for s in lines if s.startswith("// expect: ")), None)
            if expect is None:
                continue
            marked = any(s.startswith("// decision: open") for s in lines)
            opened = marked and f"`{folder.name}/{path.stem}`" not in decisions
            with tempfile.TemporaryDirectory(dir="target") as tmp:
                try:
                    status, reason = check(path, Path(tmp), lines, expect)
                except subprocess.TimeoutExpired:
                    status, reason = "failed", "timeout"
            counts[status] += 1
            if expect == "accept" or takes_args(lines):
                runtime[status] += 1
                if status == "unsupported":
                    runtime_missing[reason.rsplit(" — ", 1)[-1]] += 1
            if status == "failed":
                category = reason.partition(":")[0].partition(" (")[0]
                failures[category] += 1
            if opened:
                pending[status] += 1
            if reason:
                flag = " (open)" if opened else ""
                details.append(f"{status} {path.relative_to(ROOT)}{flag} — {reason}")
        if counts:
            print(folder.name, counts.total(), counts["passed"], counts["failed"], counts["unsupported"])
            total.update(counts)
    for name, row in [("total", total), ("runtime", runtime), ("open", pending), ("decided", total - pending)]:
        print(name, row.total(), row["passed"], row["failed"], row["unsupported"])
    print("failures by first mismatch")
    for key in ("wrong output", "wrong tool", "wrong code", "wrong location"):
        print(failures.pop(key, 0), key)
    for key, count in sorted(failures.items()):
        print(count, key)
    missing = Counter(line.rsplit(" — ", 1)[-1] for line in details if line.startswith("unsupported "))
    print("unsupported by diagnostic")
    for message, count in sorted(missing.items(), key=lambda item: (-item[1], item[0])):
        print(count, message)
    print("runtime unsupported by diagnostic")
    for message, count in sorted(runtime_missing.items(), key=lambda item: (-item[1], item[0])):
        print(count, message)
    print(*details, sep="\n")
    return int(not total or total["failed"] > pending["failed"] or total["unsupported"] > pending["unsupported"])


if __name__ == "__main__":
    raise SystemExit(main())

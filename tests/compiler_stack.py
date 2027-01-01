"""Check Linux and Windows trust reports for the compiler itself."""
import json
from pathlib import Path
import sys


def check(path, target):
    report, = json.loads(Path(path).read_text())
    if report["target"] != target:
        raise ValueError(f"{path} expected {target}, got {report['target']}")
    bound = report["stack_bytes"]
    print(f"{target} compiler stack bound {bound} bytes")
    # Use the PE stack reservation as the shared ceiling for both targets.
    if not 0 < bound < 4 * 1024 * 1024:
        raise AssertionError(f"{target} compiler stack bound exceeds the budget")
    for key in ("Grow", "Busy", "RawMem"):
        if report[key]["count"]:
            raise AssertionError(f"{target} unexpected {key} in {report[key]['functions']}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python3 tests/compiler_stack.py LINUX.json WINDOWS.json")
    check(sys.argv[1], "LinuxX86_64")
    check(sys.argv[2], "WindowsX86_64")

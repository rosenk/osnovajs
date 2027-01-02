"""Check the embedded runtime sections. Ordinary use needs no Rust.

--generate also rebuilds the sections twice and tests the generator and
the loader at section boundaries. It needs rustc and OSNOVA_RELEASE.
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
LOADER = ROOT / "src/lower/runtime_image.osn"
SECTION = 65536
MAIN = """use std/fail { Fail }
use std/fs { write_all }
use std/host { DiskError, HostIO, HostWait }
fn main() -> unit / {HostIO, HostWait, Fail[DiskError]} {
    let mut image = [SIZE]0u8;
    load_runtime(mut image);
    write_all("image",image)
}
"""


def joined(loader, root):
    """Read the sections as the loader names them and check every length."""
    text = loader.read_text()
    size, = map(int, re.findall(r"^const RUNTIME_BYTES:u64 = (\d+);$", text, re.M))
    parts = re.findall(r'copy\(mut image\[(\d+)\.\.(\d+)\],embed\("(runtime/io\.(\d+))"\)\);', text)
    assert text.count("embed(") == len(parts) > 0
    data = b""
    for i, (start, end, path, number) in enumerate(parts):
        section = (root / path).read_bytes()
        assert int(number) == i and int(start) == len(data), path
        assert 0 < len(section) <= SECTION, f"{path} has {len(section)} bytes"
        data += section
        assert int(end) == len(data), f"{path} does not match the loader"
    assert len(data) == size, f"{len(data)} bytes, loader expects {size}"
    present = {p.name for p in (root / "runtime").glob("io.[0-9]*")}
    assert present == {f"io.{i}" for i in range(len(parts))}, sorted(present)
    return data


def snapshot():
    files = [*(ROOT / "target").glob("io.[0-9]*"), ROOT / "target/runtime_image.osn"]
    return {p.name: p.read_bytes() for p in files}


def boundaries():
    osnova = Path(os.environ.get("OSNOVA_RELEASE", ROOT / "../osnova/target/release")).resolve() / "osnova"
    sizes = [1, 2, SECTION - 1, SECTION, SECTION + 1, 2 * SECTION - 1, 2 * SECTION, 2 * SECTION + 1,
             11 * SECTION - 1, 11 * SECTION, 11 * SECTION + 1, 12 * SECTION, 12 * SECTION + 1]
    with tempfile.TemporaryDirectory(dir=ROOT / "target") as name:
        folder = Path(name)

        def build(size):
            (folder / "src/main.osn").write_text(MAIN.replace("SIZE", str(size)))
            return subprocess.run([osnova, "build", "--forbid-busy", "-o", "load", "src"], cwd=folder,
                                  capture_output=True, text=True)

        def refused(label, size, code):
            result = build(size)
            assert result.returncode == 1 and f"error[{code}]" in result.stderr, (label, result.stderr)
            print(f"refused: {label}: {result.stderr.splitlines()[0]}")

        (folder / "src").mkdir()
        for size in sizes:
            for old in folder.glob("runtime/*"):
                old.unlink()
            (folder / "runtime").mkdir(exist_ok=True)
            data = bytes((i * 131 + (i >> 8) * 17 + (i >> 16)) & 255 for i in range(size))
            (folder / "input").write_bytes(data)
            loader = folder / "src/runtime_image.osn"
            subprocess.run([ROOT / "target/pack-io", "--split", "input", "runtime", loader], cwd=folder, check=True)
            assert joined(loader, folder) == data
            count = len(list((folder / "runtime").iterdir()))
            assert count == -(-size // SECTION), (size, count)
            result = build(size)
            assert result.returncode == 0, result.stderr
            subprocess.run([folder / "load"], cwd=folder, check=True)
            assert (folder / "image").read_bytes() == data
            print(f"{size} bytes, {count} sections: native copy is identical")
        # The last case stays in place. Each change below must stop the build.
        refused("image one byte short", size - 1, "A4")
        refused("image one byte long", size + 1, "A4")
        last = folder / f"runtime/io.{count - 1}"
        whole = last.read_bytes()
        for label, changed in [("section one byte short", whole[:-1]), ("section one byte long", whole + b"x")]:
            last.write_bytes(changed)
            refused(label, size, "A4")
        last.unlink()
        refused("missing section", size, "embed")


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--generate"]):
        sys.exit("usage: python3 tests/runtime_sections.py [--generate]")
    runtime = joined(LOADER, ROOT)
    print(f"runtime sections match the loader: {len(runtime)} bytes")
    if sys.argv[1:]:
        runs = []
        for _ in range(2):
            subprocess.run(["bash", "runtime/prepare.sh", "--check"], cwd=ROOT, check=True)
            runs.append(snapshot())
        assert runs[0] == runs[1]
        print("two generations are identical")
        boundaries()

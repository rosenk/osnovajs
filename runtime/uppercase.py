"""Maintainer tool. Regenerate the default Unicode uppercase mapping."""
from pathlib import Path
import unicodedata

assert unicodedata.unidata_version == "17.0.0"
data = bytearray()
for code in range(0x110000):
    text = chr(code)
    upper = text.upper()
    if text != upper:
        encoded = upper.encode()
        assert len(encoded) <= 6
        data.extend(code.to_bytes(3, "little"))
        data.append(len(encoded))
        data.extend(encoded.ljust(6, b"\0"))
Path(__file__).with_suffix(".bin").write_bytes(data)

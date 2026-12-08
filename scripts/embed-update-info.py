#!/usr/bin/env python3
"""Write AppImage update information into the reserved ``.upd_info`` section.

Type 2 AppImage runtimes reserve a zero-filled 1024-byte ELF section named
``.upd_info`` for this purpose (it is what ``appimagetool -u`` fills in).
Only those bytes change: the runtime code and the squashfs payload that holds
the application are left untouched.  The section must be empty beforehand, so
existing vendor metadata is never overwritten.

Usage: embed-update-info.py APPIMAGE UPDATE_INFORMATION
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path


def find_section(data: bytes, wanted: str) -> tuple[int, int]:
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise RuntimeError("Not a little-endian ELF64 file")
    shoff = struct.unpack_from("<Q", data, 0x28)[0]
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", data, 0x3A)

    def header(index: int) -> tuple[int, int, int]:
        base = shoff + index * shentsize
        name = struct.unpack_from("<I", data, base)[0]
        offset, size = struct.unpack_from("<QQ", data, base + 0x18)
        return name, offset, size

    _, strtab, _ = header(shstrndx)
    for index in range(shnum):
        name, offset, size = header(index)
        end = data.index(b"\0", strtab + name)
        if data[strtab + name:end].decode() == wanted:
            return offset, size
    raise RuntimeError(f"No {wanted} section found")


def main(path: str, info: str) -> int:
    file = Path(path)
    data = bytearray(file.read_bytes())
    offset, size = find_section(data, ".upd_info")
    encoded = info.encode("utf-8")
    if len(encoded) >= size:
        raise RuntimeError(f"Update information is longer than the {size}-byte section")
    if any(data[offset:offset + size]):
        raise RuntimeError(".upd_info already contains data; refusing to overwrite it")
    data[offset:offset + len(encoded)] = encoded
    file.write_bytes(data)
    print(f"{file.name}: wrote {len(encoded)} bytes at 0x{offset:x}: {info}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        raise SystemExit(2)
    try:
        raise SystemExit(main(sys.argv[1], sys.argv[2]))
    except (OSError, RuntimeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)

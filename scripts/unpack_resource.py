#!/usr/bin/env python3
"""Unpack a Rockchip RSCE resource.img (second-stage) into individual entries.

RSCE layout:
  block 0              : 512-byte header  ("RSCE", version, entry count at +0x0c)
  blocks 1..N          : 512-byte entries ("ENTR" + name[220] + sha1[20] + pad[12]
                                            + tag, offset_in_blocks, size, reserved)
  entry.offset * 512   : payload
"""

import argparse
import hashlib
import struct
from pathlib import Path

BLOCK = 512
NAME_LEN = 220


def unpack(res_path: Path, out_dir: Path) -> int:
    data = res_path.read_bytes()
    if data[:4] != b"RSCE":
        raise SystemExit(f"{res_path}: not an RSCE image (magic={data[:4]!r})")

    count = struct.unpack_from("<I", data, 0x0C)[0]
    print(f"RSCE entries: {count}")
    out_dir.mkdir(parents=True, exist_ok=True)

    idx = 0
    for i in range(count):
        off = (1 + i) * BLOCK
        if data[off:off + 4] != b"ENTR":
            print(f"  [{i}] <empty / end>")
            continue
        raw_name = data[off + 4:off + 4 + NAME_LEN]
        name = raw_name.split(b"\x00", 1)[0].decode("utf-8", "replace")
        tag, blk_off, size, _res = struct.unpack_from("<4I", data, off + 256)
        sha1 = data[off + 224:off + 224 + 20].hex()
        payload = data[blk_off * BLOCK: blk_off * BLOCK + size]

        actual = hashlib.sha1(payload).hexdigest()
        ok = "OK" if actual == sha1 else "MISMATCH"
        print(f"  [{i:2d}] tag={tag:<4d} off={blk_off:<6d} size={size:<9d} "
              f"sha1={ok:<8s} {name}")

        safe = name.replace("/", "_") or f"entry{i}"
        target = out_dir / f"{i:02d}_{safe}"
        target.write_bytes(payload)
        idx += 1

    print(f"extracted {idx} payload(s) -> {out_dir}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("resource_img", type=Path)
    ap.add_argument("-o", "--output", type=Path, default=Path("artifacts/resource_unpacked"))
    args = ap.parse_args()
    return unpack(args.resource_img, args.output)


if __name__ == "__main__":
    raise SystemExit(main())

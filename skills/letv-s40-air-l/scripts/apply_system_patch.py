#!/usr/bin/env python3
"""Build the tested S40 Air L EUI 6.0.069S slim `system` image offline.

This applies the two block patches that were actually written to the TV's
`/dev/block/mmcblk0p9` during the 2026-12-23 mod. It is deliberately strict:
the input must be the exact original 512 MiB system dump (MD5 pinned below),
otherwise it refuses to run. That prevents applying 918/6.0.069S block patches
to another batch or firmware by mistake.

Usage:
  python apply_system_patch.py sys_orig.img -o sys_slim.img

Input:
  sys_orig.img  original, unmodified EUI 6.0.069S system partition dump
                (mmcblk0p9, 536870912 bytes, MD5
                 eb2c61603e07a999e4cd631276695840)

Output:
  sys_slim.img  the tested slim system image
                (536870912 bytes, MD5
                 6d4bfacdbb5c0cbf80b76b983fb1e378)

What is changed in system:
  - removes the 32 preinstalled APKs deleted on the test TV (two batches)
  - removes /system/etc/installpkg.conf
  - removes the shopping plugin under /system/plugin

What is NOT in this image:
  - the minimal platform-signed launcher (installed as a data/app update;
    see assets/launcher/ and scripts/sign_apk_v1.py)
  - `persist.letv.debuggable=1` in /data/property
  - /fastplay cleanup and /tvconfig/video.ts rename (separate partitions)

Writing a raw image back to the TV requires root (`procmem`/`dd`) and is
only safe for the exact model/firmware documented in references/device-notes.md.
"""
import argparse
import hashlib
import os
import shutil
import sys

SECTOR = 4096
EXPECTED_SOURCE_SIZE = 536870912
EXPECTED_SOURCE_MD5 = "eb2c61603e07a999e4cd631276695840"
EXPECTED_OUTPUT_MD5 = "6d4bfacdbb5c0cbf80b76b983fb1e378"

# Target block indices in the order the blocks appear in each patch file.
# The same order was used by apply_patch3.sh / apply_patch4.sh on the TV.
PATCHES = [
    ("syspatch3.bin", [0, 1, 34, 35, 37, 42, 43, 44, 45, 46, 4141]),
    ("syspatch4.bin", [0, 1, 33, 36, 37, 114, 4173]),
]


def md5_file(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source", help="original unmodified 6.0.069S system image")
    ap.add_argument("-o", "--output", required=True, help="output slim image")
    args = ap.parse_args()

    if not os.path.isfile(args.source):
        ap.error("source image not found: %s" % args.source)

    size = os.path.getsize(args.source)
    if size != EXPECTED_SOURCE_SIZE:
        print(
            "Refusing: source size is %d, expected %d (exact 6.0.069S dump)."
            % (size, EXPECTED_SOURCE_SIZE),
            file=sys.stderr,
        )
        return 2

    src_md5 = md5_file(args.source)
    if src_md5 != EXPECTED_SOURCE_MD5:
        print(
            "Refusing: source MD5 is %s, expected %s.\n"
            "This patch only applies to the exact original 6.0.069S dump "
            "used on the test unit." % (src_md5, EXPECTED_SOURCE_MD5),
            file=sys.stderr,
        )
        return 2

    here = os.path.dirname(os.path.abspath(__file__))
    patch_dir = os.path.join(here, "..", "assets", "system-patches")
    os.makedirs(os.path.dirname(os.path.abspath(args.output)) or ".", exist_ok=True)
    shutil.copyfile(args.source, args.output)

    with open(args.output, "r+b") as out:
        for name, blocks in PATCHES:
            p = os.path.join(patch_dir, name)
            data = open(p, "rb").read()
            if len(data) != SECTOR * len(blocks):
                print(
                    "Patch %s is %d bytes, expected %d; refusing."
                    % (name, len(data), SECTOR * len(blocks)),
                    file=sys.stderr,
                )
                return 2
            for i, blk in enumerate(blocks):
                out.seek(blk * SECTOR)
                out.write(data[i * SECTOR:(i + 1) * SECTOR])
        out.flush()
        os.fsync(out.fileno())

    out_md5 = md5_file(args.output)
    if out_md5 != EXPECTED_OUTPUT_MD5:
        print(
            "Output MD5 is %s, expected %s; patch files are corrupt?"
            % (out_md5, EXPECTED_OUTPUT_MD5),
            file=sys.stderr,
        )
        return 3

    print("OK: %s" % args.output)
    print("size: %d" % os.path.getsize(args.output))
    print("md5:  %s" % out_md5)
    print(
        "Still install the minimal launcher, set persist.letv.debuggable=1, "
        "clear /fastplay and patch /tvconfig separately; see references/."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
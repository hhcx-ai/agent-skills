#!/usr/bin/env python3
"""Inspect/patch Letv S40 Air L `tvconfig` ext4 image to disable fallback boot video.

Background:
  The MStar tvos process plays `/tvconfig/video.ts` (about 15 s) when no online
  boot ad is available. Renaming that directory entry to `video.bk` (same length)
  makes the fallback lookup fail and skips the boot video without touching tvos.

Usage:
  python tvconfig_patch.py check  tvconfig.img
  python tvconfig_patch.py patch  tvconfig.img -o tvconfig_patched.img --block-out tvcfgblk.bin

The patch edits only the root-directory entry name in an image copy. It does not
modify the input file. Writing the changed block back to the TV is a separate
step (see references/playbook.md); always keep an untouched dump.
"""
import argparse
import hashlib
import os
import struct
import sys

EXT4_MAGIC = 0xEF53
EXT4_EXTENTS_MAGIC = 0xF30A


def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(2)


def u16(buf, off):
    return struct.unpack_from("<H", buf, off)[0]


def u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


class Ext4Image:
    def __init__(self, data):
        self.data = data
        if len(data) < 2048:
            die("image is too small")
        sb = data[1024:2048]
        if u16(sb, 56) != EXT4_MAGIC:
            die("not an ext4 image (bad magic 0x%04x)" % u16(sb, 56))
        self.block_size = 1024 << u32(sb, 24)
        self.blocks_count = u32(sb, 4)
        self.blocks_per_group = u32(sb, 32)
        self.inodes_per_group = u32(sb, 40)
        self.inode_size = u16(sb, 88) or 128
        self.feature_incompat = u32(sb, 96)
        self.is_64bit = bool(self.feature_incompat & 0x80)
        self.desc_size = (u16(sb, 254) or 32) if self.is_64bit else 32
        self.gd_off = 1024 * 2 if self.block_size == 1024 else self.block_size

    def block(self, n):
        start = n * self.block_size
        end = start + self.block_size
        if start < 0 or end > len(self.data):
            die("block %d is outside image (size %d bytes)" % (n, len(self.data)))
        return bytes(self.data[start:end])

    def inode(self, ino):
        group = (ino - 1) // self.inodes_per_group
        index = (ino - 1) % self.inodes_per_group
        gd = self.data[self.gd_off + group * self.desc_size:
                       self.gd_off + (group + 1) * self.desc_size]
        if len(gd) < 12:
            die("cannot read group descriptor %d" % group)
        table = u32(gd, 8)
        if self.is_64bit and len(gd) >= 44:
            table |= u32(gd, 40) << 32
        off = table * self.block_size + index * self.inode_size
        if off + self.inode_size > len(self.data):
            die("inode %d is outside image" % ino)
        return self.data[off:off + self.inode_size]

    def _extents(self, node):
        if len(node) < 12 or u16(node, 0) != EXT4_EXTENTS_MAGIC:
            return []
        entries = u16(node, 2)
        depth = u16(node, 6)
        out = []
        for i in range(entries):
            off = 12 + i * 12
            if off + 12 > len(node):
                break
            if depth == 0:
                logical = u32(node, off)
                length = u16(node, off + 4)
                hi = u16(node, off + 6)
                lo = u32(node, off + 8)
                if length > 32768:  # uninitialized extent
                    length -= 32768
                    continue
                out.append((logical, (hi << 32) | lo, length))
            else:
                leaf_lo = u32(node, off + 4)
                leaf_hi = u16(node, off + 8)
                leaf = self.block((leaf_hi << 32) | leaf_lo)
                out.extend(self._extents(leaf))
        return out

    def inode_extents(self, inode):
        return self._extents(inode[40:100])

    def read_inode(self, ino):
        inode = self.inode(ino)
        size = u32(inode, 4)
        if len(inode) >= 112:
            size |= u32(inode, 108) << 32
        chunks = []
        for logical, physical, length in self.inode_extents(inode):
            if logical >= (size + self.block_size - 1) // self.block_size:
                continue
            for i in range(length):
                if (logical + i) * self.block_size >= size:
                    break
                chunks.append((logical + i, physical + i))
        chunks.sort()
        return size, chunks


def find_entry(img):
    """Return dict describing root-dir entry `video.ts`, or None."""
    inode = img.inode(2)
    size, blocks = img.read_inode(2)
    for logical, physical in blocks:
        block = img.block(physical)
        pos = 0
        while pos + 8 <= len(block):
            ino = u32(block, pos)
            rec_len = u16(block, pos + 4)
            name_len = block[pos + 6]
            if rec_len < 8 or pos + rec_len > len(block):
                break
            if ino and name_len == 8 and block[pos + 8:pos + 16] == b"video.ts":
                return {
                    "block": physical,
                    "offset_in_block": pos + 8,
                    "file_offset": physical * img.block_size + pos + 8,
                }
            pos += rec_len
    return None


def md5(data):
    return hashlib.md5(data).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_check = sub.add_parser("check", help="locate video.ts directory entry")
    p_check.add_argument("image")
    p_patch = sub.add_parser("patch", help="write a patched copy with video.ts renamed to video.bk")
    p_patch.add_argument("image")
    p_patch.add_argument("-o", "--output", required=True, help="patched image output path")
    p_patch.add_argument("--block-out", help="also write the single modified filesystem block here")
    args = ap.parse_args()

    with open(args.image, "rb") as f:
        raw = f.read()
    img = Ext4Image(raw)
    ent = find_entry(img)
    print("image: %s (%d bytes, block_size=%d)" % (args.image, len(raw), img.block_size))
    if not ent:
        print("video.ts entry not found in root directory")
        print("(it may already be renamed to video.bk, or this is a different image/build)")
        sys.exit(1)
    name_off = ent["offset_in_block"]
    blk_off = ent["block"] * img.block_size
    block_bytes = bytes(raw[blk_off:blk_off + img.block_size])
    print("found video.ts: fs_block=%d block_offset=0x%x file_offset=0x%x" % (
        ent["block"], name_off, ent["file_offset"]))
    print("block md5 (before): %s" % md5(block_bytes))

    if args.cmd == "check":
        print("status: patchable (run `patch` to create modified copy)")
        return

    old_off = blk_off + name_off
    if raw[old_off:old_off + 8] != b"video.ts":
        die("unexpected bytes at target offset")
    patched = bytearray(raw)
    patched[old_off:old_off + 8] = b"video.bk"
    with open(args.output, "wb") as f:
        f.write(patched)

    new_block = bytes(patched[blk_off:blk_off + img.block_size])
    print("wrote %s (%d bytes)" % (args.output, len(patched)))
    print("block md5 (after):  %s" % md5(new_block))
    print("changed: block=%d seek_index_for_dd=%d" % (
        ent["block"], ent["block"]))
    if args.block_out:
        with open(args.block_out, "wb") as f:
            f.write(new_block)
        print("wrote block file %s (%d bytes)" % (args.block_out, len(new_block)))
    print("Verify output before flashing: run `check` on a copy? It should report not found (already video.bk).")
    print("On TV: push block file then `busybox dd if=/data/local/tmp/tvcfgblk.bin of=/dev/block/mmcblk0p13 bs=%d seek=%d conv=notrunc` via root, sync, compare block md5." % (
        img.block_size, ent["block"]))


if __name__ == "__main__":
    main()
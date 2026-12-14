#!/usr/bin/env python3
"""Add an exlaunch module (subsdk9) to a game prepared by NX2 BreRun.

BreRun (https://github.com/byizmysh/nx2-brerun) runs a Switch 1 dump in place
of an installed "donor" title through kaiHEN's LayeredFS. When it prepares a
game it writes an empty ``subsdkN.stub`` for every module slot the game does
not use (so the donor's own modules stay hidden), and it records the prepared
``exefs/`` folder in two receipts:

  .brerun-exefs-inventory-v1  every file's name and size
  .brerun-exefs-content-v1    every file's SHA-256

Before each launch BreRun recomputes both and refuses to start if anything in
``exefs/`` changed. BreRun has no setting to add a code module, so this tool:

  1. checks that both receipts still match the folder (nothing else changed),
  2. replaces ``exefs/<slot>.stub`` with the module,
  3. writes both receipts again, byte for byte as BreRun's
     src/layered/prepared_exefs.cpp would.

``--restore`` puts the stub back and rewrites the receipts.

``--bake-ips`` builds exefs IPS patches into ``exefs/main`` instead of having
kaiHEN load them; BreRun launches have crashed with an added module and
loaded IPS patches together.

Leave at least one other empty ``subsdkN.stub``: BreRun puts its own save
module (standin.nso) in the highest free stub slot at launch.

The folder can be the prepared game on the SD card (for example through a
card reader) or a local copy of its ``info.txt``, receipts and ``exefs/``.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

INVENTORY_NAME = ".brerun-exefs-inventory-v1"
CONTENT_NAME = ".brerun-exefs-content-v1"
INVENTORY_FIELD = "exefs_inventory=1\n"
CONTENT_FIELD = "exefs_content=1\n"
MODULE_SLOTS = tuple(f"subsdk{i}" for i in range(10))


class BreRunError(Exception):
    pass


def _fnv1a64(data: bytes) -> int:
    h = 14695981039346656037
    for b in data:
        h ^= b
        h = (h * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h


def _exefs_files(exefs: Path) -> Dict[str, Path]:
    if not exefs.is_dir() or exefs.is_symlink():
        raise BreRunError(f"{exefs} is not a folder")
    files: Dict[str, Path] = {}
    for entry in exefs.iterdir():
        if entry.is_symlink() or not entry.is_file():
            raise BreRunError(f"{entry} is not a regular file (BreRun refuses those)")
        files[entry.name] = entry
    if len(files) > 64:
        raise BreRunError("exefs/ holds more than 64 files (BreRun's limit)")
    main = files.get("main")
    if main is None or main.stat().st_size == 0:
        raise BreRunError("exefs/main is missing or empty")
    return files


def compute_receipts(root: Path) -> Tuple[bytes, bytes]:
    """Inventory and content receipts as BreRun's inventory_contents() builds them."""
    info = (root / "info.txt").read_bytes()
    files = _exefs_files(root / "exefs")
    names = sorted(files, key=lambda n: n.encode("utf-8"))  # std::map<std::string> order
    inventory = (
        "NX2-BRERUN-EXEFS-V1\n"
        f"info={_fnv1a64(info):016x}\n"
        f"count={len(names)}\n"
    )
    content = (
        "NX2-BRERUN-EXEFS-CONTENT-V1\n"
        f"info={hashlib.sha256(info).hexdigest()}\n"
        f"count={len(names)}\n"
    )
    for name in names:
        raw = name.encode("utf-8")
        data = files[name].read_bytes()
        inventory += f"{raw.hex()}={len(data)}\n"
        content += f"{raw.hex()}={hashlib.sha256(data).hexdigest()}\n"
    return inventory.encode("ascii"), content.encode("ascii")


def check_receipts(root: Path) -> None:
    info = (root / "info.txt").read_text(encoding="utf-8", errors="replace")
    if INVENTORY_FIELD not in info or CONTENT_FIELD not in info:
        raise BreRunError(
            "info.txt does not list both ExeFS receipts. Prepare the game with a current "
            "BreRun (0.8.14 or newer) first."
        )
    want_inv, want_content = compute_receipts(root)
    for name, want in ((INVENTORY_NAME, want_inv), (CONTENT_NAME, want_content)):
        path = root / name
        if not path.is_file():
            raise BreRunError(f"{name} is missing")
        if path.read_bytes() != want:
            raise BreRunError(
                f"{name} does not match exefs/. Something else changed the prepared game; "
                "launch it once in BreRun or prepare it again before adding a module."
            )


def write_receipts(root: Path) -> None:
    inventory, content = compute_receipts(root)
    for name, data in ((INVENTORY_NAME, inventory), (CONTENT_NAME, content)):
        tmp = root / (name + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(root / name)


def free_stubs(exefs: Path) -> list:
    return [
        s for s in MODULE_SLOTS
        if (exefs / f"{s}.stub").is_file()
        and (exefs / f"{s}.stub").stat().st_size == 0
        and not (exefs / s).exists()
    ]


def add_module(root: Path, module: Path, slot: str) -> None:
    exefs = root / "exefs"
    if slot not in MODULE_SLOTS:
        raise BreRunError(f"slot must be one of {', '.join(MODULE_SLOTS)}")
    check_receipts(root)
    stub = exefs / f"{slot}.stub"
    target = exefs / slot
    if target.exists():
        raise BreRunError(f"exefs/{slot} already exists; use --restore first to replace it")
    if not stub.is_file() or stub.stat().st_size != 0:
        raise BreRunError(f"exefs/{slot}.stub is not an empty stub, so that slot is not free")
    data = module.read_bytes()
    if data[:4] != b"NSO0":
        raise BreRunError(f"{module} is not an NSO module")
    if len(free_stubs(exefs)) < 2:
        raise BreRunError(
            f"{slot} is the last free module slot; BreRun's save module needs one. "
            "Use another slot or turn the Service stand-in off for this game."
        )
    shutil.copyfile(module, target)
    stub.unlink()
    write_receipts(root)


def restore(root: Path, slot: str) -> None:
    exefs = root / "exefs"
    target = exefs / slot
    if not target.is_file():
        raise BreRunError(f"exefs/{slot} is not there; nothing to restore")
    target.unlink()
    (exefs / f"{slot}.stub").write_bytes(b"")
    write_receipts(root)


# --- Building an IPS patch into exefs/main ------------------------------------
#
# A game launched through BreRun can crash when kaiHEN loads both an added
# exefs module and IPS patches from sdmc:/kaihen/exefs_patches. Building the
# patch into exefs/main (as the Luminescent Switch 2 fix does) avoids the IPS
# load. The result is an NSO with uncompressed segments and correct segment
# hashes; its build ID is unchanged.

def _lz4_block_decompress(src: bytes, size: int) -> bytes:
    out = bytearray()
    i = 0
    n = len(src)
    while i < n:
        token = src[i]
        i += 1
        lit = token >> 4
        if lit == 15:
            while True:
                b = src[i]
                i += 1
                lit += b
                if b != 255:
                    break
        out += src[i:i + lit]
        i += lit
        if i >= n:
            break
        offset = src[i] | (src[i + 1] << 8)
        i += 2
        if offset == 0:
            raise BreRunError("bad LZ4 data in main")
        match = (token & 15) + 4
        if (token & 15) == 15:
            while True:
                b = src[i]
                i += 1
                match += b
                if b != 255:
                    break
        start = len(out) - offset
        for k in range(match):
            out.append(out[start + k])
    if len(out) != size:
        raise BreRunError("main did not decompress to its recorded size")
    return bytes(out)


def _nso_segments(nso: bytes):
    if nso[:4] != b"NSO0":
        raise BreRunError("exefs/main is not an NSO")
    flags = int.from_bytes(nso[0xC:0x10], "little")
    segs = []
    for k in range(3):
        file_off, mem_off, size = (int.from_bytes(nso[0x10 + k * 0x10 + 4 * j:0x14 + k * 0x10 + 4 * j], "little")
                                   for j in range(3))
        csize = int.from_bytes(nso[0x60 + 4 * k:0x64 + 4 * k], "little")
        raw = nso[file_off:file_off + (csize if flags & (1 << k) else size)]
        data = _lz4_block_decompress(raw, size) if flags & (1 << k) else bytes(raw)
        segs.append({"mem_off": mem_off, "size": size, "data": bytearray(data)})
    return flags, segs


def _ips_records(ips: bytes):
    if ips[:5] == b"IPS32":
        i, width, end = 5, 4, b"EEOF"
    elif ips[:5] == b"PATCH":
        i, width, end = 5, 3, b"EOF"
    else:
        raise BreRunError("not an IPS/IPS32 patch")
    while ips[i:i + len(end)] != end:
        off = int.from_bytes(ips[i:i + width], "big")
        i += width
        size = int.from_bytes(ips[i:i + 2], "big")
        i += 2
        if size == 0:
            count = int.from_bytes(ips[i:i + 2], "big")
            yield off, ips[i + 2:i + 3] * count
            i += 3
        else:
            yield off, ips[i:i + size]
            i += size


def nso_build_id(nso: bytes) -> str:
    return nso[0x40:0x60].hex().upper()


def bake_ips_into_main(root: Path, patches: list) -> list:
    """Apply IPS patches whose name matches main's build ID; returns those applied."""
    main_path = root / "exefs" / "main"
    nso = main_path.read_bytes()
    build_id = nso_build_id(nso).rstrip("0")
    chosen = [p for p in patches if p.stem.upper().rstrip("0") == build_id]
    if not chosen:
        raise BreRunError(f"no patch is named after main's build ID {nso_build_id(nso)}")
    flags, segs = _nso_segments(nso)
    for patch in chosen:
        for off, data in _ips_records(patch.read_bytes()):
            mem = off - 0x100  # exefs IPS offsets count the 0x100-byte NSO header
            seg = next((s for s in segs if s["mem_off"] <= mem and mem + len(data) <= s["mem_off"] + s["size"]), None)
            if seg is None:
                raise BreRunError(f"{patch.name}: record at {off:#x} is outside main's segments")
            at = mem - seg["mem_off"]
            seg["data"][at:at + len(data)] = data
    header = bytearray(nso[:0x100])
    # Module name and anything else before the first segment stay where they were.
    first = min(int.from_bytes(nso[0x10 + k * 0x10:0x14 + k * 0x10], "little") for k in range(3))
    body = bytearray(nso[0x100:first])
    pos = first
    for k, seg in enumerate(segs):
        header[0x10 + k * 0x10:0x14 + k * 0x10] = pos.to_bytes(4, "little")
        header[0x60 + 4 * k:0x64 + 4 * k] = seg["size"].to_bytes(4, "little")
        header[0xA0 + 0x20 * k:0xC0 + 0x20 * k] = hashlib.sha256(seg["data"]).digest()
        body += seg["data"]
        pos += seg["size"]
    flags &= ~0b111  # segments stored uncompressed; hash-check bits kept
    header[0xC:0x10] = flags.to_bytes(4, "little")
    tmp = main_path.with_name("main.tmp")
    tmp.write_bytes(bytes(header) + bytes(body))
    tmp.replace(main_path)
    return chosen


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("prepared", type=Path,
                    help="BreRun's prepared game folder (has info.txt, exefs/ and the receipts)")
    ap.add_argument("--module", type=Path,
                    help="module to add, e.g. exlaunch/deploy-kaihen/subsdk9")
    ap.add_argument("--slot", default="subsdk9", help="module slot (default subsdk9)")
    ap.add_argument("--restore", action="store_true", help="remove the module and put the stub back")
    ap.add_argument("--check", action="store_true", help="only check that the receipts match")
    ap.add_argument("--bake-ips", type=Path, nargs="+", metavar="IPS",
                    help="build these exefs IPS patches (named after main's build ID) into exefs/main; "
                         "then take them out of sdmc:/kaihen/exefs_patches for BreRun launches")
    args = ap.parse_args(argv)
    try:
        if args.check:
            check_receipts(args.prepared)
            print(f"OK: receipts match. Free stub slots: {', '.join(free_stubs(args.prepared / 'exefs')) or 'none'}")
        elif args.restore:
            restore(args.prepared, args.slot)
            print(f"OK: removed exefs/{args.slot}, put the stub back, rewrote the receipts")
        else:
            if not args.module and not args.bake_ips:
                ap.error("--module or --bake-ips is required (or use --check / --restore)")
            if args.module:
                add_module(args.prepared, args.module, args.slot)
                print(f"OK: added exefs/{args.slot} and rewrote the receipts")
            if args.bake_ips:
                check_receipts(args.prepared)
                applied = bake_ips_into_main(args.prepared, args.bake_ips)
                write_receipts(args.prepared)
                print(f"OK: built {', '.join(p.name for p in applied)} into exefs/main and rewrote the receipts")
    except (BreRunError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

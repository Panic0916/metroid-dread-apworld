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


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("prepared", type=Path,
                    help="BreRun's prepared game folder (has info.txt, exefs/ and the receipts)")
    ap.add_argument("--module", type=Path,
                    help="module to add, e.g. exlaunch/deploy-kaihen/subsdk9")
    ap.add_argument("--slot", default="subsdk9", help="module slot (default subsdk9)")
    ap.add_argument("--restore", action="store_true", help="remove the module and put the stub back")
    ap.add_argument("--check", action="store_true", help="only check that the receipts match")
    args = ap.parse_args(argv)
    try:
        if args.check:
            check_receipts(args.prepared)
            print(f"OK: receipts match. Free stub slots: {', '.join(free_stubs(args.prepared / 'exefs')) or 'none'}")
        elif args.restore:
            restore(args.prepared, args.slot)
            print(f"OK: removed exefs/{args.slot}, put the stub back, rewrote the receipts")
        else:
            if not args.module:
                ap.error("--module is required (or use --check / --restore)")
            add_module(args.prepared, args.module, args.slot)
            print(f"OK: added exefs/{args.slot} and rewrote the receipts")
    except (BreRunError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

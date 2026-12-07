#!/usr/bin/env python3
"""Copy firmware/common/protocol.h into each sketch folder.

The Arduino IDE builds every sketch folder in isolation, so a sketch cannot
include "../common/protocol.h". The canonical header lives in common/ and
identical copies sit next to car.ino and controller.ino.

Usage:
  python firmware/tools/sync_protocol.py          # update the copies
  python firmware/tools/sync_protocol.py --check  # exit 1 if a copy drifted (CI)
"""
import pathlib
import sys

FIRMWARE = pathlib.Path(__file__).resolve().parent.parent
SOURCE = FIRMWARE / "common" / "protocol.h"
TARGETS = [FIRMWARE / "car" / "protocol.h", FIRMWARE / "controller" / "protocol.h"]


def main() -> int:
    check_only = "--check" in sys.argv[1:]
    canonical = SOURCE.read_bytes()
    drifted = []
    for target in TARGETS:
        if target.exists() and target.read_bytes() == canonical:
            continue
        drifted.append(target.relative_to(FIRMWARE))
        if not check_only:
            target.write_bytes(canonical)

    if check_only and drifted:
        print("protocol.h copies out of date:", ", ".join(map(str, drifted)))
        print("run: python firmware/tools/sync_protocol.py")
        return 1
    print("updated: " + ", ".join(map(str, drifted)) if drifted else "protocol.h copies in sync")
    return 0


if __name__ == "__main__":
    sys.exit(main())

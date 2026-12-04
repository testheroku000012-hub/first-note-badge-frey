#!/usr/bin/env python3
"""Entry runner for FIRST NOTE: Badge Presentation Sprint.

Copies the Detail Passport section image shipped beside this file into
the grader's output directory. Standard library only, so it runs in the
sandbox with no network and nothing installed.
"""
import os
import shutil
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "entry.png")
LIMIT = 1048576


def read_png(path):
    with open(path, "rb") as fh:
        blob = fh.read()
    if blob[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("not a PNG")
    width, height = struct.unpack(">II", blob[16:24])
    if (width, height) != (1024, 1024):
        raise SystemExit("expected 1024x1024, got %dx%d" % (width, height))
    if len(blob) > LIMIT:
        raise SystemExit("over 1 MiB")
    return blob


def main():
    # Validate before copying: a bad image must fail loudly here,
    # never silently ship a broken entry to the grader.
    read_png(SOURCE)
    target = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(target, exist_ok=True)
    shutil.copyfile(SOURCE, os.path.join(target, "entry.png"))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Ship the FIRST NOTE Detail Passport image to the grader.

The entry image lives beside this file as entry.png (1024x1024, under
1 MiB). This runner checks the file is really the image it claims to
be — PNG magic, 1024x1024 dimensions, size cap — and only then copies
it into the directory the grader reads from ($MAKEFUN_OUTPUT_DIR, or
/output when the variable is unset).

Nothing here needs the network or any third-party package: the standard
library is enough, so the runner works in the sealed sandbox.
"""
import os
import shutil
import struct
import sys

IMAGE_NAME = "entry.png"
MAX_BYTES = 1048576
SIDE = 1024
MAGIC = b"\x89PNG\r\n\x1a\n"


def _fail(message):
    print("entry runner: %s" % message, file=sys.stderr)
    raise SystemExit(1)


def _check_image(path):
    try:
        with open(path, "rb") as handle:
            blob = handle.read()
    except OSError as exc:
        _fail("cannot read %s (%s)" % (path, exc))
    if blob[: len(MAGIC)] != MAGIC:
        _fail("not a PNG file")
    if len(blob) > MAX_BYTES:
        _fail("image is %d bytes, over the 1 MiB cap" % len(blob))
    width = struct.unpack(">I", blob[16:20])[0]
    height = struct.unpack(">I", blob[20:24])[0]
    if (width, height) != (SIDE, SIDE):
        _fail("expected 1024x1024, found %dx%d" % (width, height))
    return blob


def run():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, IMAGE_NAME)
    _check_image(source)
    destination_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(destination_dir, exist_ok=True)
    shutil.copyfile(source, os.path.join(destination_dir, IMAGE_NAME))
    print("wrote %s" % os.path.join(destination_dir, IMAGE_NAME))


if __name__ == "__main__":
    run()

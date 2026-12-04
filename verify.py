#!/usr/bin/env python3
"""Self-check for the FIRST NOTE Detail Passport entry.

Runs every check the entry promises, end to end, without touching the
network:

  1. badge.json holds one entrant, one pass and one eight-note melody,
     and the spelled-out sequence agrees with the note list.
  2. entry.png is a real PNG, 1024 by 1024, inside the 1 MiB gate.
  3. draw.py is deterministic: two renders hash identically.
  4. main.py ships exactly the rendered bytes to the output directory.

Usage: python3 verify.py — exits non-zero on the first failed check.
"""
from hashlib import sha256
from pathlib import Path
import json
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
IMAGE = ROOT / "entry.png"
DATA = ROOT / "badge.json"
RENDERER = ROOT / "draw.py"
RUNNER = ROOT / "main.py"
CAP = 1048576
MAGIC = bytes((0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A))


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def check_data():
    payload = json.loads(DATA.read_text(encoding="utf-8"))
    assert payload["name"] == "FREY", "name drifted"
    assert payload["handle"] == "@il1-bam", "handle drifted"
    assert payload["melody_no"] == "0147", "pass number drifted"
    assert payload["clef"] == "treble", "clef drifted"
    assert payload["key"] == "C major", "key drifted"
    assert payload["time"] == "4/4", "time drifted"
    notes = payload["notes"]
    assert len(notes) == 8, "melody must hold eight notes"
    spelled = " — ".join(note["name"] for note in notes)
    assert payload["sequence"] == spelled, "sequence disagrees with notes"
    beats = sum(2 if note["duration"] == "half" else 1 for note in notes)
    assert beats == 9, "phrase must span nine beats (7 quarters + 1 half)"
    print("badge.json: 8 notes, sequence agrees, 9 beats")


def check_image():
    blob = IMAGE.read_bytes()
    assert blob[:8] == MAGIC, "entry.png is not a PNG"
    width, height = struct.unpack(">II", blob[16:24])
    assert (width, height) == (1024, 1024), "entry.png is not 1024x1024"
    assert len(blob) <= CAP, "entry.png breaks the 1 MiB gate"
    print("entry.png: %d bytes sha256=%s" % (len(blob), digest(IMAGE)))


def check_deterministic():
    env = {"PYTHONHASHSEED": "0", "PATH": "/usr/bin:/bin"}
    first = None
    for attempt in (1, 2):
        subprocess.run(
            [sys.executable, str(RENDERER)],
            cwd=str(ROOT), env=env, check=True,
            stdout=subprocess.DEVNULL,
        )
        hashed = digest(IMAGE)
        if first is None:
            first = hashed
        assert hashed == first, "render %d differs" % attempt
    print("draw.py: two renders byte-identical")


def check_runner():
    with tempfile.TemporaryDirectory() as tmp:
        env = {"MAKEFUN_OUTPUT_DIR": tmp, "PATH": "/usr/bin:/bin"}
        subprocess.run(
            [sys.executable, str(RUNNER)],
            cwd=str(ROOT), env=env, check=True,
            stdout=subprocess.DEVNULL,
        )
        shipped = Path(tmp) / "entry.png"
        assert shipped.exists(), "main.py wrote nothing"
        assert shipped.read_bytes() == IMAGE.read_bytes(), "shipped bytes differ"
    print("main.py: ships the rendered bytes unchanged")


def main():
    check_data()
    check_image()
    check_deterministic()
    check_runner()
    print("verify: all checks passed")


if __name__ == "__main__":
    main()

"""Compare 72 decoded performances and null-test eight stereo mix buses."""
import argparse
import csv
import hashlib
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
LENGTH = 7_068_000


def load_manifest(name):
    with (ROOT / "data" / f"{name}.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def path_for(directory, row):
    name = row["file"]
    if Path(name).name != name:
        raise ValueError("Expected a filename")
    for prefix in ("", "Orchestra/Mix", "Orchestra/Chairs"):
        p = directory / prefix / name
        if p.is_file():
            return p
    raise FileNotFoundError(name)


def decode(directory, row, channels):
    with sf.SoundFile(path_for(directory, row)) as fp:
        if (fp.channels, fp.frames, fp.samplerate, fp.subtype) != (channels, LENGTH, 48000, "PCM_24"):
            raise ValueError("Unexpected format in " + row["file"])
        pcm = fp.read(dtype="int32", always_2d=True).astype("<i4", copy=False)
    digest = hashlib.sha256(pcm.tobytes(order="C")).hexdigest()
    if digest != row["pcm_s32le_sha256"]:
        raise ValueError("Decoded audio differs in " + row["file"])
    return pcm


def verify(directory):
    chairs, mix = load_manifest("chairs"), load_manifest("mix")
    if len(chairs) != 72 or len(mix) != 9:
        raise ValueError("Incomplete manifest")
    identities = set()
    for chair in chairs:
        if not np.any(decode(directory, chair, 1)):
            raise ValueError("Silent chair " + chair["seat"])
        identities.add(chair["pcm_s32le_sha256"])
    if len(identities) != 72:
        raise ValueError("Duplicate PCM")
    # libsndfile returns left-justified int32. Right shift before summing in int64.
    residual = -(decode(directory, mix[0], 2).astype(np.int64) >> 8)
    for bus in mix[1:]:
        residual += decode(directory, bus, 2) >> 8
    peak = int(np.max(np.abs(residual)))
    print(f"{len(identities)} distinct non-silent mono chairs. {LENGTH:,} stereo sample frames.")
    print(f"Peak absolute difference, eight buses minus master = {peak} signed 24-bit steps.")
    if peak != 0:
        raise ValueError("The mix does not null.")


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("directory", type=Path, help="Directory created by census.py --extract")
    verify(arg.parse_args().directory)

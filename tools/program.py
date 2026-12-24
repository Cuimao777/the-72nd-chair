"""Rebuild the offline player index from the published measurements. Python 3.10+."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def rows(name):
    with (ROOT / "data" / (name + ".csv")).open(encoding="utf8", newline="") as src:
        return list(csv.DictReader(src))


def index():
    tracks = [dict(id=0, en="Full orchestra", zh="全团合奏", desk=0, bus=0,
                   n=0, x=0, y=0, pan=0, starts=[], lengths=[])]
    for c in rows("chairs"):
        tracks.append(dict(id=int(c["seat"]), en=c["instrument"], zh=c["instrument_zh"],
                           desk=int(c["desk"]), bus=int(c["bus"]), n=int(c["events"]),
                           x=float(c["x"]), y=float(c["y"]), pan=float(c["pan"]),
                           tag=c["tag"], gain=float(c["solo_gain_db"]), starts=[], lengths=[]))
    for cue in rows("parts"):
        t = tracks[int(cue["seat"])]
        t["starts"].append(int(cue["sample"]))
        t["lengths"].append(int(cue["gate_samples"]))
    for v in rows("levels"):
        tracks[int(v["seat"])]["levels"] = v["rms54_base64"]
    assert all(t["n"] == len(t["starts"]) for t in tracks) and len(tracks) == 73
    tracks[0]["n"] = sum(t["n"] for t in tracks)
    return "const PLAYERS=" + json.dumps(tracks, ensure_ascii=False, separators=(",", ":")) + ";"


if __name__ == "__main__":
    (ROOT / "docs/program.js").write_text(index() + "\n", encoding="utf8", newline="\n")

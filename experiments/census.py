"""Inventory a loaded scene and optionally extract its packed 24-bit sound files.
Usage: blender -b --factory-startup --disable-autoexec concert.blend --python-exit-code 1 --python experiments/census.py -- --check data/scene.json
"""
import argparse
import collections
import json
import sys
from pathlib import Path

import bpy


def family(name):
    if name.startswith("Hat"):
        return "pom" if "pompom" in name else "brim"
    return {"Ear": "ear", "Groom": "coat", "Plume": "tail",
            "Mitten": "cuff"}[name.split()[0]]


def inventory():
    db = bpy.data
    scene = bpy.context.scene
    deps = bpy.context.evaluated_depsgraph_get()
    count = collections.Counter(x.object.original.data.name for x in deps.object_instances
                                if x.object.type == "CURVES")
    rows = {}
    by_type = collections.Counter(o.type for o in db.objects)
    for obj in db.hair_curves:
        key = family(obj.name)
        r = rows.setdefault(key, dict(data=0, stored=0, placements=0, placed=0,
                                      stored_points=0, placed_points=0))
        copies = count[obj.name]
        r["data"] += 1
        r["stored"] += len(obj.curves)
        r["placements"] += copies
        r["placed"] += len(obj.curves) * copies
        r["stored_points"] += len(obj.points)
        r["placed_points"] += len(obj.points) * copies
    cy = scene.cycles
    props = ("samples", "adaptive_min_samples", "adaptive_threshold", "max_bounces",
             "diffuse_bounces", "glossy_bounces", "transmission_bounces",
             "transparent_max_bounces", "filter_width", "seed", "use_animated_seed")
    assert not any(o.hide_render for o in db.objects if o.type == "CURVES")
    assert sum(count.values()) == by_type["CURVES"]
    return {
        "blender": bpy.app.version_string, "build": bpy.app.build_hash.decode(),
        "scene": {"objects": len(db.objects), "object_types": dict(by_type),
                  "meshes": len(db.meshes), "vertices": sum(len(m.vertices) for m in db.meshes),
                  "polygons": sum(len(m.polygons) for m in db.meshes),
                  "materials": len(db.materials), "actions": len(db.actions),
                  "collections": len(db.collections), "packed_sounds": sum(
                      bool(t.packed_file) for t in db.sounds)},
        "hair": rows, "cycles": {k: round(getattr(cy, k), 6) if isinstance(getattr(cy, k), float)
                              else getattr(cy, k) for k in props},
        "shutter": round(scene.render.motion_blur_shutter, 6),
        "view": scene.view_settings.view_transform,
    }


def extract(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for sound in bpy.data.sounds:
        if not sound.packed_file:
            raise ValueError("Expected every sound to be packed")
        name = sound.filepath.replace("\\", "/").split("/")[-1]
        if Path(name).suffix not in (".flac", ".wav"):
            raise ValueError("Unknown media type")
        with (directory / name).open("xb") as out:
            out.write(sound.packed_file.data)
    print("Extracted", len(bpy.data.sounds), "sound files to", directory)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    parser.add_argument("--check", type=Path)
    parser.add_argument("--extract", type=Path, help="New or empty directory for embedded audio")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    result = inventory()
    if args.out:
        args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf8", newline="\n")
    if args.check:
        expected = json.loads(args.check.read_text(encoding="utf8"))
        if expected != result:
            raise ValueError("Census changed. Inspect with --out before reusing the results.")
        print("Scene inventory matches.")
    if args.extract:
        extract(args.extract)
    print("Hair census", {k: sum(r[k] for r in result["hair"].values())
          for k in ("data", "stored", "placements", "placed")})

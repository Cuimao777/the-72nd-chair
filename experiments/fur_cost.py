"""A paired 2×2 hair ablation. Run inside Blender on a copy or an unsaved open scene.

No data is written to the .blend. One worker owns all four treatments for
a given camera window. A render call includes compositing and PNG writing.
"""
import argparse
import csv
import json
import sys
import time
from collections import Counter
from pathlib import Path

import bpy

# Four strata, four windows each. Drawn from the locked edit, not from timings.
STRATA = (
    ("portrait", (54, 587, 1309, 1977)),
    ("ensemble", (145, 648, 2859, 3251)),
    ("instrument", (341, 1184, 1606, 3133)),
    ("story", (13, 1921, 3179, 3466)),
)
# Balanced four-treatment Williams design. Each ordered transition occurs once.
TREATMENTS = ("full", "coat", "cloth", "bare")
ORDERS = ("ABDC", "BCAD", "CDBA", "DACB")
GROUPS = {"Ear": "coat", "Groom": "coat", "Plume": "coat",
          "Hat": "cloth", "Mitten": "cloth"}
FIELDS = ["window", "stratum", "frame", "shot", "lane", "order", "condition",
          "coat", "cloth", "warmup", "seconds", "png_bytes", "active_placements"]


def options():
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--lane", type=int, choices=range(4))
    cli.add_argument("--only", type=int, nargs="+", help="Window centres, e.g. 54 145")
    cli.add_argument("--device", choices=("OPTIX", "CUDA", "CPU"), default="OPTIX")
    cli.add_argument("--index", type=int, default=0, help="Index among visible devices of the requested type")
    cli.add_argument("--smoke", action="store_true", help="Small wiring check, excluded from production stats")
    return cli.parse_args(sys.argv[sys.argv.index("--") + 1:])


def configure(sc, args):
    cy, r = sc.cycles, sc.render
    if (sc.frame_end, r.resolution_x, r.resolution_y, r.fps, cy.samples) != (3534, 1920, 1080, 24, 384):
        raise ValueError("Load the published full concert scene first")
    if cy.adaptive_min_samples != 40 or abs(cy.adaptive_threshold - 0.0094) > 1e-6:
        raise ValueError("Unrecognised adaptive sampling configuration")
    r.engine = "CYCLES"
    if args.device == "CPU":
        cy.device = "CPU"
        name = "CPU"
    else:
        pref = bpy.context.preferences.addons["cycles"].preferences
        pref.compute_device_type = args.device
        pref.refresh_devices()
        found = [d for d in pref.devices if d.type == args.device]
        if args.index < 0 or args.index >= len(found):
            raise RuntimeError("Requested render device not found")
        chosen = found[args.index]
        for dev in pref.devices:
            dev.use = dev.type == args.device and dev.id == chosen.id
        cy.device = "GPU"
        name = chosen.name
    r.use_persistent_data = True
    r.use_sequencer = False
    r.use_stamp = False
    r.compositor_device = "CPU"
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.color_depth = "16"
    r.image_settings.compression = 15
    r.resolution_percentage = 25 if args.smoke else 100
    cy.use_auto_tile = False
    cy.use_sample_subset = False
    cy.use_layer_samples = "IGNORE"
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cy.denoising_quality = "HIGH"
    cy.denoising_prefilter = "ACCURATE"
    cy.denoising_use_gpu = args.device != "CPU"
    cy.use_animated_seed = False
    cy.seed = 0
    for layer in sc.view_layers:
        layer.cycles.use_denoising = True
    if args.smoke:
        cy.adaptive_min_samples = 1
        cy.samples = 2
    return name


def assignment():
    # The same lane renders all conditions and all three scored frames in a window.
    for r, (stratum, centres) in enumerate(STRATA):
        for c, mid in enumerate(centres):
            yield (mid, stratum, c, ORDERS[(c + r) % 4])


def main():
    args = options()
    sc = bpy.context.scene
    work = args.out.resolve()
    work.mkdir(exist_ok=True, parents=True)
    device = configure(sc, args)
    units = [(o, GROUPS[o.data.name.split()[0]], o.hide_render)
             for o in bpy.data.objects if o.type == "CURVES"]
    count = Counter(k for _, k, _ in units)
    if count != {"coat": 438, "cloth": 584}:
        raise ValueError(f"Unexpected curve population {count}")
    jobs = [e for e in assignment() if (args.lane is None or e[2] == args.lane)
            and (not args.only or e[0] in args.only)]
    if not jobs:
        raise ValueError("No window matched your selection")
    meta = dict(blender=bpy.app.version_string, build=bpy.app.build_hash.decode(),
                device=device, backend=args.device, warmup=1, samples=sc.cycles.samples,
                resolution_pct=sc.render.resolution_percentage, smoke=args.smoke,
                placements=dict(count), windows=[t[0] for t in jobs])
    print("CONFIG", json.dumps(meta), flush=True)
    with (work / "config.json").open("x", encoding="utf-8") as out:
        json.dump(meta, out, indent=2)
    with (work / "times.csv").open("x", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(FIELDS)
        for mid, stratum, lane, order in jobs:
            for order_ix, label in enumerate(order):
                condition = TREATMENTS[ord(label) - ord("A")]
                on = {"coat": condition in ("coat", "full"),
                      "cloth": condition in ("cloth", "full")}
                for obj, group, hidden in units:
                    obj.hide_render = hidden or not on[group]
                for i in range(mid - 2, mid + 2):
                    sc.frame_set(i)
                    if any(o.hide_render != (h or not on[k]) for o, k, h in units):
                        raise RuntimeError("Animated visibility changed the ablation")
                    shot = int(sc.camera.name.split()[0])
                    file = work / f"f{i:04d}-{condition}.png"
                    sc.render.filepath = str(file)
                    t = time.perf_counter()
                    result = bpy.ops.render.render(write_still=True, scene=sc.name)
                    elapsed = time.perf_counter() - t
                    if "FINISHED" not in result or not file.exists():
                        raise RuntimeError(f"Lost render {i}")
                    writer.writerow([mid, stratum, i, shot, lane, order_ix + 1,
                                     condition, int(on["coat"]), int(on["cloth"]),
                                     int(i == mid - 2), f"{elapsed:.4f}",
                                     file.stat().st_size, sum(not o.hide_render for o, _, _ in units)])
                    out.flush()
                    print("WINDOW", mid, i, condition, round(elapsed, 3), flush=True)
    print("Completed", len(jobs), "windows", flush=True)


if __name__ == "__main__":
    main()

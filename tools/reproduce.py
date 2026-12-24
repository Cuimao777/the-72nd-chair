"""Recalculate the production notes using only Python 3.10+ and local files."""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import math
import random
import statistics as stats
import struct
import wave
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
AUDIO = ROOT / "examples/tutti"
RATE = 48_000
FPS = 24
STEP = RATE // FPS
FRAMES = 3_534
MED = stats.median


def check(condition, message):
    if not condition:
        raise ValueError(message)


def rows(name, directory=DATA):
    with (directory / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def read(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf-8"))


def percentile(seq, p):
    """Linear interpolation, zero-based rank (N - 1) p."""
    x = sorted(seq)
    i = (len(x) - 1) * p
    lo = math.floor(i)
    return x[lo] + (x[math.ceil(i)] - x[lo]) * (i - lo)


def frame_at(sample):
    if not 0 <= sample < STEP * FRAMES:
        raise ValueError("Sample outside film")
    return 1 + sample // STEP


def analyze_parts():
    c, events, clock = rows("chairs"), rows("parts"), read("clock")
    check((clock["rate"], clock["fps"], clock["frames"], clock["samples"]) ==
          (RATE, FPS, FRAMES, FRAMES * STEP), "Clock mismatch")
    check([int(r["seat"]) for r in c] == list(range(1, 73)), "Seat roster")
    starts = defaultdict(list)
    for e in events:
        seat, sample = int(e["seat"]), int(e["sample"])
        check(1 <= seat <= 72 and int(e["cue"]) == len(starts[seat]) + 1, "Cue sequence")
        check(frame_at(sample) == int(e["frame"]), "Cue outside its frame")
        check(0 < int(e["gate_samples"]) <= FRAMES * STEP - sample, "Invalid duration")
        starts[seat].append(sample)
    onset_ids = set()
    for r in c:
        seat = int(r["seat"])
        a = starts[seat]
        check(a == sorted(a) and (len(a), a[0], a[-1]) ==
              tuple(int(r[k]) for k in ("events", "first_sample", "last_sample")),
              f"Onset summary for chair {seat}")
        key = hashlib.sha256(struct.pack(f"<{len(a)}I", *a)).hexdigest()
        check(key == r["onset_sha256"], f"Onset list for chair {seat}")
        onset_ids.add(key)
    check(len(onset_ids) == 72, "Duplicate onset list")
    check(len({x["pcm_s32le_sha256"] for x in c}) == 72, "Duplicate archived PCM hash")
    levels = rows("levels")
    check([int(x["seat"]) for x in levels] == list(range(73)), "Level indices")
    check(all(len(base64.b64decode(x["rms54_base64"], validate=True)) == FRAMES
              for x in levels), "Level frame count")
    moments = clock["markers"]
    stop = round(moments["stop"] * RATE)
    after = sorted((x, n) for n, a in starts.items() for x in a if x >= stop)
    sample, first = after[0]
    check(first == 72 and sample == round(moments["crystal"] * RATE), "Clock restart")
    next_sample, next_chair = next((x, n) for x, n in after if n != first)
    families = Counter()
    for r in c:
        families[r["family"]] += int(r["events"])
    return dict(chairs=len(c), instruments=len({x["code"] for x in c}), cues=len(events),
                family_cues=dict(families), unique_onset_lists=len(onset_ids),
                pcm_hashes_on_record=len({x["pcm_s32le_sha256"] for x in c}),
                samples_per_frame=STEP, second_attack_difference_samples=starts[2][1]-starts[1][1],
                second_attack_difference_ms=1000*(starts[2][1]-starts[1][1])/RATE,
                gap_from_stop_marker_s=(sample-stop)/RATE, restart_sample=sample,
                restart_frame=frame_at(sample), offset_in_frame=sample % STEP,
                solo_attacks_before_next_chair=sum(x < next_sample for x, _ in after),
                next_chair=next_chair, next_chair_sample=next_sample,
                until_next_chair_s=(next_sample-sample)/RATE,
                new_phrase_regions=len(rows("takes")),
                players_with_new_regions=len({x["seat"] for x in rows("takes")}),
                featured_shots=len(rows("solocam")),
                featured_players=len({x["seat"] for x in rows("solocam")}))


def pcm24(data):
    """Stereo stays interleaved L,R. Convert each signed 24-bit sample to an integer."""
    if len(data) % 3:
        raise ValueError("Incomplete PCM sample")
    return [int.from_bytes(data[i:i+3], "little", signed=True) for i in range(0, len(data), 3)]


def null_peak(master, buses):
    check(len(buses) == 8 and all(len(v) == len(master) for v in buses), "Mismatched buses")
    return max(abs(sum(x[1:]) - x[0]) for x in zip(master, *buses))


def check_mix():
    meta = rows("manifest", AUDIO)
    check([int(x["id"]) for x in meta] == list(range(9)), "Expected master and 8 buses")
    tracks = []
    for e in meta:
        check((int(e["start_sample"]), int(e["end_exclusive"])) == (5640000, 5736000),
              "Wrong excerpt bounds")
        name = e["file"]
        check(Path(name).name == name and name.endswith(".wav"), "Unexpected audio path")
        with wave.open(str(AUDIO / name), "rb") as f:
            check(f.getparams()[:4] == (2, 3, RATE, 96000), name + " format")
            data = f.readframes(f.getnframes())
        check(hashlib.sha256(data).hexdigest() == e["pcm_s24le_sha256"], name + " changed")
        tracks.append(pcm24(data))
    # Join by seat, counting only new events inside the half-open audio interval.
    start, end = int(meta[0]["start_sample"]), int(meta[0]["end_exclusive"])
    by_seat = Counter(int(e["seat"]) for e in rows("parts") if start <= int(e["sample"]) < end)
    by_bus = Counter()
    for r in rows("chairs"):
        by_bus[int(r["bus"])] += by_seat[int(r["seat"])]
    levels = [max(map(abs, track)) for track in tracks]
    peak = null_peak(tracks[0], tracks[1:])
    check(peak == 0, "Eight stereo buses do not sum to the master")
    return dict(start_seconds=start / RATE, duration_seconds=(end - start) / RATE,
                stereo_frames=len(tracks[0]) // 2, peak_difference_24bit_steps=peak,
                chairs_with_cues=len(by_seat), cues=sum(by_seat.values()),
                cues_by_bus=dict(by_bus), sample_peaks_24bit_steps=levels,
                sample_peaks_dbfs=[20 * math.log10(v / 2**23) if v else None for v in levels])


def neighbors(n, lo, hi):
    return [x for x in range(max(lo, n-2), min(hi, n+2)+1) if x != n]


def boundaries():
    shots = {}
    start = 1
    for shot in rows("shots"):
        lo, hi = int(shot["start"]), int(shot["end"])
        check(lo == start and hi >= lo, "Gap or overlap in edit")
        shots[int(shot["shot"])] = (lo, hi)
        start = hi+1
    check(len(shots) == 64 and start == FRAMES+1, "Incomplete edit")
    return shots


def analyze_frames():
    frames, shots = rows("frames"), boundaries()
    check([int(x["frame"]) for x in frames] == list(range(1, FRAMES+1)), "Missing frames")
    gpu = defaultdict(list)
    durations = []
    refs = 0
    for x in frames:
        n = int(x["frame"])
        lo, hi = shots[int(x["shot"])]
        a = [int(k) for k in x["references"].split()]
        check(lo <= n <= hi and a == neighbors(n, lo, hi), f"Reference mismatch at {n}")
        refs += len(a)
        seconds, finish = float(x["render_s"]), float(x["finish_s"])
        check(seconds > 0 and math.isfinite(seconds) and math.isfinite(finish), "Bad timer")
        gpu[int(x["gpu"])].append((finish-seconds, finish))
        durations.append(seconds)
    spans = {}
    for n in sorted(gpu):
        spans[n] = dict(frames=len(gpu[n]), start=min(t[0] for t in gpu[n]),
                        finish=max(t[1] for t in gpu[n]))
    wall = max(x["finish"] for x in spans.values()) - min(x["start"] for x in spans.values())
    check(len(spans) == 8 and len({x["png_sha256"] for x in frames}) == FRAMES, "Frame ledger")
    return dict(frames=len(frames), shots=len(shots), gpu=spans, render_wall_s=wall,
                worker_hours=sum(durations)/3600, mean_frame_s=stats.mean(durations),
                median_frame_s=MED(durations), p95_frame_s=percentile(durations, .95),
                aggregate_s_per_frame=wall/len(frames), frame_references=refs,
                same_shot_only=True, png_bytes=sum(int(x["png_bytes"]) for x in frames))


def analyze_scene():
    scene = read("scene")
    h = scene["hair"]
    totals = {k: sum(f[k] for f in h.values()) for k in ("data", "stored", "placements", "placed")}
    check(totals["placements"] == scene["scene"]["object_types"]["CURVES"], "Curve count")
    hats = h["brim"]["placed"] + h["pom"]["placed"]
    cat = sum(h[x]["placed"] for x in ("coat", "ear", "tail"))
    cast, contacts = rows("cast"), rows("contacts")
    check(len({x["motion_sha256"] for x in cast}) == len(cast), "Repeated body take")
    return dict(hair=totals, hat_curves=hats, hat_pct=100*hats/totals["placed"],
                feline_curves=cat, textile_curves=totals["placed"]-cat,
                cast=dict(Counter(x["role"] for x in cast)),
                selected_motion_frames=sum(int(x["input_frames"]) for x in cast),
                wrist_anchors=sum(int(x["wrist_anchors"]) for x in cast),
                contact_checks=sum(int(x["tests"]) for x in contacts))


def analyze_stability():
    tests = rows("stability")
    mass = sum(int(x["pixels"]) for x in tests)
    result = {}
    for kind in ("delta", "detail"):
        for stage in ("raw", "settled", "video"):
            key = stage + "_" + kind
            result[key] = sum(float(x[key]) * int(x["pixels"]) for x in tests) / mass
    result.update(windows=len(tests), pixel_observations=mass,
                  settled_delta_drop_pct=100*(1-result["settled_delta"]/result["raw_delta"]),
                  video_delta_drop_pct=100*(1-result["video_delta"]/result["raw_delta"]),
                  settled_detail_retained_pct=100*result["settled_detail"]/result["raw_detail"])
    return result


CONDITIONS = {"bare": (0, 0, 0), "coat": (1, 0, 438),
              "cloth": (0, 1, 584), "full": (1, 1, 1022)}


def window_medians(source=None):
    """One estimate per window and treatment. Never pool consecutive frames as trials."""
    shots = boundaries()
    design = read("fur/runs")
    config = {}
    for item in design:
        check(item["backend"] == "OPTIX" and item["resolution_pct"] == 100 and
              item["samples"] == 384 and not item["smoke"], "Invalid run conditions")
        for win in item["windows"]:
            check(win not in config, "Duplicate block")
            config[win] = item["lane"]
    cells = defaultdict(dict)
    blocks = {}
    orders = defaultdict(dict)
    for r in rows("fur/times") if source is None else source:
        mid, frame, shot = map(int, [r["window"], r["frame"], r["shot"]])
        condition = r["condition"]
        lane, order = int(r["lane"]), int(r["order"])
        check(config[mid] == lane, "Window moved to another GPU")
        check((int(r["coat"]), int(r["cloth"]), int(r["active_placements"])) ==
              CONDITIONS[condition], "Unexpected visibility")
        lo, hi = shots[shot]
        check(lo <= frame <= hi and int(r["warmup"]) == int(frame == mid-2), "Warmup or cut")
        key = (mid, condition)
        block = (r["stratum"], lane, shot)
        check(blocks.setdefault(mid, block) == block, "Window changed within a block")
        check(orders[mid].setdefault(order, condition) == condition, "Inconsistent order")
        value = float(r["seconds"])
        check(frame not in cells[key] and math.isfinite(value) and value > 0, "Bad timing")
        cells[key][frame] = value
    check(len(config) == 16 and set(config) == set(blocks), "Incomplete benchmark")
    windows = []
    for mid, (stratum, lane, shot) in sorted(blocks.items()):
        row = dict(window=mid, stratum=stratum, lane=lane, shot=shot)
        for cond in CONDITIONS:
            d = cells[mid, cond]
            check(set(d) == set(range(mid-2, mid+2)), "Missing scored frame or warmup")
            row[cond] = MED([d[f] for f in range(mid-1, mid+2)])
        row["added_s"] = row["full"] - row["bare"]
        row["increase_pct"] = 100 * row["added_s"] / row["bare"]
        windows.append(row)
    for group in ("stratum", "lane"):
        check(len({w[group] for w in windows}) == 4, "Expected four groups")
        for v in {w[group] for w in windows}:
            selected = [w["window"] for w in windows if w[group] == v]
            check(len(selected) == 4, "Unbalanced sampling")
            check(all(set(orders[m]) == {1, 2, 3, 4} for m in selected), "Order columns")
            for k in range(1, 5):
                check({orders[m][k] for m in selected} == set(CONDITIONS), "Position balance")
            pairs = Counter((orders[m][k], orders[m][k+1]) for m in selected for k in range(1, 4))
            check(len(pairs) == 12 and all(a != b for a, b in pairs), "Carryover balance")
    return windows


def stratified_interval(windows, trials=10000):
    """Descriptive resampling interval for this selection of shots."""
    by_type = defaultdict(list)
    for x in windows:
        by_type[x["stratum"]].append(x["increase_pct"])
    rng = random.Random(72)
    values = []
    for _ in range(trials):
        sample = []
        for k in sorted(by_type):
            pool = by_type[k]
            sample.extend(pool[int(len(pool) * rng.random())] for _ in pool)
        values.append(MED(sample))
    return [percentile(values, p) for p in (.025, .975)]


def analyze_fur():
    w = window_medians()
    groups = sorted({r["stratum"] for r in w})
    return dict(windows=len(w), scored=len(w)*12, warmups=len(w)*4,
                condition_medians_s={k: MED(r[k] for r in w) for k in CONDITIONS},
                paired_added_s=MED(r["added_s"] for r in w),
                paired_increase_pct=MED(r["increase_pct"] for r in w),
                resampling_interval_pct=stratified_interval(w),
                minimum_pct=min(x["increase_pct"] for x in w),
                maximum_pct=max(x["increase_pct"] for x in w),
                group_pct={g: MED(r["increase_pct"] for r in w if r["stratum"] == g)
                           for g in groups},
                coat_over_bare_pct=MED(100*(r["coat"]/r["bare"]-1) for r in w),
                cloth_over_bare_pct=MED(100*(r["cloth"]/r["bare"]-1) for r in w),
                full_over_coat_pct=MED(100*(r["full"]/r["coat"]-1) for r in w))


def rounded(obj):
    if isinstance(obj, dict):
        return {str(k): rounded(x) for k, x in obj.items()}
    if isinstance(obj, list):
        return [rounded(x) for x in obj]
    if isinstance(obj, float):
        return round(obj, 6)
    return obj


def report():
    return rounded(dict(score=analyze_parts(), excerpt=check_mix(), render=analyze_frames(),
                        scene=analyze_scene(), ablation=analyze_fur(), stability=analyze_stability()))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="Also check against the saved JSON report")
    ap.add_argument("--json", action="store_true", help="Print the full machine-readable report")
    args = ap.parse_args()
    d = report()
    if args.check:
        check(d == read("results"), "Report changed. Compare --json with data/results.json.")
    if args.json:
        print(json.dumps(d, indent=2, sort_keys=True))
        return
    s, f, h, t = d["score"], d["render"], d["ablation"], d["stability"]
    print(f"Parts      {s['cues']:,} cues, {s['unique_onset_lists']} unique onset lists")
    print(f"Re-entry   sample {s['restart_sample']:,}, frame {s['restart_frame']}, +{s['offset_in_frame']} samples")
    print(f"Tutti      {d['excerpt']['chairs_with_cues']} chairs, {d['excerpt']['cues']} cues in two seconds")
    print(f"Mix test   {d['excerpt']['stereo_frames']:,} stereo frames, "
          f"peak residual {d['excerpt']['peak_difference_24bit_steps']} integer steps")
    print(f"Render     {f['render_wall_s']:.3f} s wall, {f['worker_hours']:.3f} worker h, "
          f"{f['mean_frame_s']:.2f} s per call")
    print(f"Fur        {h['paired_increase_pct']:+.2f}% median across {h['windows']} paired windows")
    print(f"Stability  {f['frame_references']:,} references within cuts, "
          f"{t['settled_delta_drop_pct']:.1f}% smaller residual on sampled masks")
    if args.check:
        print("Matches data/results.json")


if __name__ == "__main__":
    main()

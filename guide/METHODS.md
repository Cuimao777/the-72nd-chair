# Replication notes

[Concert](../README.md) · [中文说明](METHODS.zh-CN.md) · [Player directory](PLAYERS.md) · [Results JSON](../data/results.json)

Run these commands from the repository root with Python 3.10 or newer. No network calls, Blender installation or GPU are needed for this section.

```bash
python tools/reproduce.py --check
python tools/figures.py --check
python -m unittest discover -s tests
```

| What can be checked? | Included input | What is out of scope for the checkout? |
|---|---|---|
| Player identities and synchronization | All 13,657 scheduled cues, seat metadata and sample clock | Reconstructing a studio master from cue pitches |
| Eight-bus null test | Nine lossless stereo files spanning two seconds | Full-length raw mono and mix session files |
| Render timing and hair ablation | 3,534 production rows, 256 experimental rows, four configs | Re-rendering the production scene without the original Blender file |
| Temporal processing | Shot boundaries, actual reference lists, ten measurement windows | Recomputing optical flow and masks from the raw image sequence |

The two-second test reads actual PCM samples. The timing and stability checks re-analyze recorded observations. `python tools/reproduce.py --json` prints the calculated values. The `--check` option compares them with the saved report and fails on drift.

## 1. Track a player across systems

Join [chairs](../data/chairs.csv) and [parts](../data/parts.csv) by `seat`. In [cast](../data/cast.csv), filter `role=player` first and then join `number` to `seat`. The audience uses a separate number space. `tag` is the stable short name. The conductor has no instrumental track.

| Field | Interpretation |
|---|---|
| `sample`, `gate_samples` | Zero-based attack sample and scheduled gate length. Acoustic tails can continue beyond this gate. |
| `frame` | One-based displayed frame containing the attack, computed by flooring. It need not be the closest animation key. |
| `bar`, `tick` | The [timing grid](../data/grid.csv) uses bars 1–48 with ticks 0–16 defining 16 intervals. Some cues lie outside that grid. |
| `pitch_key`, `sound`, `cue_db` | Working pitch reference, articulation or take label, and scheduled gain. Unpitched cues can have an empty pitch field. These values are performance metadata. |
| `source`, `measure` | Annotations retained on individual cues, where available. Blank means no specific tag. The 824 tagged 1857 cues and 694 tagged Sawyer cues are lower bounds on annotated use. |
| `onset_sha256` | SHA-256 of the ordered onset samples in little-endian unsigned 32-bit integers, with repetitions kept. |
| `pcm_s32le_sha256` | SHA-256 of decoded PCM as left-aligned signed 32-bit little-endian words. The web copies use AAC and a fixed monitor gain for solos. |

At 48 kHz and 24 fps one video frame contains 2,000 sample frames. For sample `s` use `f = 1 + s // 2000` and `offset = s % 2000`. Frame `f` covers `[2000(f−1), 2000f)`. Sample 3,939,137 therefore belongs to frame 1,970, 1,137 samples after its start.

The [clock](../data/clock.json) marks the stall at 79.755346 s and the glass re-entry at 82.065346 s. The 2.310-second interval starts at the **stall marker**. Earlier cues have already begun to decay. Seven cues from 72 then precede the first new attack from another chair, harp at sample 4,119,294. The celesta follows 304 samples later.

To inspect a part directly, run [the local player](../tools/serve.py) with `python tools/serve.py`. Open `http://127.0.0.1:8072/?lang=en&seat=72&t=81.75#hall`. Rebuild its index with `python tools/program.py`.

The [level index](../data/levels.csv) contains a base64-encoded vector of 3,534 unsigned bytes per track. Each value is the frame RMS relative to that track’s peak frame RMS, mapped from −54…0 dB to 0…255 and clipped. Brightness shows timing within a track. It cannot tell you which instrument was loudest in the room.

## 2. Verify a real mix

The [two-second example](../examples/tutti) has a [manifest](../examples/tutti/manifest.csv) covering samples `[5,640,000, 5,736,000)`, or 117.500–119.500 s. These are consecutive 48 kHz, 24-bit stereo WAV samples copied from the production session. The hash in this small manifest is over the **three-byte PCM payload**, excluding the WAV header.

1. Check all files have the same start, length, bit depth and channel order.
2. Read each 24-bit word as a signed integer. Keep left and right independent.
3. Add buses 01–08 at unity gain using a wider integer accumulator. Subtract 00, the concert master.
4. Take the maximum absolute difference over both channels. Expected result **0**. Muting a bus or shifting a channel should break the match.

The buses are strings, woodwinds, brass, harp and keys, percussion, glasses, hall response and stage effects. A sum of the solo previews omits the routing, automation and ambience. See [mix metadata](../data/mix.csv), [section automation](../data/automation.csv), [phrase edits](../data/takes.csv) and [solo-camera decisions](../data/solocam.csv).

A null establishes exact reconstruction of this excerpt from these buses. Distinct onset and audio fingerprints establish different performances at the data level. Neither establishes statistical independence or a different synthesis model per player.

<a name="fur"></a>

## 3. Measure the cost of hair

**Question.** On identical camera frames, how much time does enabling the production hair curves add to a render call?

Four NVIDIA RTX PRO 6000 Blackwell Workstation Edition GPUs ran one lane each. The [configurations](../data/fur/runs.json) record Blender 5.3.1, build `6dba84d904e6`, OptiX, native resolution and 384 maximum samples. A lane owns all treatments for its window. The camera, animation, lights, meshes and sampling recipe stay fixed. Only curve visibility changes.

| Treatment | Feline hair | Textiles | Curve objects enabled | Median time across windows |
|---|---|---|---:|---:|
| `bare` | Off | Off | 0 | 23.85 s |
| `cloth` | Off | On | 584 | 28.18 s |
| `coat` | On | Off | 438 | 36.18 s |
| `full` | On | On | 1,022 | 37.07 s |

Feline hair includes head, ear and tail grooms. Textiles include hat brims, pompoms and cuffs. The base meshes remain. The render call includes compositing, denoising and the PNG write. Scene loading, changing visibility, frame selection and subsequent temporal processing are outside the stopwatch. Cycles uses [adaptive sampling](https://docs.blender.org/manual/en/5.3/render/cycles/render_settings/sampling.html), with 40 minimum samples and noise threshold 0.0094.

**Design.** Four portrait, four ensemble, four instrument and four story windows were selected from the edit. An order-balanced four-treatment design rotates each condition through every position in each stratum and lane. Every ordered pair of successive conditions occurs once per stratum. Frame `m−2` warms up the block. Retain `m−1`, `m` and `m+1`. The [raw CSV](../data/fur/times.csv) keeps all 256 rows, including 64 warmups. The production frames are a separate run.

**Estimator.** In each window, take the median render time of the three measured frames for each condition. Then compute `100 × (full / bare − 1)` **within that window**. Take the median of the 16 percentages. This yields **+50.02%**, with individual windows ranging from +18.26% to +81.40%. The median paired increase in seconds is 11.70 s. Dividing the two marginal medians in the table gives a different statistic.

The central 95% interval from 10,000 stratified bootstrap samples is +45.49% to +54.66%. Each draw resamples four complete windows with replacement in each stratum, using seed 72. This summarizes sensitivity to these chosen windows. Adjacent frames are correlated. The set is small and deliberately covers different shots. Do not extrapolate it to the entire movie, unrelated scenes or other GPUs.

The median change from `bare` to `cloth` is +15.91%. From `coat` to `full` it is +2.57%. The baseline matters. Screen coverage, occlusion and adaptive sampling can all change when another group of fibers is present. This test records the combined effect and cannot attribute the difference to a single kernel.

## 4. Read the production clock

Production ran on 24 December 2026 from approximately 12:32:58.839 to 17:58:41.355 UTC. The [frame ledger](../data/frames.csv) uses relative seconds to keep the record portable.

- **Wall time** = latest finish − earliest inferred start. Each start is `finish_s − render_s`. Result 19,542.517 s.
- **Worker time** = sum of render calls / 3,600. Result 38.9235 worker hours. This is elapsed time inside the measured calls, including file I/O.
- **Cadence** = wall time / 3,534. Result 5.53 s per completed frame across the farm. The mean single call takes 39.65 s.
- **P95** uses linear interpolation at position `0.95 × (n−1)` in the sorted durations. Result 48.33 s.

GPUs 0–3 joined later and worked backwards. Device numbers are local to the production ledger. The separate experiment uses `lane` to identify groups of windows assigned to a worker.

## 5. Check motion references at a cut

Each [shot](../data/shots.csv) covers inclusive endpoints `[a,b]`. For frame `n` the actual references must equal every frame in `[max(a,n−2),min(b,n+2)]` except `n` itself. For example, shot 39 ends at 1,992. Its final frame can reference only 1,990 and 1,991. Frame 1,993 begins shot 40 and uses 1,994 and 1,995.

The [stability sample](../data/stability.csv) contains ten nine-frame windows. Of 12 candidate windows, two had fewer than 2,000 eligible pixel observations. Each retained window contributes seven interior frames. A mask selects small projected heads and excludes overlays, clipped lights, strong edges and unreliable matches. The raw trajectories and mask are reused for all three versions.

- `delta` is the mean absolute difference between current luma and the mean of its two motion-aligned neighbours.
- `detail` is the mean absolute departure of luma from its Gaussian blur at σ = 1.43 px. It is a high-frequency proxy, sensitive to both texture and noise.
- Average each metric using the `pixels` weights across windows, on an 8-bit luma scale. There are 13,785,183 eligible pixel observations. These are repeated observations of related images.

| Stage | Temporal residual ↓ | High-frequency proxy |
|---|---:|---:|
| Cycles output | 2.7153 | 4.7507 |
| After temporal cleanup | 1.5633 | 4.5121 |
| Encoded film | 1.7151 | 4.5431 |

The residual falls by 42.4% before encoding and 36.8% after encoding, relative to the raw images. Real motion and changing light also affect the residual. The public tables support arithmetic checks and the cut audit, while the original masks and raw frames are needed to remeasure the pixels.

## Optional · Original session required

The full production file is separate from this repository. With a matching scene, use a **fresh output directory** for each run. Blender scripts never save changes to the scene. The extraction step writes 81 embedded audio files. Only the full audio check needs the packages in `requirements-audio.txt`.

```bash
blender -b --factory-startup --disable-autoexec The-72nd-Chair.blend --python-exit-code 1 --python experiments/census.py -- --check data/scene.json --extract runs/audio
python -m pip install -r requirements-audio.txt
python tools/verify_audio.py runs/audio
blender -b --factory-startup --disable-autoexec The-72nd-Chair.blend --python-exit-code 1 --python experiments/fur_cost.py -- --only 54 --out runs/frame54 --device OPTIX
```

The last command renders 16 images. For a quick wiring check, add `--smoke` and use a different folder. Its quarter-size, two-sample output is excluded from all timings. To repeat the full design, omit `--only 54`. For parallel execution, assign one `--lane` from 0 through 3 and a different output directory to each visible GPU. Use `--index` to select a device where several are visible. Record the actual hardware, build and settings with the results.

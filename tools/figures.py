"""Regenerate the three README figures and the bilingual, playable seat directory."""
from __future__ import annotations

import argparse
import statistics
from collections import defaultdict
from html import escape
from itertools import groupby

from reproduce import ROOT, RATE, FRAMES, STEP, rows, window_medians, analyze_frames

GUIDE = ROOT / "guide"
LINK = "https://cuimao777.github.io/the-72nd-chair/"
NAVY, PANEL, LINE = "#08191e", "#10282d", "#2c464a"
GOLD, AQUA, WHITE, MUTED = "#f6ce89", "#86e1d3", "#fff5df", "#aec6c6"
PALETTE = (GOLD, AQUA, "#ff9380", "#c6bbff", "#8bcaff", "#fbf4b9")
FONT = "Arial, Helvetica, Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif"


class Plot:
    def __init__(self, h, number, title, meta):
        self.xml = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1240 {h}" '
                    f'width="1240" height="{h}" role="img" aria-label="{escape(title)}">',
                    f'<title>{escape(title)}</title>',
                    f'<rect width="1240" height="{h}" rx="20" fill="{NAVY}"/>']
        self.text(43, 46, number, 17, GOLD, weight=700)
        self.text(1197, 46, meta, 17, MUTED, end="end")
        self.text(43, 93, title, 33, WHITE, weight=700)

    def text(self, x, y, text, size=18, fill=WHITE, end="start", weight=400):
        self.xml.append(f'<text x="{x:g}" y="{y:g}" fill="{fill}" font-family="{FONT}" '
                        f'font-size="{size}" text-anchor="{end}" font-weight="{weight}">'
                        f'{escape(str(text))}</text>')

    def rect(self, x, y, w, h, fill, rx=0):
        self.xml.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" '
                        f'rx="{rx}" fill="{fill}"/>')

    def path(self, d, stroke, width, extra=""):
        self.xml.append(f'<path d="{d}" fill="none" stroke="{stroke}" '
                        f'stroke-width="{width}" {extra}/>')

    def end(self):
        return "\n".join(self.xml + ["</svg>"]) + "\n"


def parts():
    """One row per chair. Keep the gate length, except for a minimum visible subpixel."""
    p = Plot(784, "01     /     ORCHESTRATION    ·    配器",
             "72 parts on one clock   /   72 席演奏时间图", "13,657 CUES     ·     147.25 s")
    grouped = defaultdict(list)
    for v in rows("parts"):
        grouped[int(v["seat"])].append((int(v["sample"]), int(v["gate_samples"])))
    scale, x0 = 902 / (STEP * FRAMES), 292
    def x(t):
        return x0 + scale * t * RATE
    labels = [(1, 12, "Violin I   一提", 0), (13, 22, "Violin II   二提", 0),
              (23, 30, "Viola   中提琴", 0), (31, 37, "Cello   大提琴", 0),
              (38, 42, "Bass   低音提琴", 0), (43, 52, "Winds   木管", 1),
              (53, 65, "Brass   铜管", 2), (66, 67, "Harp + keys   竖琴与钢片琴", 3),
              (68, 71, "Percussion   打击乐", 4), (72, 72, "Crystal   水晶杯", 5)]
    for sec in (0, 30, 60, 90, 120, 147.25):
        p.text(x(sec), 137, "%02d:%02d" % (sec//60, sec%60), 16, MUTED, "end" if sec>140 else "middle")
        p.path(f"M{x(sec):.1f} 147V705", LINE, 1)
    y = 153
    for lo, hi, name, color in labels:
        height = max(25, (hi-lo+1)*6.3)
        p.text(43, y+height/2+6, f"{lo:02}–{hi:02}" if lo != hi else "72", 16, MUTED)
        p.text(106, y+height/2+6, name, 17 if lo != 66 else 16, PALETTE[color], weight=600)
        for n in range(lo, hi+1):
            d = []
            cy = y + height*(n-lo+.5)/(hi-lo+1)
            for start, gate in grouped[n]:
                d.append(f"M{x0+start*scale:.1f} {cy:.1f}h{max(.65,gate*scale):.1f}")
            p.path("".join(d), PALETTE[color], 5.5 if lo>65 else 4.35)
        y += height + 8
    for sec, note, anchor in ((4.64, "01   Opening · 开场", "start"),
                              (82.065346, "02   Crystal · 水晶杯", "middle"),
                              (117.51169, "03   Tutti · 齐奏", "start")):
        p.path(f"M{x(sec):.2f} 146V725", WHITE, 1.3, 'stroke-dasharray="4 5" opacity=".75"')
        p.text(x(sec), 752, note, 17, WHITE, anchor)
    p.text(43, 752, "CHAIR   /   席号", 16, MUTED)
    return p.end()


def fur():
    p = Plot(510, "02     /     CYCLES    ·    毛发开销",
             "Frame time with all fibers   /   开启全部毛发的耗时增幅", "16 WINDOWS     ·     192 TIMED FRAMES")
    p.text(43, 132, "Same view, all hair curves hidden = 0%     /     同机位关闭毛发曲线为基准", 18, MUTED)
    data = window_medians()
    mid = statistics.median(v["increase_pct"] for v in data)
    def x(v):
        return 298 + v * 8.4
    for percent in range(0, 91, 15):
        p.text(x(percent), 181, f"{percent}%", 17, MUTED, "middle")
        p.path(f"M{x(percent):g} 193V421", LINE, 1.2)
    p.text(1196, 181, "Median   中位数", 16, MUTED, "end")
    groups = [("portrait", "Portrait   角色特写"), ("instrument", "Instrument   乐器"),
              ("ensemble", "Ensemble   全团"), ("story", "Story   叙事镜头")]
    for k, (group, label) in enumerate(groups):
        y = 221+57*k
        v = sorted(r["increase_pct"] for r in data if r["stratum"] == group)
        p.text(43, y+7, label, 21, WHITE)
        p.path(f"M{x(v[0]):.1f} {y}H{x(v[-1]):.1f}", "#598b8b", 3)
        # Four dots are jittered vertically so nearly identical windows are visible.
        for i, value in enumerate(v):
            cy = y + (-7 if i % 2 == 0 else 7)
            p.xml.append(f'<circle cx="{x(value):.1f}" cy="{cy}" r="6.8" fill="{AQUA}"/>')
        m = x(statistics.median(v))
        p.path(f"M{m:g} {y-16}v32", GOLD, 4)
        p.text(1196, y+7, f"+{statistics.median(v):.1f}%", 23, GOLD, "end", 700)
    p.path(f"M{x(mid):.1f} 193V430", WHITE, 1.3, 'stroke-dasharray="5 6"')
    p.text(43, 475, "●  One window   一个镜头窗口", 18, AQUA)
    p.text(1196, 475, f"Overall median   /   全部窗口中位数     +{mid:.1f}%", 21, GOLD, "end", 700)
    return p.end()


def farm():
    frames, summary = rows("frames"), analyze_frames()
    p = Plot(542, "03     /     PRODUCTION    ·    终版渲染",
             "Eight GPUs, staggered starts   /   八卡分批加入", "3,534 FRAMES     ·     OPTIX")
    x0, width = 161, 918
    span = summary["render_wall_s"]
    def x(seconds):
        return x0+width*seconds/span
    for hour in range(6):
        start = x(3600*hour)
        p.text(start, 140, f"{hour} h", 16, MUTED, "middle")
        p.path(f"M{start:.2f} 152V454", LINE, 1)
    p.text(1195, 140, "Frames   帧", 16, MUTED, "end")
    hues = ("#4d9fa1", "#84dace", "#f5cc85", "#f29979")
    strokes = defaultdict(list)
    for i in range(8):
        y = 174+i*37
        p.text(43, y+6, "GPU  "+str(i), 18, WHITE)
        p.rect(x0, y-10, width, 20, PANEL)
        p.text(1195, y+6, summary["gpu"][i]["frames"], 19, WHITE, "end", 600)
    for row in frames:
        elapsed, finish = float(row["render_s"]), float(row["finish_s"])
        y = 174+int(row["gpu"])*37
        ix = sum(elapsed >= bound for bound in (35, 40, 45))
        strokes[ix].append(f"M{x(finish-elapsed):.2f} {y}H{x(finish):.2f}")
    for i, label in enumerate(("<35 s", "35–40 s", "40–45 s", "≥45 s")):
        p.path("".join(strokes[i]), hues[i], 20)
        p.rect(43+i*158, 490, 19, 19, hues[i], 3)
        p.text(72+i*158, 506, label, 17, WHITE)
    h, rem = divmod(round(span), 3600)
    m, s = divmod(rem, 60)
    p.text(1195, 506, f"Wall time   总用时     {h} h {m} min {s} s", 20, GOLD, "end", 700)
    return p.end()


def playbill():
    md = ["# The orchestra · 72 席点听册", "",
          "[English](../README.md) · [简体中文](../README.zh-CN.md) · "
          f"[▶ Listening room / 听音室]({LINK})", "",
          "Choose a portrait to open the solo just before its first cue, then press **▶**. "
          "The time column jumps to the same moment in the concert mix. Pan is the source "
          "placement from −1 (left) to +1 (right). Solo files are mono.", "",
          "点头像进入这位乐手第一次起音前的独听位置，再按 **▶**。点时间则在同一位置听全团。"
          "表中声像是合奏混音时的初始位置，−1 为最左，+1 为最右。独听文件为单声道。", ""]
    families = ["Strings · 弦乐", "Woodwinds · 木管", "Brass · 铜管", "Harp & celesta · 竖琴与钢片琴",
                "Percussion · 打击乐", "Crystal glasses · 水晶杯"]
    for family, group in groupby(rows("chairs"), key=lambda c: int(c["bus"])):
        md.extend(["## " + families[family-1], "",
                   "| Solo · 独听 | Chair · 席号 | Part · 分谱 | First cue · 合奏 | Cues · 起音 | Pan · 声像 |",
                   "|:---:|---|---|---:|---:|---:|"])
        for r in group:
            n = int(r["seat"])
            t = int(r["first_sample"])/RATE
            mark = f"{int(t//60):02}:{t%60:06.3f}"
            pre = f"{max(0,t-.30):.3f}"
            name = r["instrument"]+" · "+r["instrument_zh"]
            if n < 66:
                name += " "+r["desk"]
            img = f'<img src="../docs/faces/{n:02}.webp" alt="Solo {n:02}" width="64">'
            md.append(f'| [{img}]({LINK}?seat={n}&t={pre}#hall) | **{n:02}**  `{r["tag"]}` '
                      f'| [{name}]({LINK}?seat={n}&t={pre}#hall) | [{mark}]({LINK}?t={pre}#hall) '
                      f'| {r["events"]} | {float(r["pan"]):+.3f} |')
        md.append("")
    md += ["[Source table / 席位表](../data/chairs.csv) · [Cue log / 演奏记录](../data/parts.csv)"]
    return "\n".join(md) + "\n"


def generate():
    result = {GUIDE / "PLAYERS.md": playbill()}
    for name, fn in (("parts", parts), ("fur", fur), ("farm", farm)):
        result[GUIDE / "images" / (name+".svg")] = fn()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for path, content in generate().items():
        if args.check:
            if path.read_text(encoding="utf8") != content:
                raise SystemExit(f"Stale figure or table: {path.name}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf8", newline="\n")
    print("Seat directory and three figures verified." if args.check else "Wrote seat directory and figures.")

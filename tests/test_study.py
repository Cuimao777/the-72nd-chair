"""Offline regression checks for the concert article and the files it cites."""

import re
import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import figures
import program
import reproduce as study


class Timing(unittest.TestCase):
    def test_first_and_last_samples(self):
        self.assertEqual([study.frame_at(x) for x in (0, 1999, 2000, 7067999)],
                         [1, 1, 2, 3534])
        for bad in (-1, 7068000):
            with self.assertRaises(ValueError):
                study.frame_at(bad)

    def test_glasses_then_harp(self):
        d = study.analyze_parts()
        self.assertEqual((d["restart_sample"], d["restart_frame"], d["offset_in_frame"]),
                         (3939137, 1970, 1137))
        self.assertEqual((d["solo_attacks_before_next_chair"], d["next_chair"],
                          d["next_chair_sample"]), (7, 66, 4119294))
        self.assertEqual(d["second_attack_difference_samples"], 424)

    def test_cadenza_and_tutti_cue_counts(self):
        cues = study.rows("parts")
        solo = [e for e in cues if 2177683 <= int(e["sample"]) < 2177683 + 507840]
        self.assertEqual(len(solo), 1)
        self.assertEqual([solo[0][k] for k in ("seat", "cue", "sound", "gate_samples")],
                         ["1", "104", "cadenza", "507840"])
        tutti = [int(e["seat"]) for e in cues if 5640000 <= int(e["sample"]) < 5736000]
        self.assertEqual((len(tutti), len(set(tutti)), tutti.count(22), tutti.count(65)),
                         (392, 72, 15, 1))

    def test_cut_and_short_shots(self):
        shots = study.boundaries()
        self.assertEqual(study.neighbors(1992, *shots[39]), [1990, 1991])
        self.assertEqual(study.neighbors(1993, *shots[40]), [1994, 1995])
        self.assertEqual(study.neighbors(7, 7, 7), [])


class Audio(unittest.TestCase):
    def test_signed_24_bit_limits(self):
        b = bytes.fromhex("000000 ffff7f 000080 ffffff")
        self.assertEqual(study.pcm24(b), [0, 8388607, -8388608, -1])
        with self.assertRaises(ValueError):
            study.pcm24(b[:-1])

    def test_null_detects_single_step_in_right_channel(self):
        buses = [[2, -1] for _ in range(8)]
        self.assertEqual(study.null_peak([16, -8], buses), 0)
        buses[2][1] += 1
        self.assertEqual(study.null_peak([16, -8], buses), 1)

    def test_reject_missing_or_short_bus(self):
        buses = [[1, 1] for _ in range(8)]
        for bad in (buses[:-1], buses[:-1] + [[0]]):
            with self.assertRaises(ValueError):
                study.null_peak([8, 8], bad)


class Benchmark(unittest.TestCase):
    def test_discard_warmups(self):
        rows = study.rows("fur/times")
        reference = study.window_medians(rows)
        for r in rows:
            if int(r["warmup"]):
                r["seconds"] = "9999"
        self.assertEqual(study.window_medians(rows), reference)

    def test_incomplete_or_duplicate_block(self):
        rows = study.rows("fur/times")
        for bad in (rows[:-1], rows + [rows[-1]]):
            with self.assertRaises(ValueError):
                study.window_medians(bad)

    def test_reject_wrong_device_or_condition(self):
        rows = study.rows("fur/times")
        for key in ("lane", "active_placements", "order"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                study.window_medians([{**rows[0], key: "9999"}] + rows[1:])

    def test_reproduce_entire_report_including_audio(self):
        self.assertEqual(study.report(), study.read("results"))


class Publication(unittest.TestCase):
    def test_audio_example_table(self):
        body = (study.AUDIO / "README.md").read_text("utf8")
        excerpt = study.read("results")["excerpt"]
        for n, peak in enumerate(excerpt["sample_peaks_dbfs"]):
            row, = (s for s in body.splitlines() if s.startswith(f"| [{n:02}]"))
            self.assertIn(f"{peak:.2f} dBFS".replace("-", "−"), row)
            if 1 <= n <= 6:
                self.assertIn(f" | {excerpt['cues_by_bus'][str(n)]} | ", row)

    def test_player_index_and_assets(self):
        docs = ROOT / "docs"
        self.assertEqual(program.index(), (docs / "program.js").read_text("utf8").strip())
        for n in range(73):
            for folder, ext in [("audio", "m4a"), ("faces", "webp")]:
                self.assertGreater((docs / folder / f"{n:02}.{ext}").stat().st_size, 0)

    def test_figures_are_current_and_well_formed(self):
        for path, content in figures.generate().items():
            self.assertEqual(path.read_text("utf8"), content, path.name)
            if path.suffix == ".svg":
                self.assertEqual(ElementTree.fromstring(content).tag,
                                 "{http://www.w3.org/2000/svg}svg")

    def test_playbill_links_match_performer_and_first_entrance(self):
        lines = [x for x in figures.playbill().splitlines() if '<img src=' in x]
        self.assertEqual(len(lines), 72)
        for n, (line, r) in enumerate(zip(lines, study.rows("chairs")), 1):
            self.assertIn(f'faces/{n:02}.webp', line)
            urls = re.findall(r"\]\((https://[^)]+)\)", line)
            self.assertEqual(len(urls), 3)
            for i, url in enumerate(urls):
                link = urlsplit(url)
                self.assertEqual(link.fragment, "hall")
                params = parse_qs(link.query)
                self.assertEqual(params.get("seat"), [str(n)] if i < 2 else None)
                expected = max(0, int(r["first_sample"]) / study.RATE - .3)
                self.assertAlmostEqual(float(params["t"][0]), expected, delta=.000501)

    def test_article_links_and_images(self):
        pages = [*ROOT.glob("README*.md"), *(ROOT / "guide").glob("*.md"),
                 *(ROOT / "examples").rglob("README*.md")]
        self.assertGreaterEqual(len(pages), 5)
        html = (ROOT / "docs/index.html").read_text("utf8")
        for page in pages:
            body = page.read_text("utf8")
            for url in re.findall(r'(?:\]\(|<img src=")([^\)"]+)', body):
                link = urlsplit(url)
                if link.scheme:
                    if url.startswith(figures.LINK):
                        if link.fragment:
                            self.assertIn(f'id="{link.fragment}"', html)
                        params = parse_qs(link.query)
                        self.assertIn(int(params.get("seat", ["1"])[0]), range(1, 73))
                        self.assertTrue(0 <= float(params.get("t", ["0"])[0]) < 147.25)
                    continue
                target = (page.parent / unquote(link.path)).resolve() if link.path else page
                self.assertTrue(target.is_relative_to(ROOT) and target.exists(), (page, url))
                if link.fragment:
                    self.assertIn(f'name="{link.fragment}"', target.read_text("utf8"))


if __name__ == "__main__":
    unittest.main()

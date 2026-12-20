#!/usr/bin/env python3
"""复测干支底稿、排盘边界和报告自检。"""

from collections import Counter
from importlib.util import find_spec
from itertools import combinations
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import bazi
from calendar_bazi import calculate_pillars, clock_fields
from check_report import audit_report


SCRIPTS = Path(__file__).resolve().parent
EXAMPLE = SCRIPTS.parent / "references" / "worked-example.md"
MONTH_CHART = "壬子 戊申 甲辰 庚午"
COMPETING_CHART = "乙酉 甲申 甲寅 己巳"


def find_pair(facts, first, second):
    return next(pair for pair in facts["pairs"] if pair["positions"] == sorted((first, second)))


def candidate_names(pair):
    return {candidate["kind"] for candidate in pair["candidates"]}


def run_script(script, *args, input_text=None, env=None, python_options=()):
    return subprocess.run(
        [sys.executable, "-B", *python_options, str(SCRIPTS / script), *args],
        input=input_text, capture_output=True, encoding="utf-8", env=env, timeout=20,
    )


class PillarFactsTests(unittest.TestCase):
    def test_ten_gods_for_all_stems_and_polarities(self):
        expected = (
            "比肩 劫财 食神 伤官 偏财 正财 七杀 正官 偏印 正印",
            "劫财 比肩 伤官 食神 正财 偏财 正官 七杀 正印 偏印",
            "偏印 正印 比肩 劫财 食神 伤官 偏财 正财 七杀 正官",
            "正印 偏印 劫财 比肩 伤官 食神 正财 偏财 正官 七杀",
            "七杀 正官 偏印 正印 比肩 劫财 食神 伤官 偏财 正财",
            "正官 七杀 正印 偏印 劫财 比肩 伤官 食神 正财 偏财",
            "偏财 正财 七杀 正官 偏印 正印 比肩 劫财 食神 伤官",
            "正财 偏财 正官 七杀 正印 偏印 劫财 比肩 伤官 食神",
            "食神 伤官 偏财 正财 七杀 正官 偏印 正印 比肩 劫财",
            "伤官 食神 正财 偏财 正官 七杀 正印 偏印 劫财 比肩",
        )
        for day, line in zip("甲乙丙丁戊己庚辛壬癸", expected):
            with self.subTest(day=day):
                self.assertEqual([bazi.ten_god(day, other) for other in "甲乙丙丁戊己庚辛壬癸"], line.split())

    def test_twelve_hidden_stem_sequences(self):
        self.assertEqual(bazi.HIDDEN, {
            "子": "癸", "丑": "己癸辛", "寅": "甲丙戊", "卯": "乙", "辰": "戊乙癸", "巳": "丙庚戊",
            "午": "丁己", "未": "己丁乙", "申": "庚壬戊", "酉": "辛", "戌": "戊辛丁", "亥": "壬甲",
        })

    def test_month_center_and_unique_pair_coverage(self):
        facts = bazi.build_chart(MONTH_CHART)
        pairs = [tuple(pair["positions"]) for pair in facts["pairs"]]
        self.assertEqual(list(facts["positions"]), list(range(1, 9)))
        self.assertEqual(pairs[:7], [(1, 6), (2, 6), (3, 6), (4, 6), (5, 6), (6, 7), (6, 8)])
        self.assertEqual(Counter(pairs), Counter(combinations(range(1, 9), 2)))
        self.assertEqual(Counter(pair["type"] for pair in facts["pairs"]),
                         {"天干—天干": 6, "天干—地支": 16, "地支—地支": 6})

    def test_hidden_stem_positions_and_roots_are_not_merged(self):
        facts = bazi.build_chart(MONTH_CHART)
        self.assertEqual(facts["positions"][6]["hidden"], [
            {"stem": "庚", "qi": "本气", "ten_god": "七杀", "exposed_at": [4]},
            {"stem": "壬", "qi": "中气", "ten_god": "偏印", "exposed_at": [1]},
            {"stem": "戊", "qi": "余气", "ten_god": "偏财", "exposed_at": [2]},
        ])
        self.assertEqual(find_pair(facts, 1, 5)["same_element_roots"], ["癸"])
        self.assertEqual(find_pair(facts, 1, 5)["exact_roots"], [])
        self.assertEqual(find_pair(facts, 1, 6)["exact_roots"], ["壬"])
        self.assertEqual(find_pair(facts, 3, 7)["same_element_roots"], ["乙"])
        self.assertEqual(find_pair(facts, 3, 6)["exact_roots"], [])
        self.assertEqual(facts["positions"][5]["polarity"], "阳")
        self.assertEqual(facts["positions"][5]["hidden"][0]["ten_god"], "正印")

    def test_generative_and_controlling_directions_and_overlays(self):
        facts = bazi.build_chart(MONTH_CHART)
        self.assertEqual(find_pair(facts, 1, 2)["element_relation"], {"kind": "克", "positions": [2, 1]})
        self.assertEqual(find_pair(facts, 1, 4)["element_relation"], {"kind": "生", "positions": [4, 1]})
        month_day_pair = find_pair(facts, 3, 6)
        hidden = {item["stem"]: item["relation"] for item in month_day_pair["hidden_relations"]}
        self.assertEqual(hidden["壬"], {"kind": "生", "positions": [6, 3]})
        self.assertEqual(hidden["戊"], {"kind": "克", "positions": [3, 6]})
        self.assertIn("盖头", candidate_names(find_pair(facts, 3, 7)))
        self.assertIn("截脚", candidate_names(find_pair(facts, 4, 8)))
        self.assertNotIn("盖头", candidate_names(find_pair(facts, 3, 6)))

    def test_growth_stages_with_yin_reverse_and_earth_convention(self):
        yang = bazi.build_chart(MONTH_CHART)
        yin = bazi.build_chart("乙酉 甲申 乙巳 壬午")
        self.assertEqual(find_pair(yang, 4, 6)["growth_stage"], "临官")
        self.assertEqual(find_pair(yang, 2, 8)["growth_stage"], "帝旺")
        self.assertEqual(find_pair(yin, 3, 8)["growth_stage"], "长生")
        self.assertEqual(find_pair(yin, 3, 7)["growth_stage"], "沐浴")

    def test_competing_stem_combinations_remain_positional(self):
        facts = bazi.build_chart(COMPETING_CHART)
        self.assertEqual(facts["positions"][7]["hidden"][0]["exposed_at"], [2, 3])
        self.assertEqual(facts["positions"][2]["ten_god"], "比肩")
        self.assertEqual(facts["positions"][3]["ten_god"], "日主")
        self.assertEqual(find_pair(facts, 3, 4)["location"], "相邻柱")
        self.assertEqual(find_pair(facts, 2, 4)["location"], "隔一柱")
        self.assertIn({"kind": "争合", "pivot": 4, "positions": [2, 3, 4]}, facts["groups"])

    def test_pillars_parse_and_reject_impossible_pillars(self):
        expected = ("壬子", "戊申", "甲辰", "庚午")
        for value in (MONTH_CHART, "壬子戊申甲辰庚午", "壬子，戊申/甲辰、庚午"):
            self.assertEqual(bazi.parse_pillars(value), expected)
        for value in ("", "壬子 戊申 甲辰", "子壬 戊申 甲辰 庚午", "壬子 戊申 甲丑 庚午"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                bazi.parse_pillars(value)

    def test_calendrical_checks_preserve_hypothetical_chart(self):
        mismatched = bazi.build_chart("壬子 庚申 甲辰 壬午")
        self.assertEqual(len(mismatched["input_checks"]), 2)
        self.assertEqual(len(mismatched["pairs"]), 28)
        self.assertEqual(bazi.build_chart(MONTH_CHART)["input_checks"], [])
        night_zi = bazi.build_chart("甲辰 壬申 癸卯 甲子")
        self.assertIn("次日子时", night_zi["input_checks"][0])


class CombinationTests(unittest.TestCase):
    def test_all_five_stem_combinations_keep_original_elements(self):
        for first, second, element in ("甲己土", "乙庚金", "丙辛水", "丁壬木", "戊癸火"):
            with self.subTest(first=first):
                for chars in (first + second, second + first):
                    chart = {i: {"char": char, "element": bazi.STEM_ELEMENTS[char]}
                             for i, char in enumerate(chars, 1)}
                    pair = bazi.make_pair(1, 2, chart)
                    self.assertEqual(pair["candidates"], [{"kind": "五合", "elements": [element]}])
                    self.assertEqual(pair["chars"], list(chars))

    def test_six_clash_harm_and_break_sets(self):
        families = {
            "六冲": ("子午", "丑未", "寅申", "卯酉", "辰戌", "巳亥"),
            "六害": ("子未", "丑午", "寅巳", "卯辰", "申亥", "酉戌"),
            "六破": ("子酉", "丑辰", "寅亥", "卯午", "巳申", "未戌"),
        }
        for name, members in families.items():
            with self.subTest(name=name):
                found = set()
                for a, b in combinations(bazi.BRANCHES, 2):
                    if any(item["kind"] == name for item in bazi.branch_candidates(5, 6, a, b)):
                        found.add(frozenset((a, b)))
                self.assertEqual(found, {frozenset(pair) for pair in members})

    def test_each_liuhe_direction_and_wu_wei_variants(self):
        for first, second, *elements in ("子丑土", "寅亥木", "卯戌火", "辰酉金", "巳申水", "午未火土"):
            with self.subTest(first=first):
                candidates = bazi.branch_candidates(5, 6, second, first)
                liuhe = next(item for item in candidates if item["kind"] == "六合")
                self.assertEqual(set(liuhe["elements"]), set(elements))

    def test_full_partial_and_arch_combinations_with_a_clash(self):
        facts = bazi.build_chart(MONTH_CHART)
        self.assertIn({"kind": "三合", "pattern": "申子辰", "positions": [5, 6, 7],
                       "description": {"合会方向": "水"}}, facts["groups"])
        self.assertIn("半合", candidate_names(find_pair(facts, 5, 6)))
        self.assertIn("拱合", candidate_names(find_pair(facts, 6, 7)))
        self.assertIn("半合", candidate_names(find_pair(facts, 5, 7)))
        self.assertIn("六冲", candidate_names(find_pair(facts, 5, 8)))
        self.assertEqual(find_pair(facts, 6, 8)["candidates"], [])

    def test_missing_center_does_not_create_a_full_group(self):
        facts = bazi.build_chart("庚辰 甲申 甲寅 丁卯")
        self.assertIn("拱合", candidate_names(find_pair(facts, 5, 6)))
        self.assertFalse(any(group["pattern"] == "申子辰" for group in facts["groups"]))

    def test_punishment_partners_directions_and_competing_relations(self):
        facts = bazi.build_chart(COMPETING_CHART)
        pair = find_pair(facts, 6, 8)
        self.assertEqual(candidate_names(pair), {"六合", "六破", "三刑之一"})
        self.assertEqual([item["positions"] for item in pair["candidates"] if item["kind"] == "三刑之一"], [[8, 6]])
        self.assertEqual(candidate_names(find_pair(facts, 6, 7)), {"六冲", "三刑之一"})
        self.assertEqual(candidate_names(find_pair(facts, 7, 8)), {"六害", "三刑之一"})
        self.assertTrue(any(item["kind"] == "三刑" and item["positions"] == [6, 7, 8] for item in facts["groups"]))
        self.assertIn({"kind": "子卯刑"}, bazi.branch_candidates(5, 6, "卯", "子"))
        earth_cycle = bazi.branch_candidates(5, 6, "未", "丑")
        self.assertIn({"kind": "三刑之一", "positions": [5, 6], "school_dependent": True}, earth_cycle)

    def test_triple_meeting_and_repeated_centers(self):
        meeting = bazi.build_chart("壬寅 癸卯 甲辰 庚午")
        self.assertIn({"kind": "三会", "pattern": "寅卯辰", "positions": [5, 6, 7],
                       "description": {"合会方向": "木"}}, meeting["groups"])
        repeated = bazi.build_chart("庚申 戊子 甲子 戊辰")
        triples = [group["positions"] for group in repeated["groups"] if group["kind"] == "三合"]
        self.assertEqual(triples, [[5, 6, 8], [5, 7, 8]])

    def test_repeated_branches_keep_all_self_punishment_pairs(self):
        facts = bazi.build_chart("戊辰 丙辰 戊辰 丙辰")
        self.assertEqual(sum("自刑" in candidate_names(pair) for pair in facts["pairs"]), 6)
        self.assertEqual(facts["positions"][6]["hidden"][0]["exposed_at"], [1, 3])
        self.assertEqual(bazi.branch_candidates(5, 6, "寅", "寅"), [])

    def test_summer_water_has_a_separate_root_and_source_despite_clashes(self):
        facts = bazi.build_chart("壬子 丙午 丙申 庚寅")
        self.assertEqual(facts["season"], "夏")
        self.assertEqual(find_pair(facts, 1, 5)["same_element_roots"], ["癸"])
        self.assertEqual(find_pair(facts, 1, 7)["exact_roots"], ["壬"])
        self.assertEqual(find_pair(facts, 4, 7)["exact_roots"], ["庚"])
        self.assertIn("半合", candidate_names(find_pair(facts, 5, 7)))
        for first, second in ((5, 6), (7, 8)):
            self.assertIn("六冲", candidate_names(find_pair(facts, first, second)))

    def test_winter_both_fire_stems_have_roots_and_a_partly_clashed_seat(self):
        facts = bazi.build_chart("甲寅 丙子 甲午 丙寅")
        self.assertEqual(facts["season"], "冬")
        for stem in (2, 4):
            for branch in (5, 8):
                self.assertEqual(find_pair(facts, stem, branch)["exact_roots"], ["丙"])
        self.assertIn("六冲", candidate_names(find_pair(facts, 6, 7)))
        for first, second in ((5, 7), (7, 8)):
            self.assertIn("半合", candidate_names(find_pair(facts, first, second)))
        self.assertFalse(facts["groups"])


class CliAndReportTests(unittest.TestCase):
    def setUp(self):
        self.report = EXAMPLE.read_text(encoding="utf-8")
        self.pillars = bazi.parse_pillars(MONTH_CHART)

    def test_cli_json_preserves_unicode_and_complete_counts(self):
        process = run_script("bazi.py", "--pillars", MONTH_CHART, "--format", "json")
        self.assertEqual(process.returncode, 0, process.stderr)
        facts = json.loads(process.stdout)
        self.assertEqual(len(facts["pairs"]), 28)
        self.assertEqual(facts["positions"]["6"]["char"], "申")

    def test_cli_markdown_outputs_month_rows_in_order(self):
        process = run_script("bazi.py", "--pillars", MONTH_CHART)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertLess(process.stdout.index("| 6↔4 |"), process.stdout.index("| 6↔5 |"))
        self.assertIn("三合，5子、6申、7辰", process.stdout)

    def test_optional_dependency_does_not_block_pillars(self):
        env = dict(os.environ, PYTHONPATH="")
        plain = run_script("bazi.py", "--pillars", MONTH_CHART, python_options=("-S",), env=env)
        self.assertEqual(plain.returncode, 0, plain.stderr)
        birth = run_script("bazi.py", "--birth", "2024-08-07T08:15+08:00", python_options=("-S",), env=env)
        self.assertEqual(birth.returncode, 2)
        self.assertIn("requirements-calendar.txt", birth.stderr)
        self.assertNotIn("Traceback", birth.stderr)

    def test_report_cli_checks_real_worked_example(self):
        process = run_script("check_report.py", "--pillars", MONTH_CHART, str(EXAMPLE))
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertIn("28 对位置", process.stdout)

    def test_report_rejects_missing_row_even_if_seen_in_a_code_fence(self):
        row = next(line for line in self.report.splitlines() if line.startswith("| 6↔4 |"))
        incomplete = self.report.replace(row, "```md\n" + row + "\n```", 1)
        process = run_script("check_report.py", "--pillars", MONTH_CHART, "-", input_text=incomplete)
        self.assertEqual(process.returncode, 1)
        self.assertIn("缺少位置对 6↔4", process.stdout)

    def test_report_detects_reversed_rows_and_missing_glyph(self):
        row = next(line for line in self.report.splitlines() if line.startswith("| 6↔4 |"))
        corrupted = self.report.replace(row, row.replace("6↔4", "4↔6").replace("庚", "辛"), 1)
        issues = "\n".join(audit_report(corrupted, self.pillars))
        self.assertIn("位置字有误", issues)
        self.assertIn("缺少位置对 6↔4", issues)
        self.assertIn("非本节位置对 4↔6", issues)

    def test_report_requires_each_equal_glyph_to_be_written(self):
        repeated_pillars = bazi.parse_pillars(COMPETING_CHART)
        malformed = "## 6. 天干透藏与通根分析\n| 2↔3 | 2甲同类。 |"
        issues = "\n".join(audit_report(malformed, repeated_pillars))
        self.assertIn("2↔3 缺少位置字 3甲", issues)

    def test_report_rejects_correct_glyphs_assigned_to_wrong_positions(self):
        row = next(line for line in self.report.splitlines() if line.startswith("| 6↔1 |"))
        swapped = row.replace("6申", "1申").replace("1壬", "6壬")
        issues = "\n".join(audit_report(self.report.replace(row, swapped, 1), self.pillars))
        self.assertIn("1申应为1壬", issues)
        self.assertIn("6壬应为6申", issues)

    def test_report_rejects_unrelated_section_title(self):
        altered = self.report.replace("## 10. 格局及成败救应", "## 10. 其他主题", 1)
        issues = "\n".join(audit_report(altered, self.pillars))
        self.assertIn("第 10 节标题应为「格局及成败救应」", issues)


class ClockInputTests(unittest.TestCase):
    def test_missing_offset_and_bad_offsets_are_rejected(self):
        for value in ("2024-08-07T08:10", "2024-08-07T08:10+08:60", "2024-08-07T08:10+24:00"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                clock_fields(value)


@unittest.skipUnless(find_spec("lunar_python"), "出生排盘测试需要 requirements-calendar.txt")
class BirthChartTests(unittest.TestCase):
    def test_li_chun_switches_year_and_month_but_not_day(self):
        before, before_calendar = calculate_pillars("2024-02-04T16:20+08:00")
        after, after_calendar = calculate_pillars("2024-02-04T16:30+08:00")
        self.assertEqual(before, ["癸卯", "乙丑", "戊戌", "庚申"])
        self.assertEqual(after, ["甲辰", "丙寅", "戊戌", "庚申"])
        self.assertEqual(before_calendar["month_end"], after_calendar["month_start"])
        self.assertEqual(after_calendar["month_start"]["name"], "立春")

    def test_li_qiu_switches_at_library_timestamp(self):
        before, _ = calculate_pillars("2024-08-07T08:09:15+08:00")
        after, calendar = calculate_pillars("2024-08-07T08:09:16+08:00")
        self.assertEqual(before, ["甲辰", "辛未", "癸卯", "丙辰"])
        self.assertEqual(after, ["甲辰", "壬申", "癸卯", "丙辰"])
        self.assertEqual(calendar["month_start"]["name"], "立秋")
        self.assertEqual(calendar["days_since_month_start"], 0)

    def test_same_instant_in_another_zone_keeps_year_month_and_local_hour(self):
        beijing, beijing_calendar = calculate_pillars("2024-08-07T08:15+08:00")
        utc, utc_calendar = calculate_pillars("2024-08-07T00:15Z")
        self.assertEqual(beijing_calendar["time_at_utc8"], utc_calendar["time_at_utc8"])
        self.assertEqual(beijing[:3], utc[:3])
        self.assertEqual(utc[3], "壬子")
        self.assertNotEqual(beijing[3], utc[3])

    def test_same_instant_may_have_previous_local_date(self):
        beijing, _ = calculate_pillars("2024-08-07T08:15+08:00")
        west_coast, calendar = calculate_pillars("2024-08-06T17:15-07:00")
        self.assertEqual(west_coast[:2], beijing[:2])
        self.assertEqual(west_coast[2:], ["壬寅", "己酉"])
        self.assertEqual(calendar["local_time"], "2024-08-06T17:15:00-07:00")

    def test_late_zi_discloses_both_day_boundaries(self):
        date = "2024-08-07T23:30+08:00"
        midnight, calendar = calculate_pillars(date)
        zi, _ = calculate_pillars(date, day_boundary="zi")
        next_day, next_calendar = calculate_pillars("2024-08-08T00:00+08:00")
        self.assertEqual(midnight[2:], ["癸卯", "甲子"])
        self.assertEqual(zi[2:], ["甲辰", "甲子"])
        self.assertEqual(next_day, zi)
        self.assertNotIn("alternate_day_boundary", next_calendar)
        self.assertEqual(calendar["alternate_day_boundary"], {"day_boundary": "zi", "pillars": zi})

    def test_leap_month_matches_solar_date_and_is_visible_in_cli(self):
        lunar, calendar = calculate_pillars("2023-02-01T12:00+08:00", lunar_input=True, leap_month=True)
        solar, _ = calculate_pillars("2023-03-22T12:00+08:00")
        self.assertEqual(lunar, solar)
        self.assertEqual(lunar, ["癸卯", "乙卯", "己卯", "庚午"])
        self.assertTrue(calendar["leap_month"])
        cli = run_script("bazi.py", "--lunar-birth", "2023-02-01T12:00+08:00", "--leap-month")
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertIn("中国农历（闰月）", cli.stdout)

    def test_invalid_calendar_dates_are_rejected(self):
        for value, lunar, leap in (("2024-02-30T12:00+08:00", False, False),
                                   ("2024-02-01T12:00+08:00", True, True),
                                   ("2023-02-30T12:00+08:00", True, True)):
            with self.subTest(value=value), self.assertRaises(ValueError):
                calculate_pillars(value, lunar_input=lunar, leap_month=leap)


if __name__ == "__main__":
    unittest.main()

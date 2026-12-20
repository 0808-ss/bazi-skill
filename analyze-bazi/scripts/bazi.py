#!/usr/bin/env python3
"""按位置生成原局核查底稿，供传统命理分析使用。"""

import argparse
from itertools import combinations
import json
import re
import sys


STEMS = "甲乙丙丁戊己庚辛壬癸"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"
STEM_ELEMENTS = dict(zip(STEMS, "木木火火土土金金水水"))
BRANCH_ELEMENTS = dict(zip(BRANCHES, "水土木木土火火土金金土水"))
GENERATES = dict(zip("木火土金水", "火土金水木"))
CONTROLS = dict(zip("木火土金水", "土金水木火"))
HIDDEN = dict(zip(BRANCHES, (
    "癸", "己癸辛", "甲丙戊", "乙", "戊乙癸", "丙庚戊",
    "丁己", "己丁乙", "庚壬戊", "辛", "戊辛丁", "壬甲",
)))
QI_TIERS = ("本气", "中气", "余气")
GROWTH_STAGES = "长生 沐浴 冠带 临官 帝旺 衰 病 死 墓 绝 胎 养".split()
GROWTH_START = dict(zip(STEMS, "亥午寅酉寅酉巳子申卯"))
SEASONS = {branch: season for season, branches in (
    ("春", "寅卯辰"), ("夏", "巳午未"), ("秋", "申酉戌"), ("冬", "亥子丑"),
) for branch in branches}

STEM_COMBINATIONS = dict(zip(("甲己", "乙庚", "丙辛", "丁壬", "戊癸"), "土金水木火"))
SIX_COMBINATIONS = {
    "子丑": ("土",), "寅亥": ("木",), "卯戌": ("火",),
    "辰酉": ("金",), "巳申": ("水",), "午未": ("火", "土"),
}
SIX_CLASHES = ("子午", "丑未", "寅申", "卯酉", "辰戌", "巳亥")
SIX_HARMS = ("子未", "丑午", "寅巳", "卯辰", "申亥", "酉戌")
SIX_BREAKS = ("子酉", "丑辰", "寅亥", "卯午", "巳申", "未戌")
DIRECTED_PUNISHMENTS = ("寅巳", "巳申", "申寅", "丑戌", "戌未", "未丑")
THREE_COMBINATIONS = {"申子辰": "水", "亥卯未": "木", "寅午戌": "火", "巳酉丑": "金"}
THREE_MEETINGS = {"寅卯辰": "木", "巳午未": "火", "申酉戌": "金", "亥子丑": "水"}
THREE_PUNISHMENTS = {"寅巳申": "无恩", "丑戌未": "恃势"}

PILLAR_NAMES = ("年", "月", "日", "时")
POSITIONS = tuple(range(1, 9))
STEM_POSITIONS = POSITIONS[:4]
BRANCH_POSITIONS = POSITIONS[4:]
MONTH_PEERS = (1, 2, 3, 4, 5, 7, 8)
DISTANCES = ("同柱", "相邻柱", "隔一柱", "隔两柱")


def polarity(index):
    return "阳" if index % 2 == 0 else "阴"


def ten_god(day_stem, other_stem):
    """以日干为基准，对一枚天干（含藏干）取十神。"""
    day_element = STEM_ELEMENTS[day_stem]
    other_element = STEM_ELEMENTS[other_stem]
    opposite = (STEMS.index(day_stem) - STEMS.index(other_stem)) % 2
    if day_element == other_element:
        return ("比肩", "劫财")[opposite]
    if GENERATES[day_element] == other_element:
        return ("食神", "伤官")[opposite]
    if CONTROLS[day_element] == other_element:
        return ("偏财", "正财")[opposite]
    if CONTROLS[other_element] == day_element:
        return ("七杀", "正官")[opposite]
    return ("偏印", "正印")[opposite]


def parse_pillars(raw):
    chart = re.sub(r"[\s,，、/|]+", "", raw)
    if len(chart) != 8:
        raise ValueError("请输入年、月、日、时四柱，每柱两个字，例如「壬子 戊申 甲辰 庚午」。")
    pillars = tuple(chart[i:i + 2] for i in range(0, 8, 2))
    for name, (stem, branch) in zip(PILLAR_NAMES, pillars):
        if stem not in STEMS or branch not in BRANCHES:
            raise ValueError(f"{name}柱「{stem}{branch}」应为一干一支。")
        if (STEMS.index(stem) - BRANCHES.index(branch)) % 2:
            raise ValueError(f"{name}柱「{stem}{branch}」的干支阴阳序号不配，不属于六十甲子。")
    return pillars


def pair_candidate(first, second, first_element, second_element):
    """记录五行的名义方向，异柱藏气仍需检查能否发挥作用。"""
    if first_element == second_element:
        return {"kind": "同类", "positions": [first, second]}
    if GENERATES[first_element] == second_element:
        return {"kind": "生", "positions": [first, second]}
    if GENERATES[second_element] == first_element:
        return {"kind": "生", "positions": [second, first]}
    if CONTROLS[first_element] == second_element:
        return {"kind": "克", "positions": [first, second]}
    return {"kind": "克", "positions": [second, first]}


def combination_of(pair, rules):
    """按字识别组合，位置和方向由调用方保留。"""
    return next((rule for rule in rules if pair in (rule, rule[::-1])), None)


def branch_candidates(first, second, a, b):
    pair = a + b
    candidates = []
    match = combination_of(pair, SIX_COMBINATIONS)
    if match:
        candidates.append({"kind": "六合", "elements": list(SIX_COMBINATIONS[match])})
    for name, rules in (("六冲", SIX_CLASHES), ("六害", SIX_HARMS), ("六破", SIX_BREAKS)):
        if combination_of(pair, rules):
            candidates.append({"kind": name})
    if a == b and a in "辰午酉亥":
        candidates.append({"kind": "自刑", "school_dependent": True})
    if pair in ("子卯", "卯子"):
        candidates.append({"kind": "子卯刑"})
    match = combination_of(pair, DIRECTED_PUNISHMENTS)
    if match:
        direction = [first, second] if pair == match else [second, first]
        candidates.append({"kind": "三刑之一", "positions": direction, "school_dependent": True})
    if a != b:
        for group, element in THREE_COMBINATIONS.items():
            if a in group and b in group:
                pivot = group[1]
                candidates.append({
                    "kind": "半合" if pivot in pair else "拱合",
                    "elements": [element],
                    "missing_branch": next(branch for branch in group if branch not in pair),
                })
    return candidates


def make_positions(pillars):
    day_stem = pillars[2][0]
    chart = {}
    for index, name, (stem, branch) in zip(STEM_POSITIONS, PILLAR_NAMES, pillars):
        chart[index] = {
            "char": stem, "label": f"{name}干", "element": STEM_ELEMENTS[stem],
            "polarity": polarity(STEMS.index(stem)),
            "ten_god": "日主" if index == 3 else ten_god(day_stem, stem),
        }
        chart[index + 4] = {
            "char": branch, "label": f"{name}支", "element": BRANCH_ELEMENTS[branch],
            "polarity": polarity(BRANCHES.index(branch)),
            "hidden": [
                {"stem": hidden, "qi": qi, "ten_god": ten_god(day_stem, hidden),
                 "exposed_at": [i for i, other in zip(STEM_POSITIONS, pillars) if other[0] == hidden]}
                for hidden, qi in zip(HIDDEN[branch], QI_TIERS)
            ],
        }
    return chart


def make_pair(first, second, chart):
    a, b = chart[first], chart[second]
    result = {
        "positions": [first, second], "chars": [a["char"], b["char"]],
        "location": DISTANCES[abs((first - 1) % 4 - (second - 1) % 4)],
        "element_relation": pair_candidate(first, second, a["element"], b["element"]),
        "candidates": [],
    }
    if second <= 4:
        result["type"] = "天干—天干"
        match = combination_of(a["char"] + b["char"], STEM_COMBINATIONS)
        if match:
            result["candidates"].append({"kind": "五合", "elements": [STEM_COMBINATIONS[match]]})
    elif first > 4:
        result["type"] = "地支—地支"
        result["candidates"] = branch_candidates(first, second, a["char"], b["char"])
    else:
        result["type"] = "天干—地支"
        result["hidden_relations"] = [
            {"stem": hidden["stem"], "qi": hidden["qi"],
             "relation": pair_candidate(first, second, a["element"], STEM_ELEMENTS[hidden["stem"]])}
            for hidden in b["hidden"]
        ]
        result["exact_roots"] = [item["stem"] for item in b["hidden"] if item["stem"] == a["char"]]
        result["same_element_roots"] = [
            item["stem"] for item in b["hidden"]
            if item["stem"] != a["char"] and STEM_ELEMENTS[item["stem"]] == a["element"]
        ]
        steps = BRANCHES.index(b["char"]) - BRANCHES.index(GROWTH_START[a["char"]])
        result["growth_stage"] = GROWTH_STAGES[(steps if STEMS.index(a["char"]) % 2 == 0 else -steps) % 12]
        relation = result["element_relation"]
        if result["location"] == "同柱" and relation["kind"] == "克":
            overlay = "盖头" if relation["positions"][0] == first else "截脚"
            result["candidates"].append({"kind": overlay})
    return result


def make_groups(chart):
    groups = []
    for positions in combinations(BRANCH_POSITIONS, 3):
        chars = {chart[i]["char"] for i in positions}
        for name, rules in (("三合", THREE_COMBINATIONS), ("三会", THREE_MEETINGS), ("三刑", THREE_PUNISHMENTS)):
            for pattern, description in rules.items():
                if chars == set(pattern):
                    label = "刑名" if name == "三刑" else "合会方向"
                    groups.append({"kind": name, "pattern": pattern, "positions": list(positions),
                                   "description": {label: description}})
    for pivot in STEM_POSITIONS:
        partners = [
            i for i in STEM_POSITIONS if i != pivot
            and combination_of(chart[pivot]["char"] + chart[i]["char"], STEM_COMBINATIONS)
        ]
        if len(partners) > 1:
            groups.append({"kind": "争合", "pivot": pivot, "positions": sorted([pivot] + partners)})
    return groups


def chart_checks(pillars):
    year, month, day, hour = pillars
    month_index = (BRANCHES.index(month[1]) - BRANCHES.index("寅")) % 12
    expected_month = STEMS[((STEMS.index(year[0]) % 5 + 1) * 2 + month_index) % 10]
    expected_hour = STEMS[(STEMS.index(day[0]) % 5 * 2 + BRANCHES.index(hour[1])) % 10]
    checks = []
    if month[0] != expected_month:
        checks.append(f"按五虎遁，给定年干和月支应配{expected_month}。请核对年、月两柱和换年口径。")
    if hour[0] != expected_hour:
        next_stem = STEMS[(STEMS.index(day[0]) + 1) % 10]
        next_zi_stem = STEMS[STEMS.index(next_stem) % 5 * 2]
        if hour[1] == "子" and hour[0] == next_zi_stem:
            checks.append("时干与次日子时相配。若属晚子时，核对日柱与时柱各自的换日口径。")
        else:
            checks.append(f"按所给日干起时应配{expected_hour}。请核对日、时两柱。")
    return checks


def build_chart(raw):
    pillars = parse_pillars(raw)
    chart = make_positions(pillars)
    month_pairs = [tuple(sorted((6, i))) for i in MONTH_PEERS]
    pair_order = month_pairs + [pair for pair in combinations(POSITIONS, 2) if 6 not in pair]
    pairs = [make_pair(a, b, chart) for a, b in pair_order]
    return {
        "pillars": list(pillars), "input_checks": chart_checks(pillars),
        "positions": {i: chart[i] for i in POSITIONS},
        "day_master": 3, "month_command": 6, "season": SEASONS[chart[6]["char"]],
        "pairs": pairs, "groups": make_groups(chart),
    }


def format_relation(relation, labels):
    source, target = (labels[i] for i in relation["positions"])
    if relation["kind"] == "同类":
        return f"{source}与{target}同类"
    return f"{source}{relation['kind']}{target}"


def format_candidate(candidate):
    label = candidate["kind"]
    details = []
    if "elements" in candidate:
        details.append("取象" + "或".join(candidate["elements"]))
    if "missing_branch" in candidate:
        details.append("三合另查" + candidate["missing_branch"])
    if "positions" in candidate:
        details.append("→".join(map(str, candidate["positions"])))
    if candidate.get("school_dependent"):
        details.append("依流派复核")
    return label + ("（" + "、".join(details) + "）" if details else "")


def format_markdown(facts):
    chart = facts["positions"]
    lines = ["# 四柱关系底稿", "", " ".join(facts["pillars"]) + f"，{facts['season']}月。"]
    if facts["input_checks"] or "calendar" in facts:
        lines.append("")
    lines.extend(f"- 排盘复核项　{check}" for check in facts["input_checks"])
    if "calendar" in facts:
        calendar = facts["calendar"]
        input_calendar = calendar["input_calendar"] + ("（闰月）" if calendar["leap_month"] else "")
        lines.extend([
            f"- 输入为{input_calendar} {calendar['input_timestamp']}。",
            f"- 公历民用时间 {calendar['local_time']}，日柱换日口径 {calendar['day_boundary']}。",
            f"- 节令比较时刻 {calendar['time_at_utc8']}。上节 {calendar['month_start']['name']} {calendar['month_start']['time']}，"
            f"下节 {calendar['month_end']['name']} {calendar['month_end']['time']}，距上节满 {calendar['days_since_month_start']} 日。",
        ])
        if "alternate_day_boundary" in calendar:
            alternate = calendar["alternate_day_boundary"]
            lines.append(f"- 晚子时另一换日口径 {alternate['day_boundary']}，四柱 {' '.join(alternate['pillars'])}。")
    lines.extend(["", "| 位置 | 字与阴阳五行 | 十神、藏干与透出位置 |", "|---|---|---|"])
    for position, item in chart.items():
        if position <= 4:
            details = item["ten_god"]
        else:
            entries = []
            for hidden in item["hidden"]:
                exposures = "、".join(map(str, hidden["exposed_at"]))
                where = f"同字见于 {exposures}" if exposures else "天干未见同字"
                entries.append(f"{hidden['qi']}{hidden['stem']}（{hidden['ten_god']}，{where}）")
            details = "。".join(entries)
        lines.append(f"| {position}{item['label']} | {item['char']}·{item['polarity']}{item['element']} | {details} |")

    lines.extend(["", "## 位置两两核查", "", "表的前七行依次以月令观察。元素生克和组合均需结合原局判断。", "",
                  "| 位置 | 远近与五行 | 藏干及组合候选 |", "|---|---|---|"])
    for index, pair in enumerate(facts["pairs"]):
        a, b = pair["positions"]
        labels = {i: f"{i}{chart[i]['char']}" for i in (a, b)}
        relation = format_relation(pair["element_relation"], labels)
        details = [format_candidate(item) for item in pair["candidates"]]
        if "hidden_relations" in pair:
            details.extend(format_relation(item["relation"], {a: labels[a], b: f"{b}藏{item['stem']}"})
                           for item in pair["hidden_relations"])
            exact = "、".join(pair["exact_roots"]) or "无"
            same = "、".join(pair["same_element_roots"]) or "无"
            details.append(f"同字根 {exact}，同类旁根 {same}，十二运 {pair['growth_stage']}")
        positions = f"6↔{MONTH_PEERS[index]}" if index < len(MONTH_PEERS) else f"{a}↔{b}"
        detail_text = "。".join(details) or "未见表列特殊组合"
        lines.append(f"| {positions} | {pair['location']}，{relation} | {detail_text} |")

    lines.extend(["", "## 多位置组合候选", ""])
    for group in facts["groups"]:
        labels = "、".join(f"{i}{chart[i]['char']}" for i in group["positions"])
        details = f"共用{group['pivot']}位" if "pivot" in group else "、".join(group["description"].values())
        lines.append(f"- {group['kind']}，{labels}（{details}）。")
    if not facts["groups"]:
        lines.append("未见表列三合、三会、全组三刑或天干争合候选。")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--pillars", help="年、月、日、时四柱，例如 '壬子 戊申 甲辰 庚午'")
    modes.add_argument("--birth", help="公历本地时间及 UTC 偏移，例如 '2024-08-07T08:10+08:00'")
    modes.add_argument("--lunar-birth", help="中国农历日期、本地时刻及 UTC 偏移，同上格式")
    parser.add_argument("--leap-month", action="store_true", help="农历输入的月份为闰月")
    parser.add_argument("--day-boundary", choices=("midnight", "zi"), help="换日口径，公历午夜或子初23时。默认 midnight")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args()
    if args.leap_month and args.lunar_birth is None:
        parser.error("--leap-month 需与 --lunar-birth 一起使用。")
    if args.day_boundary is not None and args.pillars is not None:
        parser.error("--day-boundary 用于按出生日期排盘。")
    try:
        if args.pillars is not None:
            facts = build_chart(args.pillars)
        else:
            from calendar_bazi import calculate_pillars

            lunar = args.lunar_birth is not None
            birth = args.lunar_birth if lunar else args.birth
            pillars, calendar = calculate_pillars(birth, lunar, args.leap_month, args.day_boundary or "midnight")
            facts = build_chart(" ".join(pillars))
            facts["calendar"] = calendar
    except (ValueError, OverflowError) as error:
        parser.error(str(error))

    if args.format == "json":
        print(json.dumps(facts, ensure_ascii=False, indent=2))
    else:
        print(format_markdown(facts))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    main()

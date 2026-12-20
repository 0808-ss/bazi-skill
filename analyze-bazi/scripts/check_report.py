#!/usr/bin/env python3
"""检查完整原局报告的章节、位置覆盖与行内干支。"""

import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
import re
import sys

from bazi import BRANCHES, MONTH_PEERS, POSITIONS, STEM_POSITIONS, STEMS, parse_pillars


SECTION_TITLES = (
    "八字排盘与基础信息", "命局核心特征概述", "月令环境及七字关系分析", "四柱内部与相邻位置分析",
    "四个地支逐一分析", "天干透藏与通根分析", "日主旺衰与实际处境", "寒暖燥湿与调候分析",
    "核心生克制化及力量传递路径", "格局及成败救应", "盲派宾主体用与做功分析", "多流派交叉验证",
    "喜忌、用神与综合结论", "不确定性及可能改变结论的条件",
)
HEADING = re.compile(r"^##[ \t]+([1-9][0-9]*)\.[ \t]+(\S.*)$")
FENCE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})(.*)$")
PAIR_ROW = re.compile(r"^\s*(?:\||[-*])?\s*([1-8])\s*↔\s*([1-8])(?=\s|\||$)")
POSITION_CHAR = re.compile(rf"(?<![0-9])([1-8])(?:位)?[ \t]*([{STEMS}{BRANCHES}])")
EXPECTED_ROWS = {
    3: [(6, i) for i in MONTH_PEERS],
    5: [(branch, i) for branch in (5, 7, 8) for i in POSITIONS if i != branch],
    6: list(combinations(STEM_POSITIONS, 2)),
}


def report_sections(report):
    sections = {}
    level = None
    fence = None
    for line in report.splitlines():
        marker = FENCE.match(line)
        if fence is not None:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = None
            continue
        if marker:
            fence = marker[1]
            continue
        header = HEADING.match(line)
        if header:
            level = int(header[1])
            title = re.sub(r"[ \t]+#+[ \t]*$", "", header[2]).strip()
            sections.setdefault(level, []).append((title, []))
        elif level is not None:
            sections[level][-1][1].append(line)
    return sections


def pair_label(pair):
    return f"{pair[0]}↔{pair[1]}"


def audit_report(report, pillars):
    stems, branches = zip(*pillars)
    chars = dict(zip(POSITIONS, stems + branches))
    sections = report_sections(report)
    issues = []
    if list(sections) != list(range(1, len(SECTION_TITLES) + 1)):
        issues.append("二级标题须按顺序覆盖第 1 至 14 节。")
    for number, entries in sections.items():
        if len(entries) > 1:
            issues.append(f"第 {number} 节标题重复。")
        title, body = entries[0]
        if number <= len(SECTION_TITLES) and title != SECTION_TITLES[number - 1]:
            issues.append(f"第 {number} 节标题应为「{SECTION_TITLES[number - 1]}」。")
        if not any(line.strip() for line in body):
            issues.append(f"第 {number} 节缺少内容。")

    for number, expected in EXPECTED_ROWS.items():
        found = []
        for _, body in sections.get(number, []):
            for line in body:
                row = PAIR_ROW.match(line)
                if not row:
                    continue
                pair = (int(row[1]), int(row[2]))
                found.append(pair)
                evidence = {(int(i), char) for i, char in POSITION_CHAR.findall(line[row.end():])}
                missing_tags = [f"{i}{chars[i]}" for i in pair if (i, chars[i]) not in evidence]
                wrong_tags = [f"{i}{char}应为{i}{chars[i]}" for i, char in sorted(evidence) if chars[i] != char]
                if missing_tags:
                    issues.append(f"第 {number} 节 {pair_label(pair)} 缺少位置字 {'、'.join(missing_tags)}。")
                if wrong_tags:
                    issues.append(f"第 {number} 节 {pair_label(pair)} 位置字有误，{'、'.join(wrong_tags)}。")
        if found != expected:
            counts = Counter(found)
            missing = [pair_label(pair) for pair in expected if pair not in counts]
            extra = [pair_label(pair) for pair in counts if pair not in expected or counts[pair] > 1]
            if missing:
                issues.append(f"第 {number} 节缺少位置对 {'、'.join(missing)}。")
            if extra:
                issues.append(f"第 {number} 节存在重复或非本节位置对 {'、'.join(extra)}。")
            if not missing and not extra:
                issues.append(f"第 {number} 节的位置对未按规定顺序排列。")
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pillars", required=True, help="年、月、日、时四柱")
    parser.add_argument("report", help="UTF-8 Markdown 报告路径，或以 - 从标准输入读取")
    args = parser.parse_args()
    try:
        pillars = parse_pillars(args.pillars)
        report = sys.stdin.read() if args.report == "-" else Path(args.report).read_text(encoding="utf-8-sig")
        issues = audit_report(report, pillars)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if issues:
        print("\n".join(issues))
        return 1
    print("通过。14 节标题齐全，28 对位置及各位置对应的干支已核对。")
    return 0


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8-sig")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main())

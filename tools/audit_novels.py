#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""审计剧本覆盖率：从日文原文抽出应翻的文本行，与 novels 译文树比对，列出缺口。

用法：
    py -3 tools/audit_novels.py --raw build/novel_src/_alldl_raw --novels trans_latest/novels
    py -3 tools/audit_novels.py --raw build/novel_src/_alldl_raw --novels trans_latest/novels --json out.json
    py -3 tools/audit_novels.py ... --type messageTextCenter    # 只看某一类行

剧本 CSV 的行类型与取正文的列：

    message,<说话人>,<正文>,...              第 3 列
    messageTextUnder,<说话人>,<正文>,...      同上（下栏补述）
    messageTextCenter,<说话人>,<正文>,...     同上（场景字幕，带 <size=48>）
    l2dmessage,<说话人>,<正文>,,<voiceId>,... 同上（Live2D 立绘台词）
    dotmessage,<说话人>,<正文>,...            同上（Q 版气泡）
    title,<标题>                            占位，真标题在 MasterData，不抽

说话人名是 CSV 第 2 列，独立于正文（历史漏翻根因，见 docs/TRANSLATION-ORDER.md G 类）。

退出码：有缺口 = 1，无缺口 = 0，方便串进流程做门禁。
"""
import argparse
import glob
import json
import os
import sys

TEXT_TYPES = ("message", "messageTextUnder", "messageTextCenter", "l2dmessage", "dotmessage")


def extract(text, types):
    """从一篇剧本 CSV 里抽出 (行类型, 正文) 列表。正文取第 3 列。"""
    out = []
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        kind = line.split(",", 1)[0]
        if kind not in types:
            continue
        parts = line.split(",")
        if len(parts) < 3:
            continue
        # 不能 strip：剧本正文首尾常带全角空格（U+3000），运行时会原样传给翻译层，
        # 去掉就和 novels 的 key 对不上，会把已翻的条目误报为缺失。
        body = parts[2]
        if body.strip():
            out.append((kind, body))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, help="日文原文目录（*.txt，一篇剧本一个文件）")
    ap.add_argument("--novels", required=True, help="译文树（<剧本ID>/zh_Hans.json）")
    ap.add_argument("--json", help="把缺口清单另存为 JSON")
    ap.add_argument("--type", action="append", choices=TEXT_TYPES, help="只检查指定行类型（可重复）")
    ap.add_argument("--quiet", action="store_true", help="只打印汇总")
    a = ap.parse_args()

    types = tuple(a.type) if a.type else TEXT_TYPES
    raw_files = sorted(glob.glob(os.path.join(a.raw, "*.txt")))
    if not raw_files:
        sys.exit(f"原文目录里没有 .txt：{a.raw}")

    total_lines = 0
    missing = {}
    for p in raw_files:
        nid = os.path.splitext(os.path.basename(p))[0]
        with open(p, encoding="utf-8-sig", errors="replace") as f:
            text = f.read()
        rows = extract(text, types)
        if not rows:
            continue
        total_lines += len(rows)
        tp = os.path.join(a.novels, nid, "zh_Hans.json")
        have = set()
        if os.path.exists(tp):
            have = set(json.load(open(tp, encoding="utf-8")))
        # 去重但保留顺序，便于按行类型统计
        for kind, body in rows:
            if body not in have:
                missing.setdefault(nid, []).append({"type": kind, "text": body})

    n_missing = sum(len(v) for v in missing.values())
    if not a.quiet:
        for nid, rows in sorted(missing.items()):
            print(f"\n=== {nid}  缺 {len(rows)} 条")
            for r in rows[:10]:
                print(f"  [{r['type']}] {r['text'][:110]}")
            if len(rows) > 10:
                print(f"  …… 其余 {len(rows) - 10} 条")

    # 按行类型汇总，方便看出是哪一类在漏
    from collections import Counter
    kind_stat = Counter(r["type"] for rows in missing.values() for r in rows)
    print(f"\n剧本 {len(raw_files)} 篇，应翻文本行 {total_lines} 条")
    print(f"未覆盖 {n_missing} 条，涉及 {len(missing)} 篇")
    if kind_stat:
        print("  按行类型：" + "  ".join(f"{k}={v}" for k, v in kind_stat.most_common()))

    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(missing, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"  清单已写入 {a.json}")

    if n_missing:
        sys.exit(1)


if __name__ == "__main__":
    main()
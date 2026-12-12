#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把外部翻译结果并回 novels 译文树（默认**不覆盖**已审定译文）。

子代理批量翻译的收尾动作：翻译在临时目录里产出 `zh/<剧本ID>.json`，
这里按 key 合并进 `trans_latest/novels/<剧本ID>/zh_Hans.json`。

用法：
    py -3 tools/merge_novels.py --src <翻译目录>                      # 预览
    py -3 tools/merge_novels.py --src <翻译目录> --apply              # 写盘
    py -3 tools/merge_novels.py --src <翻译目录> --apply --overwrite  # 连已有键也覆盖

`zh/<剧本ID>.json` 支持两种形态：
    1. {"日文原文": "中文译文", ...}          —— 直接合并
    2. ["中文译文", ...] + 同级 src/<剧本ID>.json 的日文行数组 —— 按行序对齐

纪律（历史踩坑）：
    - **默认不覆盖**：已审定的译文可能措辞更讲究，批量翻译的措辞不该顶掉它
    - 值里不能残留假名，合并后自动跑一遍检查，有残留就拒绝写盘
    - `<br>` / `♪` / `♡` / `<size=…>` / `{0}` 的个数必须与原文一致
"""
import argparse
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOVELS = os.path.join(REPO, "trans_latest", "novels")

KANA = re.compile(r"[\u3040-\u309f\u30a0-\u30ff]")
COUNTED = ("<br>", "♪", "♡", "<size=", "{0}", "{1}", "{2}")


def check_value(jp_key, zh_value):
    """返回问题描述列表；空表示通过。"""
    errs = []
    if KANA.search(zh_value):
        errs.append(f"残留假名: {KANA.findall(zh_value)[:3]}")
    for token in COUNTED:
        a, b = jp_key.count(token), zh_value.count(token)
        if a != b:
            errs.append(f"`{token}` 个数 {b} != 原文 {a}")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="翻译产物目录（内含 zh/*.json）")
    ap.add_argument("--novels", default=NOVELS)
    ap.add_argument("--apply", action="store_true", help="实际写盘（默认只预览）")
    ap.add_argument("--overwrite", action="store_true", help="连已有键也覆盖")
    a = ap.parse_args()

    zh_dir = os.path.join(a.src, "zh")
    src_dir = os.path.join(a.src, "src")
    if not os.path.isdir(zh_dir):
        sys.exit(f"找不到翻译目录: {zh_dir}")

    files = sorted(f for f in os.listdir(zh_dir) if f.endswith(".json"))
    if not files:
        sys.exit(f"{zh_dir} 里没有 .json")

    total_new = total_skip = 0
    bad = []
    for fn in files:
        nid = fn[:-5]
        data = json.load(open(os.path.join(zh_dir, fn), encoding="utf-8"))

        # 形态 2：行数组 + src 里的日文行数组，按行序对齐
        if isinstance(data, list):
            srcp = os.path.join(src_dir, fn)
            if not os.path.exists(srcp):
                bad.append((nid, ["是数组形态，但找不到 src/ 下的日文原文"]))
                continue
            jp = json.load(open(srcp, encoding="utf-8"))
            if len(jp) != len(data):
                bad.append((nid, [f"行数不一致：译文 {len(data)} vs 原文 {len(jp)}"]))
                continue
            pairs = list(zip(jp, data))
        else:
            pairs = list(data.items())

        target = os.path.join(a.novels, nid, "zh_Hans.json")
        old = {}
        if os.path.exists(target):
            old = json.load(open(target, encoding="utf-8"))

        errs = []
        new_cnt = 0
        for jp, zh in pairs:
            if not isinstance(zh, str) or not zh.strip():
                errs.append(f"空译文：{jp[:40]!r}")
                continue
            if jp in old and not a.overwrite:
                total_skip += 1
                continue
            e = check_value(jp, zh)
            if e:
                errs.append(f"{jp[:40]!r} → {zh[:40]!r}: {'; '.join(e)}")
                continue
            old[jp] = zh
            new_cnt += 1

        if errs:
            bad.append((nid, errs[:5]))
            continue

        if new_cnt:
            total_new += new_cnt
            print(f"  {nid}: +{new_cnt}")
            if a.apply:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, "w", encoding="utf-8", newline="\n") as f:
                    json.dump(old, f, ensure_ascii=False, indent=1)
                    f.write("\n")

    if bad:
        print(f"\n!! {len(bad)} 篇有问题，未写入：")
        for nid, errs in bad:
            print(f"  {nid}")
            for e in errs:
                print(f"     {e}")

    print(f"\n{'已写入' if a.apply else '[预览] 将写入'} {total_new} 条，跳过已存在 {total_skip} 条")
    if not a.apply:
        print("确认无误后加 --apply")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
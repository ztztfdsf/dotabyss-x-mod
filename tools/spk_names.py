#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扫全部剧本的**说话人名**（CSV 第 2 列），列出还没进翻译表的。

说话人名独立于正文（第 3 列），历史上从没进过任何翻译表 —— 这是 G 类漏翻根因，
而且日志不会报 LEAK（名字框 hook 了但查不到不记日志），只能主动扫。

用法：
    py -3 tools/spk_names.py --raw build/novel_src/_alldl_raw
    py -3 tools/spk_names.py --raw build/novel_src/_alldl_raw --json build/audit/spk.json
    py -3 tools/spk_names.py --raw build/novel_src/_alldl_raw --add   # 把缺的写进 names 表（值留空待填）

退出码：有未覆盖的说话人 = 1。
"""
import argparse
import collections
import glob
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = os.path.join(REPO, "trans_latest", "names", "zh_Hans.json")
UI = os.path.join(REPO, "trans_latest", "ui_texts", "zh_Hans.json")

# 抽说话人名的行类型（第 2 列）
SPK_TYPES = ("message", "l2dmessage", "dotmessage", "messageTextUnder", "messageTextCenter")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, help="日文原文目录（*.txt）")
    ap.add_argument("--json", help="缺失清单落盘路径")
    ap.add_argument("--add", action="store_true", help="把缺的键写进 names 表（值先留原文，等人工填）")
    ap.add_argument("--top", type=int, default=0, help="只列出现次数前 N 个")
    a = ap.parse_args()

    files = sorted(glob.glob(os.path.join(a.raw, "*.txt")))
    if not files:
        sys.exit(f"原文目录里没有 .txt：{a.raw}")

    cnt = collections.Counter()
    for p in files:
        with open(p, encoding="utf-8-sig", errors="replace") as f:
            for line in f:
                parts = line.rstrip("\n").split(",")
                if len(parts) > 1 and parts[0] in SPK_TYPES and parts[1].strip():
                    cnt[parts[1]] += 1

    names = json.load(open(NAMES, encoding="utf-8")) if os.path.exists(NAMES) else {}
    ui = json.load(open(UI, encoding="utf-8")) if os.path.exists(UI) else {}
    gl = ui.get("__global__", {})

    missing = {k: v for k, v in cnt.items() if k not in names and k not in gl}
    print(f"剧本 {len(files)} 篇，说话人 {len(cnt)} 种")
    print(f"已覆盖 {len(cnt) - len(missing)} 种，未覆盖 {len(missing)} 种")

    rows = sorted(missing.items(), key=lambda x: -x[1])
    if a.top:
        rows = rows[:a.top]
    for k, v in rows:
        print(f"  {v:5}  {k}")

    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(missing, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"清单已写入 {a.json}")

    if a.add and missing:
        for k in missing:
            names[k] = k  # 先留原文，人工再填译文；留原文会被 jp_lint 抓出来
        with open(NAMES, "w", encoding="utf-8", newline="\n") as f:
            json.dump(names, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"已把 {len(missing)} 个键加进 names 表（值为原文，待人工填）")

    if missing:
        sys.exit(1)


if __name__ == "__main__":
    main()
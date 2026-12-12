#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按「原文词位对齐」统一专名译法（体检 2026-12-12 的结论落地）。

规则：只在 **原文 key 含对应日文词** 的条目里替换译文，避免误伤
（例如「师傅」既是 師匠 也是 親方 的译法，只能改 師匠 那批）。

用法：
    py -3 tools/unify_terms.py --dry     # 只打印将要改什么
    py -3 tools/unify_terms.py           # 实际写盘
"""
import argparse
import glob
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.join(REPO, "trans_latest")

# (日文词, 旧写法, 新写法, 说明)
RULES = [
    ("トレスリア", "特雷斯利亚", "托雷斯利亚", "音译统一，正文 36 行已用托雷斯利亚"),
    ("ミミック", "拟态怪", "宝箱怪", "正文 16 行全用宝箱怪"),
    ("大鴉", "大鸦", "大乌鸦", "表/UI 口径为大乌鸦，中文「大鸦」不自然"),
    ("強盗犯", "抢劫犯", "强盗犯", "正文 8 行全用强盗犯"),
    ("教祖", "教主", "教祖", "正文 29 行用教祖"),
    ("魔法使い", "魔法师", "魔术师", "正文 99 行用魔术师"),
    ("野盗", "土匪", "盗贼", "正文 9 行用盗贼，且同剧情与盗賊指同一伙人"),
    ("野盗のボス", "土匪头目", "盗贼头目", "同上"),
    ("野盗団", "野盗团", "盗贼团", "未翻译残留"),
    ("女兵士", "女兵士", "女士兵", "未翻译残留"),
    ("同僚", "同僚", "同事", "未翻译残留"),
    ("記事", "报导", "报道", "简体规范为报道，正文 25 行已用"),
    ("師匠", "师傅", "师父", "正文 82 行用师父；师傅 留给 親方"),
    ("お客", "顾客", "客人", "正文 623 行用客人"),
    ("街の人", "路人", "镇民", "表内不一致，正文用镇民"),
]


def iter_files():
    """产出 (路径, 条目字典, 是否 novels)。"""
    for p in sorted(glob.glob(os.path.join(ROOT, "novels", "*", "zh_Hans.json"))):
        yield p, json.load(open(p, encoding="utf-8")), True
    for name in ("ui_texts", "static", "names"):
        p = os.path.join(ROOT, name, "zh_Hans.json")
        if os.path.exists(p):
            yield p, json.load(open(p, encoding="utf-8")), False


def walk_strings(node, path, out):
    """收集 (容器, 键路径, 键, 值) 便于原地改写。"""
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, str):
                out.append((node, k))
            else:
                walk_strings(v, path + "/" + str(k), out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    total = 0
    for path, data, is_novel in iter_files():
        changed = []

        if is_novel:
            # novels: {原文: 译文}
            for k, v in data.items():
                if not isinstance(v, str):
                    continue
                nv = v
                for jp, old, new, _ in RULES:
                    if jp in k and old in nv:
                        nv = nv.replace(old, new)
                if nv != v:
                    changed.append(k)
                    if not a.dry:
                        data[k] = nv
        else:
            # 表：可能是 {原文: 译文} 或 {路径: {原文: 译文}}
            flat = []
            walk_strings(data, "", flat)
            for parent, k in flat:
                v = parent[k]
                nv = v
                for jp, old, new, _ in RULES:
                    # names 表：键就是日文词本身，要求键以该词开头（避免 客⊂観客）
                    key_hit = (k == jp or k.startswith(jp)) if path.endswith("names\\zh_Hans.json") or path.endswith("names/zh_Hans.json") else (jp in k)
                    if key_hit and old in nv:
                        nv = nv.replace(old, new)
                if nv != v:
                    changed.append(k)
                    if not a.dry:
                        parent[k] = nv

        if changed:
            rel = os.path.relpath(path, ROOT)
            print(f"{rel}: {len(changed)} 条")
            for k in changed[:6]:
                print(f"    {k[:90]}")
            if len(changed) > 6:
                print(f"    …… 其余 {len(changed) - 6} 条")
            total += len(changed)
            if not a.dry:
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    json.dump(data, f, ensure_ascii=False, indent=1)
                    f.write("\n")

    print(f"\n{'[dry] 将改' if a.dry else '已改'} {total} 条")
    if a.dry:
        print("确认无误后去掉 --dry 重跑")


if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""把 static / names 全量兜底灌进 ui_texts 的 `__global__`（值级键）。

为什么需要：UIDumpMod 的 TMP 钩子只查 ui_texts（含 `__global__` 值级兜底），
不查 static / names 表。static 里的译文只服务 MasterData 字段、names 只服务说话人名，
两套通路互不相通 —— 于是「static 里明明有译文、界面上仍显日文」。
把这两张表按「原文 → 译文」并进 `__global__`，任何 UI 上的同一条原文都能兜住。

规则（幂等，可反复跑）：
  1. 只补 `__global__` 里还没有的原文键，绝不覆盖已人工精修的条目；
  2. 跳过单字 key —— 剧情正文是「一个字一个 TMP 对象」，单字 key 会命中正文单字，
     值多于 1 字时字格只有一格宽，会被 TMP 折行竖排、叠压对话框
     （实例：`__global__['朝']='早上'` 让「朝镜头露出…」变成竖排「早 / 上」）。
     对应 jp_lint 第 ④ 项检查；
  3. 跳过「无汉字编号型」原文（如 `Lv1-100-ド`），这类是资源编号不是文案。
"""
import argparse
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

HAN = re.compile(r"[\u4e00-\u9fff]")
IDLIKE = re.compile(r"^[A-Za-z0-9_\-./]{1,3}[\d\-./]*$")


def flatten(node, out, depth=0):
    """static = {表: {字段: {原文: 译文}}}；names = {原文: 译文}。"""
    if depth > 3 or not isinstance(node, dict):
        return
    for k, v in node.items():
        if isinstance(v, dict):
            flatten(v, out, depth + 1)
        elif isinstance(v, str):
            out.setdefault(k, v)


def main():
    ap = argparse.ArgumentParser(description="static/names 兜底灌进 ui_texts.__global__")
    ap.add_argument("--root", default="trans_latest")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    root = args.root
    ui_path = os.path.join(root, "ui_texts", "zh_Hans.json")
    ui = json.load(open(ui_path, encoding="utf-8"))
    g = ui.setdefault("__global__", {})

    merged = {}
    for name in ("static", "names"):
        p = os.path.join(root, name, "zh_Hans.json")
        if not os.path.exists(p):
            continue
        flat = {}
        flatten(json.load(open(p, encoding="utf-8")), flat)
        print(f"{name}: {len(flat)} 条原文")
        for k, v in flat.items():
            if len(k) == 1 or IDLIKE.match(k) or not HAN.search(k):
                continue
            merged.setdefault(k, v)

    added = skipped_have = skipped_single = 0
    for k, v in merged.items():
        if k in g:
            skipped_have += 1
            continue
        g[k] = v
        added += 1
    skipped_single = sum(1 for k in merged if len(k) == 1)

    print(f"可兜底 {len(merged)} 条：新增 {added}，已存在 {skipped_have}，跳过单字 {skipped_single}")
    print(f"__global__ 现有 {len(g)} 条")
    if args.dry_run:
        print("--dry-run，未写盘")
        return 0
    json.dump(ui, open(ui_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"已写入 {ui_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

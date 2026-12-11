#!/usr/bin/env python3
"""把 static / names / ui_texts 路径表全量兜底灌进 ui_texts 的 `__global__`（值级键）。

为什么需要：UIDumpMod 的 TMP 钩子只查 ui_texts（含 `__global__` 值级兜底），
不查 static / names 表。static 里的译文只服务 MasterData 字段、names 只服务说话人名，
两套通路互不相通 —— 于是「static 里明明有译文、界面上仍显日文」。
把三张表按「原文 → 译文」并进 `__global__`，任何 UI 上的同一条原文都能兜住。

为什么连 ui_texts 路径表自己也要兜底：路径表按运行时 Transform 全路径精确/后缀匹配，
预制体改版、场景根变化、(Clone) 形态不同都可能让整条失效。值级兜底不依赖路径，
只要原文一致就能命中。实测「討伐情報 / マナ燃料 / レアリティ」等就在路径表里有译文，
但运行时路径对不上，界面上一直显日文。

规则（幂等，可反复跑）：
  1. 只补 `__global__` 里还没有的原文键，绝不覆盖已人工精修的条目；
  2. 同一原文在多个路径下有不同译法时，取出现次数最多的（majority），
     次数相同取先出现的 —— 保证跨表口径一致，不让零散写法污染兜底表；
  3. 跳过单字 key —— 剧情正文是「一个字一个 TMP 对象」，单字 key 会命中正文单字，
     值多于 1 字时字格只有一格宽，会被 TMP 折行竖排、叠压对话框
     （实例：`__global__['朝']='早上'` 让「朝镜头露出…」变成竖排「早 / 上」）。
     对应 jp_lint 第 ④ 项检查；
  4. 跳过「无汉字编号型」原文（如 `Lv1-100-ド`）、预制体占位假文
     （`一二三四五…`、`テキストテキスト…`、`あいうえお…`、`ダミー…`）
     以及原文=译文的**自映射**（如 `Lv3-全-ド1`）—— 这些是设计稿占位或纯编号，
     翻译它们对值级兜底毫无意义，只会制造噪音。
"""
import argparse
import collections
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

HAN = re.compile(r"[\u4e00-\u9fff]")
IDLIKE = re.compile(r"^[A-Za-z0-9_\-./]{1,3}[\d\-./]*$")
PLACEHOLDER_JUNK = (
    "一二三四五",
    "テキストテキスト",
    "あいうえお",
    "ダミー",
    "五六七八九十",
    "七八九十一二三四",
)


def junk(key):
    return any(j in key for j in PLACEHOLDER_JUNK)


def flatten_static(node, out, depth=0):
    """static = {表: {字段: {原文: 译文}}}；names = {原文: 译文}。"""
    if depth > 3 or not isinstance(node, dict):
        return
    for k, v in node.items():
        if isinstance(v, dict):
            flatten_static(v, out, depth + 1)
        elif isinstance(v, str):
            out.setdefault(k, v)


def collect_ui_paths(ui):
    """ui_texts 所有非 __global__ 路径：{原文: Counter({译文: 次数})}"""
    votes = collections.defaultdict(collections.Counter)
    for path, entry in ui.items():
        if path == "__global__" or not isinstance(entry, dict):
            continue
        if "*" in path:  # 通配路径是 AbyssMod 自己的语法，原文同样值得兜底
            pass
        for k, v in entry.items():
            if isinstance(v, str):
                votes[k][v] += 1
    return votes


def count_han(s):
    return len(HAN.findall(s))


def main():
    ap = argparse.ArgumentParser(description="static/names/ui_texts 路径表兜底灌进 ui_texts.__global__")
    ap.add_argument("--root", default="trans_latest")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    root = args.root
    ui_path = os.path.join(root, "ui_texts", "zh_Hans.json")
    ui = json.load(open(ui_path, encoding="utf-8"))
    g = ui.setdefault("__global__", {})

    # 候选：{原文: 译文}，后写入的不会覆盖先写入的（setdefault 语义）
    merged = {}

    # 1) static + names（单一路径，直接取）
    for name in ("static", "names"):
        p = os.path.join(root, name, "zh_Hans.json")
        if not os.path.exists(p):
            continue
        flat = {}
        flatten_static(json.load(open(p, encoding="utf-8")), flat)
        print(f"{name}: {len(flat)} 条原文")
        for k, v in flat.items():
            merged.setdefault(k, v)

    # 2) ui_texts 路径表（多路径可能给不同译法 → 取多数）
    votes = collect_ui_paths(ui)
    multi = 0
    for k, counter in votes.items():
        if len(counter) > 1:
            multi += 1
        merged.setdefault(k, counter.most_common(1)[0][0])
    print(f"ui_texts 路径表: {len(votes)} 条原文（其中 {multi} 条存在多译法，取多数）")

    added = skipped_have = skipped_junk = skipped_single = skipped_id = 0
    for k, v in merged.items():
        if k in g:
            skipped_have += 1
            continue
        if len(k) == 1:
            skipped_single += 1
            continue
        if junk(k):
            skipped_junk += 1
            continue
        if k == v:  # 自映射（原文=译文）：值级兜底毫无意义，而且多含假名的编号串会污染 lint
            skipped_id += 1
            continue
        if IDLIKE.match(k):  # 纯英数编号型（Lv1-100-ド / item_0421）
            skipped_id += 1
            continue
        g[k] = v
        added += 1

    print(
        f"可兜底 {len(merged)} 条 → 新增 {added}，已存在 {skipped_have}，"
        f"单字 {skipped_single}，占位假文 {skipped_junk}，无汉字/编号型 {skipped_id}"
    )
    print(f"__global__ 现有 {len(g)} 条")
    if args.dry_run:
        print("--dry-run，未写盘")
        return 0
    json.dump(ui, open(ui_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"已写入 {ui_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

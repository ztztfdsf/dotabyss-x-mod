#!/usr/bin/env python3
"""对比两个 APK 的 global-metadata.dat 字符串集，按类别列出差异。

用法:
    py -3 tools/meta_diff.py <新APK> <旧APK> [--limit 60] [--dump 输出.json]

输出分类：
  - 新增/删除的 m_ 表
  - 新增 Api 实体 / SubScene
  - 新增含假名的文本（可翻译，重点）
  - 新增纯汉字日文文本（可能可翻译）
  - 剧情/活动关键词
"""
import argparse
import json
import re
import sys
import zipfile

META = "assets/bin/Data/Managed/Metadata/global-metadata.dat"
STR_RE = re.compile(rb"[\x20-\x7e\xe3-\xef\x80-\xbf]{6,}")
KANA_RE = re.compile(r"[\u3040-\u309f\u30a0-\u30ff]")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def strings_from_apk(path):
    with zipfile.ZipFile(path) as z:
        data = z.read(META)
    return {m.group().decode("utf-8", "replace") for m in STR_RE.finditer(data)}, len(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("new_apk")
    ap.add_argument("old_apk")
    ap.add_argument("--limit", type=int, default=60)
    ap.add_argument("--dump")
    args = ap.parse_args()

    sn, nlen = strings_from_apk(args.new_apk)
    so, olen = strings_from_apk(args.old_apk)
    add, rem = sn - so, so - sn
    print(f"metadata 大小: 新 {nlen:,}  旧 {olen:,}  ({nlen-olen:+,} B)")
    print(f"字符串数:     新 {len(sn):,}  旧 {len(so):,}   新增 {len(add):,}  删除 {len(rem):,}")

    def show(title, pred, limit=None):
        hits = sorted(s for s in add if pred(s))
        print(f"\n=== {title} ({len(hits)}) ===")
        for s in hits[: limit or args.limit]:
            print("  ", s.replace("\n", "\\n"))
        if len(hits) > (limit or args.limit):
            print(f"   ... 还有 {len(hits) - (limit or args.limit)} 条")

    show("新增 m_ 表", lambda s: s.startswith("m_") and len(s) < 60)
    show("新增 Api 实体 / SubScene", lambda s: ("Project.Api|" in s and "Entity" in s) or re.search(r"\|(Sub)?Scene$", s) is not None)
    show("新增含假名文本（可翻译，重点）", lambda s: KANA_RE.search(s) is not None and not s.startswith("Project."), 200)
    show("新增剧情/活动关键词", lambda s: re.search(r"WorldRaid|SkinGacha|EventStory|Novel|Serial", s) is not None and len(s) < 80)
    show("删除含假名文本", lambda s: s in rem and KANA_RE.search(s) is not None, 40)

    if args.dump:
        json.dump(
            {
                "added": sorted(add),
                "removed": sorted(rem),
                "meta_size": {"new": nlen, "old": olen},
            },
            open(args.dump, "w", encoding="utf-8"),
            ensure_ascii=False,
            indent=1,
        )
        print(f"\n已写出 {args.dump}")


if __name__ == "__main__":
    sys.exit(main())

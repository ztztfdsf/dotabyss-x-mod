"""MasterData 字段级翻译缺口审计。

判定口径（关键，曾经踩过两个坑）：
  1. **必须逐「表.字段」比对**，不能用全局值集。AbyssMod 按 `m_xxx.字段` 精确查表，
     一条日文在别的表出现过，不代表本表本字段能翻出来。
  2. **日文判定必须双路**：假名 ∪ 标记字（JapaneseOnlyKanji，268 个日式新字体）。
     只查假名会漏掉「三連灯火 / 訓練所 / 読書」这类纯汉字日文。

输出：
  <out>/missing.tsv   表 字段 日文原文
  <out>/report.txt    按表字段分组的缺口统计

用法：
  python tools/audit_missing.py \
      --masterdata _md/masterdata.dat \
      --interop    base/LemonLoader/runtime/interop/Il2CppProject.dll \
      [--static trans_latest/static/zh_Hans.json] \
      [--out _audit]
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from noaunpack import load as mload
from dotnetmeta import Meta

KANA = re.compile(r"[\u3040-\u309F\u30A0-\u30FF]")
CJK = re.compile(r"[\u3400-\u9FFF]")
ASSETISH = re.compile(r"^[0-9A-Za-z_\-./]{1,24}$")


def load_markers(repo_root):
    """从 src/UIDumpMod/Translation/JapaneseText.cs 解析标记字集合。"""
    p = os.path.join(repo_root, "src", "UIDumpMod", "Translation", "JapaneseText.cs")
    if not os.path.isfile(p):
        return set()
    src = open(p, encoding="utf-8").read()
    m = re.search(r'JapaneseOnlyKanji\s*=\s*\n?\s*"([^"]+)"', src)
    return set(m.group(1)) if m else set()


def cls_of(table):
    # m_character_action_skills -> MCharacterActionSkills
    # M 前缀漏掉会静默跳过整张表，造成「假 0 缺口」
    return "M" + "".join(p.capitalize() for p in table[2:].split("_"))


def main():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser()
    ap.add_argument("--masterdata", required=True)
    ap.add_argument("--interop", required=True)
    ap.add_argument("--static", default=os.path.join(repo_root, "trans_latest", "static", "zh_Hans.json"))
    ap.add_argument("--out", default=os.path.join(repo_root, "_audit"))
    a = ap.parse_args()

    markers = load_markers(repo_root)
    print(f"标记字: {len(markers)}")

    def is_jp(v):
        return bool(KANA.search(v)) or any(c in markers for c in v)

    md = mload(a.masterdata)
    static = json.load(open(a.static, encoding="utf-8-sig"))

    fm = {}
    for full, fields, _ in Meta(a.interop).types():
        if "Master.NoaMessagePack" in full:
            fm[full.rsplit(".", 1)[-1]] = [
                x[len("NativeFieldInfoPtr_"):] for x in fields if x.startswith("NativeFieldInfoPtr_")
            ]

    rows_out, report = [], []
    for table in sorted(md):
        rows = md[table]
        if not isinstance(rows, list) or not rows:
            continue
        ncol = max(len(r) if isinstance(r, list) else 0 for r in rows)
        flds = fm.get(cls_of(table), [])
        srow = static.get(table, {})
        for col in range(ncol):
            vals = {
                r[col]
                for r in rows
                if isinstance(r, list) and col < len(r) and isinstance(r[col], str) and r[col]
            }
            vals = {v for v in vals if not ASSETISH.match(v) and is_jp(v)}
            if not vals:
                continue
            name = flds[col] if col < len(flds) else f"col{col}"
            have = set(srow.get(name, {}).keys())
            miss = sorted(vals - have)
            if miss:
                report.append((len(miss), len(vals), table, name))
                rows_out.extend(f"{table}\t{name}\t{v}" for v in miss)

    report.sort(reverse=True)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "missing.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("table\tfield\tjp\n")
        f.write("\n".join(rows_out))
        f.write("\n")

    lines = [f"未译文本：{len(rows_out)} 条，涉及 {len(report)} 个表字段", "",
             f"{'缺':>5}/{'总':>5}  表.字段", "-" * 70]
    lines += [f"{m:>5}/{t:<5}  {tb}.{n}" for m, t, tb, n in report]
    txt = "\n".join(lines)
    with open(os.path.join(a.out, "report.txt"), "w", encoding="utf-8") as f:
        f.write(txt)
    print(txt)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()

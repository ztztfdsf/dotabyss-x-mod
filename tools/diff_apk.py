"""逐条目比两个 APK 的差异（新增/删除/内容变化）。

用法：
    py -3 tools/diff_apk.py <旧包> <新包>
    py -3 tools/diff_apk.py <旧包> <新包> --ignore assets/LemonLoader/

默认忽略 LemonLoader 注入层与 META-INF（那不是官方内容，比了没意义）。
"""
import sys
import zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def entries(path, ignore_prefix):
    z = zipfile.ZipFile(path)
    out = {}
    for i in z.infolist():
        n = i.filename
        if n.endswith("/") or n.startswith("META-INF/"):
            continue
        if any(n.startswith(p) for p in ignore_prefix):
            continue
        out[n] = i
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ignore = ["assets/LemonLoader/"]
    if "--ignore" in sys.argv:
        k = sys.argv.index("--ignore")
        ignore = sys.argv[k + 1:k + 2] or ignore
    if len(args) < 2:
        sys.exit("用法: py -3 tools/diff_apk.py <旧包> <新包> [--ignore 前缀]")

    old_p, new_p = args[0], args[1]
    old = entries(old_p, ignore)
    new = entries(new_p, ignore)

    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    changed = [(k, old[k].file_size, new[k].file_size)
               for k in sorted(set(new) & set(old))
               if new[k].CRC != old[k].CRC]

    print(f"{old_p} -> {new_p}")
    print(f"新增 {len(added)} / 删除 {len(removed)} / 内容变化 {len(changed)}")
    print("--- 新增 ---")
    for k in added[:40]:
        print("  +", k, new[k].file_size)
    print("--- 删除 ---")
    for k in removed[:30]:
        print("  -", k)
    print("--- 变化（按体积差）---")
    for k, o, n in sorted(changed, key=lambda x: -abs(x[2] - x[1]))[:40]:
        print(f"  ~ {k}  {o} -> {n}  ({n - o:+d})")


if __name__ == "__main__":
    main()
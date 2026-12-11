import zipfile, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
NEW = zipfile.ZipFile("official-new.apk")
OLD = zipfile.ZipFile(sys.argv[1])
PRE = "assets/LemonLoader/"
new = {i.filename: i for i in NEW.infolist() if not i.filename.endswith("/")}
old = {i.filename: i for i in OLD.infolist() if not i.filename.endswith("/") and not i.filename.startswith(PRE) and not i.filename.startswith("META-INF/")}
added = sorted(set(new) - set(old))
removed = sorted(set(old) - set(new))
changed = []
for k in sorted(set(new) & set(old)):
    if new[k].CRC != old[k].CRC:
        changed.append((k, old[k].file_size, new[k].file_size))
print(f"新增 {len(added)} / 删除 {len(removed)} / 内容变化 {len(changed)}")
print("--- 新增 ---")
for k in added[:40]: print("  +", k, new[k].file_size)
print("--- 删除 ---")
for k in removed[:30]: print("  -", k)
print("--- 变化（按体积差）---")
for k, o, n in sorted(changed, key=lambda x: -abs(x[2]-x[1]))[:40]:
    print(f"  ~ {k}  {o} -> {n}  ({n-o:+d})")

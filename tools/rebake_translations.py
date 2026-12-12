"""把 translations/ 重烤进已构建的 APK（纯 zip 层替换译文，不动 dex / arsc / manifest）。

用途：译文只更新、APK 结构不变时，不必重跑 apktool 全流程，
      直接在已签名的中间包上换掉译文条目，再 zipalign + apksigner 即可。

用法：
  python tools/rebake_translations.py <源APK> <输出APK> [--translations 目录]

典型流程：
  python tools/rebake_translations.py out/base.apk out/_unsigned.apk
  zipalign -p -f 4 out/_unsigned.apk out/_aligned.apk
  apksigner sign ... --out out/final.apk out/_aligned.apk
"""
import argparse
import os
import sys
import zipfile

PREFIX = "assets/LemonLoader/deployment/UserData/AbyssMod/translations/"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src_apk")
    ap.add_argument("out_apk")
    ap.add_argument("--translations", default="translations")
    a = ap.parse_args()

    if not os.path.isfile(a.src_apk):
        sys.exit(f"源 APK 不存在: {a.src_apk}")
    if not os.path.isdir(a.translations):
        sys.exit(f"译文目录不存在: {a.translations}")

    new_files = []
    for root, _, fs in os.walk(a.translations):
        for f in fs:
            full = os.path.join(root, f)
            rel = os.path.relpath(full, a.translations).replace("\\", "/")
            new_files.append((PREFIX + rel, full))
    new_files.sort()
    print(f"新译文文件: {len(new_files)}")

    zin = zipfile.ZipFile(a.src_apk)
    old = [n for n in zin.namelist() if n.startswith(PREFIX)]
    print(f"旧译文条目: {len(old)}")

    kept = 0
    with zipfile.ZipFile(a.out_apk, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            if info.filename.startswith(PREFIX):
                continue
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zi.internal_attr = info.internal_attr
            zi.create_system = info.create_system
            zout.writestr(zi, zin.read(info.filename))
            kept += 1
        print(f"保留条目: {kept}")
        for arc, full in new_files:
            zi = zipfile.ZipInfo(arc, date_time=(2026, 11, 30, 22, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            with open(full, "rb") as f:
                zout.writestr(zi, f.read())

    print(f"写出: {a.out_apk}  {os.path.getsize(a.out_apk)} B")
    # Android 11+ 硬要求：resources.arsc 必须 STORE，压缩了会 -124 装不上。
    # 本脚本靠继承源条目的 compress_type，母包若是压缩的就直接带出去——所以必须断言。
    with zipfile.ZipFile(a.out_apk) as zc:
        if zc.getinfo("resources.arsc").compress_type != zipfile.ZIP_STORED:
            sys.exit("resources.arsc 不是 STORE，Android 11+ 会拒装（-124）。母包可能本身就是压的，先用 check_apk.py 查")
    print("resources.arsc = STORE OK")


if __name__ == "__main__":
    main()

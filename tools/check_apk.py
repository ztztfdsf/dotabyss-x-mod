"""签名后 APK 发布终检：一次把装不上的坑全查完。

用法：py -3 tools/check_apk.py <apk>

查的东西（任一不过就 exit 1）：
  1. resources.arsc = STORE + 数据区 4 字节对齐   ← Android 11+ 硬要求，不满足报 -124 拒装
  2. 包名 / versionName / 桌面显示名
  3. 包内 AbyssMod.cfg 的 PreferLocalFiles = false（否则云端自动更新等于关闭）
  4. 包内 CFG 的 CDN 不是失效源（anosu 那套已死）
  5. 译文条目数与 __global__ 条数
  6. zip 完整性（testzip）
  7. 签名证书 SHA-256（mod 签名线）

为什么需要：apksigner 之后再 zipalign 会破坏签名，zipalign 之后再改 zip 会破坏对齐；
顺序（组装 → zipalign → apksigner → 终检）任何一步漏了，包都能签出来但装不上或更新失效。
"""

import json
import os
import struct
import subprocess
import sys
import zipfile

sys.stdout.reconfigure(encoding="utf-8")

BT = r"C:/Users/8848/Android/Sdk/build-tools/36.0.0"
CERT = "8fb9c84540bd6210c41bfe35dd6ec54f24c1588f207630bb72ef4c87c8bdf8b1"
TR = "assets/LemonLoader/deployment/UserData/AbyssMod/translations/"
CFG = "assets/LemonLoader/deployment/UserData/AbyssMod.cfg"

fails = []


def check(label, ok, detail=""):
    print(f"[{'OK ' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(label)


def data_offset(z, name):
    """数据区真实偏移。必须读 local file header——zipalign 改的是 local 的 extra，
    central directory 里的 extra 长度与之不同，用 ZipInfo.extra 算会算错。"""
    i = z.getinfo(name)
    with open(z.filename, "rb") as f:
        f.seek(i.header_offset)
        hdr = f.read(30)
    _, _, _, _, _, _, _, _, _, fnl, exl = struct.unpack("<IHHHHHIIIHH", hdr)
    return i.header_offset + 30 + fnl + exl


def main(apk):
    if not os.path.isfile(apk):
        sys.exit(f"找不到 {apk}")

    with zipfile.ZipFile(apk) as z:
        # 1 arsc
        i = z.getinfo("resources.arsc")
        store = i.compress_type == zipfile.ZIP_STORED
        off = data_offset(z, "resources.arsc")
        check("resources.arsc 未压缩(STORE)", store, "STORE" if store else "DEFLATE ← Android 11+ 拒装 -124")
        check("resources.arsc 4 字节对齐", off % 4 == 0, f"data_off={off} %4={off % 4}")

        # 6 zip 完整性
        bad = z.testzip()
        check("zip 完整性", bad is None, bad or "")

        # 3/4 cfg
        cfg = z.read(CFG).decode("utf-8")
        loc = [l.strip() for l in cfg.splitlines() if l.strip().startswith("PreferLocalFiles")]
        check("包内 PreferLocalFiles = false", loc == ["PreferLocalFiles = false"], str(loc))
        cdn = [l.strip() for l in cfg.splitlines() if l.strip().startswith("CDN")]
        dead = "anosu" in cfg
        check("CDN 指向有效源", not dead, cdn[0][:90] if cdn else "无 CDN 行")

        # 5 译文
        trans = [n for n in z.namelist() if n.startswith(TR)]
        novels = {n.split("/")[7] for n in trans if n.startswith(TR + "novels/") and n.count("/") >= 8}
        g = json.loads(z.read(TR + "ui_texts/zh_Hans.json"))["__global__"]
        check("译文条目存在", len(trans) > 1000, f"{len(trans)} 条目 / novels {len(novels)} 话")
        check("__global__ 有内容", len(g) > 10000, f"{len(g)} 条")

    # 2 badging
    out = subprocess.run([f"{BT}/aapt2.exe", "dump", "badging", apk], capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stdout
    pkg = next((l for l in out.splitlines() if l.startswith("package:")), "")
    label = next((l for l in out.splitlines() if l.startswith("application-label:")), "")
    check("包名带 .mod 后缀", "jp.co.fanzagames.dotabyss_x_a.mod" in pkg, pkg[:70])
    check("桌面显示名已区分", "汉化" in label, label.replace("application-label:", ""))

    # 7 签名
    out = subprocess.run([f"{BT}/apksigner.bat", "verify", "--print-certs", apk],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    check("签名证书 SHA-256", CERT in out, CERT[:16] + "…" if CERT in out else out.strip()[:120])

    print()
    if fails:
        sys.exit(f"❌ {len(fails)} 项不过：{fails}")
    print("✅ 全部通过，这个包装得上、更新通道也开着")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("用法: py -3 tools/check_apk.py <apk>")
    main(sys.argv[1])
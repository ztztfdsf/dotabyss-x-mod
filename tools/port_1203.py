"""1.20.3 移植：官方 1.20.3 + 上一版 mod 的 LemonLoader 树 → 纯 zip 层组装。

用法：py -3 tools/port_1203.py

输入（脚本内常量，版本升级时改）：
  官方包      build/official-1.20.3.apk
  apktool 产物 build/rebuilt-1203.apk     （manifest 包名/权限已改 .mod、dex UA 正则已改）
  上一版 mod  release/dotabyss-1.20.2-mod-v28-zh.apk   （LemonLoader 树来源）

手术点：
  manifest    包名 + 2 个自定义权限 + 3 个 provider authority 全部加 .mod（apktool 重编完成）
  dex         AuthWebViewKt UA 正则加 \\.mod$|（apktool 重编完成）
  lib         删 armeabi-v7a / x86；libmain.so 换 LemonLoader 引导库
  Toast       AbyssMod.dll 版本串 1.20.1 → 1.20.3（同长 UTF-16 才换）
  译文        trans_latest 全量烤入 deployment/UserData/AbyssMod/translations/
"""
import os
import sys
import time
import zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(REPO, "build")
OFFICIAL = os.path.join(BUILD, "official-1.20.3.apk")
REBUILT = os.path.join(BUILD, "rebuilt-1203.apk")
PREV_MOD = os.path.join(REPO, "release", "dotabyss-1.20.2-mod-v28-zh.apk")
OUT = os.path.join(BUILD, "out-v29-unsigned.apk")
TRANS = os.path.join(REPO, "trans_latest")
PREFIX = "assets/LemonLoader/deployment/UserData/AbyssMod/translations/"
REPLACE = {"AndroidManifest.xml", "classes.dex", "classes2.dex", "resources.arsc"}
LIBMAIN = "lib/arm64-v8a/libmain.so"
OLD_VER, NEW_VER = "1.20.2", "1.20.3"
SKIP_PREFIX = ("META-INF/", "lib/armeabi-v7a/", "lib/x86/", "lib/x86_64/")

OUR_DLLS = {
    "assets/LemonLoader/deployment/Mods/UIDumpMod/UIDumpMod.dll":
        os.path.join(REPO, "src", "UIDumpMod", "bin", "Release", "net10.0", "UIDumpMod.dll"),
}


def main():
    zo = zipfile.ZipFile(OFFICIAL)
    zr = zipfile.ZipFile(REBUILT)
    zp = zipfile.ZipFile(PREV_MOD)

    replaced = {i.filename: i for i in zr.infolist()}
    missing = REPLACE - set(replaced)
    if missing:
        sys.exit(f"rebuilt 包缺 {missing}")

    exported = set()
    stats = {"official": 0, "replaced": 0, "lemon": 0, "trans": 0}

    MUST_STORE = {"resources.arsc"}

    def put(name, data, src=None):
        if name in MUST_STORE or (src is not None and src.compress_type == zipfile.ZIP_STORED):
            zi = zipfile.ZipInfo(name, (src.date_time if src else time.localtime()[:6]))
            zi.compress_type = zipfile.ZIP_STORED
        else:
            zi = zipfile.ZipInfo(name, (src.date_time if src else time.localtime()[:6]))
            zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16
        out.writestr(zi, data)

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for i in zo.infolist():
            if i.filename.endswith("/"):
                continue
            if any(i.filename.startswith(s) for s in SKIP_PREFIX):
                continue
            if i.filename == LIBMAIN:
                continue
            if i.filename.startswith("res/") or i.filename in REPLACE:
                continue
            put(i.filename, zo.read(i.filename), i)
            stats["official"] += 1
            exported.add(i.filename)

        for i in zr.infolist():
            if i.filename.endswith("/"):
                continue
            if not (i.filename.startswith("res/") or i.filename in REPLACE):
                continue
            put(i.filename, zr.read(i.filename), i)
            stats["replaced"] += 1
            exported.add(i.filename)

        for i in zp.infolist():
            if not i.filename.startswith("assets/LemonLoader/") or i.filename.endswith("/"):
                continue
            if i.filename.startswith(PREFIX):
                continue
            data = zp.read(i.filename)
            if i.filename in OUR_DLLS:
                src_dll = OUR_DLLS[i.filename]
                if not os.path.exists(src_dll):
                    sys.exit(f"找不到本地编译产物 {src_dll}")
                data = open(src_dll, "rb").read()
                print(f"{i.filename} <- 本地编译产物 {len(data):,} B")
            if i.filename.endswith("AbyssMod.cfg"):
                data = _force_cloud_cfg(data)
            put(i.filename, data, i)
            stats["lemon"] += 1

        put(LIBMAIN, zp.read(LIBMAIN), zp.getinfo(LIBMAIN))
        print(f"libmain.so <- 旧 mod，{len(zp.read(LIBMAIN))} B")

        for root, _, fs in os.walk(TRANS):
            for f in fs:
                p = os.path.join(root, f)
                rel = os.path.relpath(p, TRANS).replace(os.sep, "/")
                put(PREFIX + rel, open(p, "rb").read())
                stats["trans"] += 1

    print("组装完成:", {k: v for k, v in stats.items()})
    print(f"{OUT}  {os.path.getsize(OUT):,} B")

    _bump_toast(OUT)
    _verify_arsc(OUT)


def _verify_arsc(apk):
    with zipfile.ZipFile(apk) as z:
        try:
            i = z.getinfo("resources.arsc")
        except KeyError:
            sys.exit("包内没有 resources.arsc")
        if i.compress_type != zipfile.ZIP_STORED:
            sys.exit("resources.arsc 不是 STORE，Android 11+ 会拒装（-124）")
    print("resources.arsc = STORE OK（4 字节对齐由 zipalign -p -f 4 完成）")


def _force_cloud_cfg(data):
    import re
    s = data.decode("utf-8")
    new, n = re.subn(r"(?m)^(\s*PreferLocalFiles\s*=\s*)\S+\s*$", r"\1false", s)
    if n != 1:
        sys.exit(f"AbyssMod.cfg 里 PreferLocalFiles 命中 {n} 处（应为 1），不改了，先人工看")
    if re.search(r"(?m)^\s*PreferLocalFiles\s*=\s*true", new):
        sys.exit("AbyssMod.cfg 强制写 false 失败")
    return new.encode("utf-8")


def _bump_toast(apk):
    target = "assets/LemonLoader/deployment/Mods/AbyssMod/AbyssMod.dll"
    z = zipfile.ZipFile(apk)
    d = z.read(target)
    o, n = OLD_VER.encode("utf-16-le"), NEW_VER.encode("utf-16-le")
    c = d.count(o)
    if c != 1:
        print(f"!! Toast 串命中 {c} 处（不是 1），跳过版本串替换")
        return
    nd = d.replace(o, n, 1)
    tmp = apk + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for i in z.infolist():
            data = nd if i.filename == target else z.read(i.filename)
            out.writestr(i, data)
    z.close()
    os.replace(tmp, apk)
    print(f"Toast {OLD_VER} -> {NEW_VER} OK")


if __name__ == "__main__":
    main()

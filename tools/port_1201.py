"""1.20.1 移植：官方 1.20.1 + 上一版 mod 的 LemonLoader 树 → 纯 zip 层组装。

用法：py -3 tools/port_1201.py

输入（脚本内常量，版本升级时改）：
  官方包      build/official-1.20.1.apk
  apktool 产物 build/rebuilt-1201.apk     （manifest 包名/权限已改 .mod、dex UA 正则已改）
  上一版 mod  release/dotabyss-1.19.1-mod-v26-zh_V2.apk   （LemonLoader 树来源）

手术点（对比 1.19.0 的增量点：**权限名也要加 .mod**，否则装官方包时
INSTALL_FAILED_DUPLICATE_PERMISSION —— 两个包都声明 jp.co.fanzagames.dotabyss_x_a.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION）：
  manifest    包名 + 2 个自定义权限 + 3 个 provider authority 全部加 .mod（apktool 重编完成）
  dex         AuthWebViewKt UA 正则加 \\.mod$|（apktool 重编完成）
  lib         删 armeabi-v7a / x86；libmain.so 换 LemonLoader 引导库
  Toast       AbyssMod.dll 版本串 1.19.1 → 1.20.1（同长 UTF-16 才换）
  译文        trans_latest 全量烤入 deployment/UserData/AbyssMod/translations/
"""
import os
import sys
import time
import zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(REPO, "build")
OFFICIAL = os.path.join(BUILD, "official-1.20.1.apk")
REBUILT = os.path.join(BUILD, "rebuilt-1201.apk")
PREV_MOD = os.path.join(REPO, "release", "dotabyss-1.19.1-mod-v26-zh_V2.apk")
OUT = os.path.join(BUILD, "out-v27-unsigned.apk")
TRANS = os.path.join(REPO, "trans_latest")
PREFIX = "assets/LemonLoader/deployment/UserData/AbyssMod/translations/"
REPLACE = {"AndroidManifest.xml", "classes.dex", "classes2.dex", "resources.arsc"}
# apktool 重编的 res/ 与 resources.arsc 是**自洽的一套**：只换 arsc 不换 res 会在启动时
# 抛 Resources$NotFoundException（res/xml/network_security_config.xml），所以 res/ 必须一起换；
# 而且官方包的 res 是混淆名（res/0C.xml），重编 arsc 指向标准路径，两套混搭必崩 → res 全部用 rebuilt。
# 官方包里的 libmain.so 是 6.7KB stub，必须换成 LemonLoader 引导库
LIBMAIN = "lib/arm64-v8a/libmain.so"
OLD_VER, NEW_VER = "1.19.1", "1.20.1"
SKIP_PREFIX = ("META-INF/", "lib/armeabi-v7a/", "lib/x86/", "lib/x86_64/")

# 我们自己写的 mod（hook 代码）用本地最新编译产物，**不用**上一版包里那份旧 DLL。
# 不同步就会“改了代码、包肉还是旧的”——历史踩过：
# 改成修纹章名后重打包，装上去 LEAK 照旧，因为包里还是旧 DLL。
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

    # Android 11+ 硬要求：resources.arsc 必须 STORE（不压缩）+ 4 字节对齐，
    # 否则装包直接报 -124 `Targeting R+ (version 30 and above) requires the
    # resources.arsc of installed APKs to be stored uncompressed and aligned on a 4-byte boundary`。
    MUST_STORE = {"resources.arsc"}

    def put(name, data, src=None):
        """写条目；MUST_STORE 里的用 STORED，其余兼容源条目的压缩方式。"""
        if name in MUST_STORE or (src is not None and src.compress_type == zipfile.ZIP_STORED):
            zi = zipfile.ZipInfo(name, (src.date_time if src else time.localtime()[:6]))
            zi.compress_type = zipfile.ZIP_STORED
        else:
            zi = zipfile.ZipInfo(name, (src.date_time if src else time.localtime()[:6]))
            zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16
        out.writestr(zi, data)

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        # 1) 官方包全量（跳 META-INF / 32 位库 / res）
        #    res 必须整体用 apktool 重编的：官方包 res 是混淆文件名（res/0C.xml），
        #    重编 arsc 指向的是标准路径（res/xml/network_security_config.xml），两套混搭会启动崩。
        for i in zo.infolist():
            if i.filename.endswith("/"):
                continue
            if any(i.filename.startswith(s) for s in SKIP_PREFIX):
                continue
            if i.filename == LIBMAIN:  # 稍后换引导库，避免 zip 重名条目
                continue
            if i.filename.startswith("res/") or i.filename in REPLACE:
                continue  # 从 rebuilt 写
            put(i.filename, zo.read(i.filename), i)
            stats["official"] += 1
            exported.add(i.filename)

        # 1b) rebuilt 的 res/ + manifest + dex + arsc（自洽的一套）
        for i in zr.infolist():
            if i.filename.endswith("/"):
                continue
            if not (i.filename.startswith("res/") or i.filename in REPLACE):
                continue
            put(i.filename, zr.read(i.filename), i)
            stats["replaced"] += 1
            exported.add(i.filename)

        # 2) 上一版 mod 的 LemonLoader 树（跳过译文目录，后面按权威树重烤）
        for i in zp.infolist():
            if not i.filename.startswith("assets/LemonLoader/") or i.filename.endswith("/"):
                continue
            if i.filename.startswith(PREFIX):
                continue
            data = zp.read(i.filename)
            # 我们自己写的 mod DLL：用本地编译产物替换（缺了直接报错，不允许静默用旧款）
            if i.filename in OUR_DLLS:
                src_dll = OUR_DLLS[i.filename]
                if not os.path.exists(src_dll):
                    sys.exit(f"找不到本地编译产物 {src_dll}\n先跑：dotnet build src/UIDumpMod -c Release -p:GameTree=build/dl-1190.out")
                data = open(src_dll, "rb").read()
                print(f"{i.filename} <- 本地编译产物 {len(data):,} B")
            # 包内 cfg 必须开启云端覆盖本地（上游 untl 包里是 true，不能照抄）
            if i.filename.endswith("AbyssMod.cfg"):
                data = _force_cloud_cfg(data)
            put(i.filename, data, i)
            stats["lemon"] += 1

        # 3) libmain.so：arm64 用旧 mod 的引导库
        put(LIBMAIN, zp.read(LIBMAIN), zp.getinfo(LIBMAIN))
        print(f"libmain.so <- 旧 mod，{len(zp.read(LIBMAIN))} B")

        # 4) 译文全量
        for root, _, fs in os.walk(TRANS):
            for f in fs:
                p = os.path.join(root, f)
                rel = os.path.relpath(p, TRANS).replace(os.sep, "/")
                put(PREFIX + rel, open(p, "rb").read())
                stats["trans"] += 1

    print("组装完成:", {k: v for k, v in stats.items()})
    print(f"{OUT}  {os.path.getsize(OUT):,} B")

    # 5) Toast 版本串（必须在 zip 外改，单独重写那个条目）
    _bump_toast(OUT)

    # 6) 硬门禁：arsc 必须 STORE（对齐交给后面的 zipalign）
    _verify_arsc(OUT)


def _verify_arsc(apk):
    """resources.arsc 必须是 STORE（不压缩），否则 Android 11+ 直接拒装。

    报错现场：`-124: Failed parse during installPackageLI: Targeting R+ (version 30
    and above) requires the resources.arsc of installed APKs to be stored uncompressed
    and aligned on a 4-byte boundary`。
    压缩方式在打包阶段定，4 字节对齐由随后的 zipalign 做，两者都不做就装不上。
    """
    with zipfile.ZipFile(apk) as z:
        try:
            i = z.getinfo("resources.arsc")
        except KeyError:
            sys.exit("包内没有 resources.arsc")
        if i.compress_type != zipfile.ZIP_STORED:
            sys.exit("resources.arsc 不是 STORE，Android 11+ 会拒装（-124）")
    print("resources.arsc = STORE OK（4 字节对齐由 zipalign -p -f 4 完成）")


def _force_cloud_cfg(data):
    """把包内 AbyssMod.cfg 的 PreferLocalFiles 强制写成 false。

    为什么必须强制：法那么包里的 LemonLoader 树来自上一版 mod，而早些版本的
    包内 cfg 写的是 `PreferLocalFiles = true`——那就是“本地文件存在就跳过清单哈希”，
    云端改了旧文件永远不会覆盖，自动更新等于关闭。发出去的包必须是 false，
    否则用户装完永远拿不到新译文。写不对就直接报错，不允许静默带走。
    """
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

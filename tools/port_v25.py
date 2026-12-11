"""1.19.0 移植 v25：官方 1.19.0 包 + v24 的 LemonLoader 树 → 纯 zip 层组装。

【这是 1.19.0 那次移植的历史脚本，下次版本升级请当模板改，不要直接跑】

用法：py -3 tools/port_v25.py <官方新包.apk> <上一版mod包.apk>
手术面：
  manifest   包名 .mod（versionCode/Name 官方已带）
  arsc       package name → .mod（定长 char16[128] 原地覆写，尺寸不变）
  dex        AuthWebViewKt UA 正则前加 \\.mod$|（dex 字符串变长 → 必须重算 dex，用 smali 重汇编）
  lib        删 armeabi-v7a；libmain.so 换回 LemonLoader 的 1.27MB 引导库
  Toast      AbyssMod.dll 版本串（同长 UTF-16，长度不等则跳过）
  译文       trans_latest 全量烤入
"""
import json, os, re, shutil, struct, subprocess, sys, time, zipfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(REPO, 'build')
TREE = os.path.join(BUILD, 'tree-1190-mod')
TOOLS = r'G:\工具等其他文件存放处\安卓mod工具'
TRANS = os.path.join(REPO, 'trans_latest')
PKG_NEW = 'jp.co.fanzagames.dotabyss_x_a.mod'
PREFIX = 'assets/LemonLoader/deployment/UserData/AbyssMod/translations/'
OLD_VER, NEW_VER = '1.18.0', '1.19.0'   # 版本升级时改这两行


def unzip_all(z, dst, skip=()):
    for i in z.infolist():
        if i.filename.endswith('/') or any(i.filename.startswith(s) for s in skip):
            continue
        p = os.path.join(dst, i.filename)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'wb').write(z.read(i.filename))


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    OFF, V24 = sys.argv[1], sys.argv[2]
    if os.path.isdir(TREE):
        # 不删旧树，改名归档（规矩：删=转移）
        arch = TREE + '.old-' + time.strftime('%Y%m%d-%H%M%S')
        os.rename(TREE, arch)
        print('旧装配树已改名归档:', arch)
    os.makedirs(TREE)
    zo = zipfile.ZipFile(OFF); z24 = zipfile.ZipFile(V24)

    # 1. 官方 1.19.0 全量（跳过签名块 + v7a）
    unzip_all(zo, TREE, skip=('META-INF/', 'lib/armeabi-v7a/'))
    print('官方 1.19.0 解包 OK')

    # 2. v24 的 LemonLoader 树整体继承（含 runtime/interop 198、Mods、payload.json）
    n = 0
    for i in z24.infolist():
        if not i.filename.startswith('assets/LemonLoader/') or i.filename.endswith('/'):
            continue
        p = os.path.join(TREE, i.filename)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'wb').write(z24.read(i.filename)); n += 1
    print('LemonLoader 继承', n, '条')

    # 3. manifest：包名 .mod（versionCode/Name 官方已是 37/1.19.0）
    mf = os.path.join(TREE, 'AndroidManifest.xml')
    d = bytearray(open(mf, 'rb').read())
    s = d.decode('utf-16-le', 'ignore')
    assert s.count('jp.co.fanzagames.dotabyss_x_a') >= 1
    # 字符串池里逐个替换（长度前缀随字串长度变化：UTF-16 串前有 u16len）
    cnt = 0
    for m in reversed(list(re.finditer('jp\\.co\\.fanzagames\\.dotabyss_x_a(?!\\.mod)', s))):
        pass
    # 直接做字节替换：UTF-16LE 的 "_x_a" 后面紧跟 "\0\0"（串结束）的，才是包名串本身（不含 authorities 后缀）
    src = 'jp.co.fanzagames.dotabyss_x_a'.encode('utf-16-le')
    dst = PKG_NEW.encode('utf-16-le')
    out = bytearray(); i = 0; k = 0
    while True:
        j = d.find(src, i)
        if j < 0:
            out += d[i:]; break
        # 看后面是不是串结束
        if d[j + len(src):j + len(src) + 2] == b'\x00\x00':
            # 长度前缀在 j-2（u16 char count）
            ln = struct.unpack_from('<H', d, j - 2)[0]
            assert ln == len('jp.co.fanzagames.dotabyss_x_a'), (ln, hex(j))
            out += d[i:j - 2] + struct.pack('<H', len(PKG_NEW)) + dst
            i = j + len(src); k += 1
        else:
            out += d[i:j + len(src)]; i = j + len(src)
    open(mf, 'wb').write(out)
    print('manifest 包名改写', k, '处；尺寸', len(d), '->', len(out))

    # 4. arsc：package name 原地覆写
    ap = os.path.join(TREE, 'resources.arsc')
    d = bytearray(open(ap, 'rb').read())
    p = 12; pkg_off = None
    while p < len(d):
        ct, hs, cs = struct.unpack_from('<HHI', d, p)
        if ct == 0x0200:
            pkg_off = p; break
        p += cs
    name_off = pkg_off + 12
    old = d[name_off:name_off + 256].decode('utf-16-le').rstrip('\0')
    u = PKG_NEW.encode('utf-16-le') + b'\0\0'
    d[name_off:name_off + 256] = u + b'\0' * (256 - len(u))
    open(ap, 'wb').write(d)
    print('arsc package:', old, '->', d[name_off:name_off + 256].decode('utf-16-le').rstrip('\0'))

    # 5. libmain.so 换回 LemonLoader 引导库
    lm = os.path.join(TREE, 'lib', 'arm64-v8a', 'libmain.so')
    print('libmain.so 官方', os.path.getsize(lm), end=' -> ')
    open(lm, 'wb').write(z24.read('lib/arm64-v8a/libmain.so'))
    print(os.path.getsize(lm))

    # 6. Toast 版本串
    ad = os.path.join(TREE, 'assets/LemonLoader/deployment/Mods/AbyssMod/AbyssMod.dll')
    d = open(ad, 'rb').read()
    o, n_ = OLD_VER.encode('utf-16-le'), NEW_VER.encode('utf-16-le')
    c = d.count(o)
    if c != 1:
        print('!! Toast 串命中', c, '处，跳过')
    else:
        open(ad, 'wb').write(d.replace(o, n_, 1)); print(f'Toast {OLD_VER} -> {NEW_VER}')

    # 7. 译文全量烤入（目录已新建为空，不删任何东西）
    tdir = os.path.join(TREE, PREFIX)
    os.makedirs(tdir, exist_ok=True)
    n = 0
    for root, _, fs in os.walk(TRANS):
        for f in fs:
            rel = os.path.relpath(os.path.join(root, f), TRANS)
            p = os.path.join(tdir, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'wb').write(open(os.path.join(root, f), 'rb').read()); n += 1
    print('译文烤入', n, '文件')


if __name__ == '__main__':
    main()

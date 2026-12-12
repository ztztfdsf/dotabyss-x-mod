"""在未翻译母包上做 zip 层替换，烤入：完整译文 + 新 cfg(PreferLocalFiles=false) + 新 UIDumpMod.dll。

不动 dex / arsc / manifest，只换 assets 下这三类条目。

用法：
    py -3 tools/rebake_v25_zh.py                     # 默认读 release/ 里的 untl 母包
    py -3 tools/rebake_v25_zh.py <src.apk> <out.apk>
"""
import hashlib
import os
import sys
import zipfile

sys.stdout.reconfigure(encoding='utf-8')

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, 'release', 'dotabyss-1.19.0-mod-v25-untl.apk')
OUT = os.path.join(REPO, 'build', 'out-v25-zh-unsigned.apk')
TR_DIR = os.path.join(REPO, 'translations')
UIDUMP = os.path.join(REPO, 'src', 'UIDumpMod', 'bin', 'Release', 'net10.0', 'UIDumpMod.dll')

TR_PREFIX = 'assets/LemonLoader/deployment/UserData/AbyssMod/translations/'
CFG_ENTRY = 'assets/LemonLoader/deployment/UserData/AbyssMod.cfg'
UIDUMP_ENTRY = 'assets/LemonLoader/deployment/Mods/UIDumpMod/UIDumpMod.dll'


def build_cfg():
    z = zipfile.ZipFile(SRC)
    raw = z.read(CFG_ENTRY).decode('utf-8')
    out = []
    hit = 0
    for line in raw.splitlines():
        if line.strip().startswith('PreferLocalFiles'):
            out.append('PreferLocalFiles = false')
            hit += 1
        else:
            out.append(line)
    if hit != 1:
        sys.exit(f'cfg 里 PreferLocalFiles 匹配 {hit} 次，预期 1 次')
    return ('\r\n'.join(out) + '\r\n').encode('utf-8')


def main():
    global SRC, OUT
    if len(sys.argv) >= 3:
        SRC, OUT = sys.argv[1], sys.argv[2]
    if not os.path.isfile(SRC):
        sys.exit(f'缺未翻译母包: {SRC}')
    os.makedirs(os.path.dirname(OUT) or '.', exist_ok=True)
    cfg_new = build_cfg()
    files = []
    for root, _, fs in os.walk(TR_DIR):
        for f in fs:
            full = os.path.join(root, f)
            rel = os.path.relpath(full, TR_DIR).replace('\\', '/')
            files.append((TR_PREFIX + rel, full))
    files.sort()
    if not os.path.isfile(UIDUMP):
        sys.exit(f'缺 UIDumpMod.dll: {UIDUMP}')

    zin = zipfile.ZipFile(SRC)
    old_tr = [n for n in zin.namelist() if n.startswith(TR_PREFIX)]
    print(f'源包译文条目 {len(old_tr)}，待写入 {len(files)}')

    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
        for it in zin.infolist():
            n = it.filename
            if n.startswith(TR_PREFIX):
                continue
            if n == CFG_ENTRY:
                zout.writestr(n, cfg_new)
                continue
            if n == UIDUMP_ENTRY:
                zout.writestr(n, open(UIDUMP, 'rb').read())
                continue
            zout.writestr(it, zin.read(n))
        for name, full in files:
            zout.writestr(name, open(full, 'rb').read())

    print('输出', OUT, os.path.getsize(OUT), '字节')
    print('UIDumpMod.dll md5', hashlib.md5(open(UIDUMP, 'rb').read()).hexdigest())
    print('cfg PreferLocalFiles 行:', [l for l in cfg_new.decode().splitlines() if 'PreferLocal' in l])
    # Android 11+ 硬要求：resources.arsc 必须 STORE，压缩了会 -124 装不上。
    # 本脚本靠继承源条目的 compress_type，母包若是压缩的就直接带出去——所以必须断言。
    with zipfile.ZipFile(OUT) as zc:
        if zc.getinfo('resources.arsc').compress_type != zipfile.ZIP_STORED:
            sys.exit('resources.arsc 不是 STORE，Android 11+ 会拒装（-124）。母包本身可能被压了，先跑 tools/check_apk.py 查')


if __name__ == '__main__':
    main()
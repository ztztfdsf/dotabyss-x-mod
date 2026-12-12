#!/usr/bin/env python3
"""把权威译文树 trans_latest/ 发布到仓库 translations/（游戏 CDN 拉取源）。

用法：
    python tools/publish_translations.py           # 同步 + 校验
    python tools/publish_translations.py --check   # 只校验不写

流程：
    1. 权威树 manifest 重算（build_manifest.py）
    2. trans_latest/ -> translations/ 全量镜像（删除多余文件，保证与权威树一致）
    3. check_manifest.py 校验镜像结果

游戏侧加载链：AbyssMod 启动拉 <CDN>/manifest/zh_Hans.json 比哈希，
不一致就拉新覆盖本地（cfg 的 PreferLocalFiles = false 时）。
发布后 git push，设备下次重启游戏自动更新，无需重装 APK。
"""
import argparse
import filecmp
import os
import shutil
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "trans_latest")
DST = os.path.join(REPO, "translations")

def run(script, *args):
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", script), *args],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       encoding="utf-8", errors="replace")
    if r.stdout:
        print(r.stdout.strip())
    if r.returncode != 0:
        print(r.stderr or "", file=sys.stderr)
        sys.exit(r.returncode)

def mirror(src, dst, force=False):
    """单向镜像：src 覆盖 dst，删除 dst 多余文件。返回 (复制数, 删除数)。
    文本统一 LF 行尾（与 git 远端逐字节一致，md5 可自验）。

    删除是有门禁的：先收集清单全部打印，超阈值必须 --force 才动；
    真正删的时候移入 G:\\回收站\\，而不是 os.remove（项目铁律：删=转移）。
    """
    copied = 0
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        target = os.path.join(dst, rel) if rel != "." else dst
        os.makedirs(target, exist_ok=True)
        for f in files:
            s, d = os.path.join(root, f), os.path.join(target, f)
            data = open(s, "rb").read().replace(b"\r\n", b"\n")
            old = open(d, "rb").read() if os.path.exists(d) else None
            if old != data:
                open(d, "wb").write(data)
                copied += 1

    victims = []
    for root, dirs, files in os.walk(dst):
        rel = os.path.relpath(root, dst)
        source = os.path.join(src, rel) if rel != "." else src
        for f in files:
            d, s = os.path.join(root, f), os.path.join(source, f)
            if not os.path.exists(s):
                victims.append(d)

    if not victims:
        return copied, 0

    print(f"   镜像里多出 {len(victims)} 个文件（权威树里没有）：")
    for v in victims[:20]:
        print("     -", os.path.relpath(v, dst))
    if len(victims) > 20:
        print(f"     …… 其余 {len(victims) - 20} 个从略")

    LIMIT = 20
    if len(victims) > LIMIT and not force:
        sys.exit(f"待删 {len(victims)} 个 > {LIMIT}，疑似权威树不完整。"
                 f"先跑 --check 复核，确认无误后加 --force")

    # 删=转移：移进回收站，不直接抹掉
    stamp = time.strftime("%Y%m%d-%H%M%S")
    trash = os.path.join("G:\\回收站", f"{stamp}-publish-mirror")
    moved = 0
    for v in victims:
        rel = os.path.relpath(v, dst)
        tgt = os.path.join(trash, rel)
        os.makedirs(os.path.dirname(tgt), exist_ok=True)
        shutil.move(v, tgt)
        moved += 1
    print(f"   已移入回收站：{trash}")
    return copied, moved

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只校验，不写 translations/")
    ap.add_argument("--force", action="store_true", help="镜像多余文件超过 20 个时仍允许删除（会先列清单）")
    a = ap.parse_args()

    if not os.path.isdir(SRC):
        sys.exit(f"权威树不存在: {SRC}")

    # 权威树完整性门禁：换机器/新克隆/只同步了一部分时，SRC 目录存在但内容是空壳，
    # 直接镜像会把 translations/ 里几千个文件当“多余”清光。
    n_src = sum(len(fs) for _, _, fs in os.walk(SRC))
    if n_src < 100:
        sys.exit(f"权威树只有 {n_src} 个文件（正常 1500+），疑似不完整，拒绝镜像删除")

    print("① 重算 manifest …")
    run("build_manifest.py", "--root", SRC)

    if a.check:
        print("② --check：跳过镜像")
    else:
        print("② 镜像 trans_latest/ -> translations/ …")
        copied, deleted = mirror(SRC, DST, force=a.force)
        print(f"   复制 {copied} 个，移出 {deleted} 个多余文件")

    print("③ 校验 translations/ …")
    run("check_manifest.py", "--root", DST)
    print("OK：发布就绪，git add translations/ && git commit && git push 后设备下次启动自动更新")

if __name__ == "__main__":
    main()

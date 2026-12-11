# -*- coding: utf-8 -*-
"""把 catalog 里全部 1537 个剧情 bundle 从 CDN 拉下来（经 CF Worker，低并发重试）。"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(REPO, 'build')

W = 'https://p2.d8ba2d5b709161373ef0f499ae813ff3.workers.dev/?url='
BASE = 'https://api.abyss-prod-r18.dotabyss.dmmgames.com/resources/android/r18'
RES = 15619
RES = int(os.environ.get('NOVEL_RES', RES))
OUT = os.path.join(BUILD, 'novel_bundles')
UA = 'UnityPlayer/2022.3.62f1'
op = urllib.request.build_opener(urllib.request.ProxyHandler(
    {'https': 'http://127.0.0.1:7890', 'http': 'http://127.0.0.1:7890'}))


def fetch(name, tries=4):
    dst = os.path.join(OUT, name)
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return 'cached', os.path.getsize(dst)
    u = W + urllib.parse.quote(f'{BASE}/aas/{RES}/aa/{name}', safe='')
    for i in range(tries):
        try:
            with op.open(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=90) as r:
                data = r.read()
            if len(data) > 100:
                open(dst, 'wb').write(data)
                return 'ok', len(data)
            return 'empty', len(data)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                time.sleep(4 * (i + 1))
                continue
            return f'http{e.code}', 0
        except Exception:
            time.sleep(3)
    return 'fail', 0


def main():
    os.makedirs(OUT, exist_ok=True)
    names = [l.strip() for l in open(os.path.join(BUILD, 'catalog', 'cat_names.txt'), encoding='utf-8') if l.strip()]
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else len(names)
    ok = sk = bad = 0
    for n in names[lo:hi]:
        st, sz = fetch(n)
        if st == 'ok':
            ok += 1
        elif st == 'cached':
            sk += 1
        else:
            bad += 1
            print(f'{st} {n}', flush=True)
        if (ok + sk + bad) % 50 == 0:
            print(f'进度 {ok+sk+bad}/{hi-lo} ok={ok} cached={sk} bad={bad}', flush=True)
        time.sleep(0.25)
    print(f'段落完成 {lo}-{hi}: ok={ok} cached={sk} bad={bad}')


if __name__ == '__main__':
    main()

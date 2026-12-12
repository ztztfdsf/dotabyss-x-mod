"""从 CDN 拉未覆盖剧本 bundle（列表来自设备最新 catalog 的 bundle 名）。

CDN 对突发请求会临时 403，所以低并发 + 重试退避。
"""
import json
import os
import sys
import time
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
            if data[:7] == b'UnityFS' or len(data) > 100:
                open(dst, 'wb').write(data)
                return 'ok', len(data)
            return 'empty', len(data)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                time.sleep(3 * (i + 1))
                continue
            return f'http{e.code}', 0
        except Exception as e:
            time.sleep(2)
            last = type(e).__name__
    return 'fail', 0


def main():
    """用法：py -3 tools/dl_miss.py <清单.json> [lo] [hi]

    清单.json 是 {key: {'name': bundle名}, ...}；lo/hi 是切片下标（默认 0/len）。
    """
    if len(sys.argv) < 2:
        sys.exit("用法: py -3 tools/dl_miss.py <清单.json> [lo] [hi]")
    os.makedirs(OUT, exist_ok=True)
    lst = json.load(open(sys.argv[1], encoding='utf-8'))
    keys = sorted(lst)
    lo = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    hi = int(sys.argv[3]) if len(sys.argv) > 3 else len(keys)
    fail = 0
    for k in keys[lo:hi]:
        st, sz = fetch(lst[k]['name'])
        print(f'{st:7} {sz:>7} {k}', flush=True)
        if st == 'fail':
            fail += 1
        time.sleep(0.4)
    if fail:
        sys.exit(f"{fail} 个下载失败")


if __name__ == '__main__':
    main()
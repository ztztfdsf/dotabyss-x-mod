"""经 CF Worker 第二层探测 aas 资源号。

用法：py -3 _probe_aas.py <start> <end>
CDN 对非 Cloudflare 出口返回 403（梯子/直连都被拦），Worker 出口才 200。
"""
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "https://api.abyss-prod-r18.dotabyss.dmmgames.com/resources/android/r18"
WORKER = "https://p2.d8ba2d5b709161373ef0f499ae813ff3.workers.dev/?url="
PROBE = (
    "general-novel_assets_assets_project_lazyassets_general_novel_event_"
    "evs_10200010101_evs_10200010101.txt_bf658646386d1311be54ab477a377065.bundle"
)
PROXY = urllib.request.ProxyHandler({"https": "http://127.0.0.1:7890", "http": "http://127.0.0.1:7890"})
opener = urllib.request.build_opener(PROXY)


def try_num(n):
    url = WORKER + urllib.parse.quote(f"{BASE}/aas/{n}/aa/{PROBE}", safe="")
    req = urllib.request.Request(url, headers={"Range": "bytes=0-3"})
    try:
        with opener.open(req, timeout=25) as r:
            return n, r.status
    except urllib.error.HTTPError as e:
        return n, e.code
    except Exception as e:
        return n, type(e).__name__


def main():
    a, b = int(sys.argv[1]), int(sys.argv[2])
    step = 500
    hits = []
    with ThreadPoolExecutor(max_workers=12) as ex:
        for s in range(a, b + 1, step):
            res = list(ex.map(try_num, range(s, min(s + step, b + 1))))
            for n, c in res:
                if c in (200, 206):
                    hits.append(n)
                    print("HIT", n, flush=True)
            print(f"... scanned to {min(s + step - 1, b)}", flush=True)
    print("hits", hits)


if __name__ == "__main__":
    main()

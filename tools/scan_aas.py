"""按 catalog_1.bin 是否 200 扫 aas 号，并打印每个命中的 catalog 大小 + 剧情 ID 数。"""
import sys, re, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BASE = 'https://api.abyss-prod-r18.dotabyss.dmmgames.com/resources/android/r18'
W = 'https://p2.d8ba2d5b709161373ef0f499ae813ff3.workers.dev/?url='
op = urllib.request.build_opener(urllib.request.ProxyHandler({'https': 'http://127.0.0.1:7890', 'http': 'http://127.0.0.1:7890'}))

def probe(n):
    try:
        r = op.open(urllib.request.Request(W + urllib.parse.quote(f'{BASE}/aas/{n}/aa/catalog_1.hash', safe=''), headers={'Range': 'bytes=0-31'}), timeout=25)
        return n, r.read().decode().strip()
    except Exception as e:
        return n, None

a, b = int(sys.argv[1]), int(sys.argv[2])
with ThreadPoolExecutor(12) as ex:
    for n, hh in ex.map(probe, range(a, b + 1)):
        if hh:
            print('HIT', n, hh, flush=True)
print('done')

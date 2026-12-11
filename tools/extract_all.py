# -*- coding: utf-8 -*-
"""从 _alldl 的 bundle 里抽出剧本 raw txt，存 _alldl_raw/<nid>.txt。"""
import os
import re
import sys

import UnityPy

sys.stdout.reconfigure(encoding='utf-8')

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(REPO, 'build')

SRC = os.path.join(BUILD, 'novel_bundles')
OUT = os.path.join(BUILD, 'novel_src')
os.makedirs(OUT, exist_ok=True)

namepat = re.compile(r'((?:evs|hmn|hmr|men|mas|hmv|evn)_[0-9]{8,14})')
n = 0
fail = []
for f in sorted(os.listdir(SRC)):
    m = namepat.search(f)
    if not m:
        continue
    nid = m.group(1)
    dst = os.path.join(OUT, nid + '.txt')
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        n += 1
        continue
    try:
        env = UnityPy.load(os.path.join(SRC, f))
        got = False
        for obj in env.objects:
            if obj.type.name != 'TextAsset':
                continue
            d = obj.read()
            txt = d.m_Script
            if isinstance(txt, bytes):
                txt = txt.decode('utf-8', 'replace')
            if txt and len(txt) > 50:
                open(dst, 'w', encoding='utf-8', newline='').write(txt)
                got = True
                break
        if got:
            n += 1
        else:
            fail.append(nid)
    except Exception as e:
        fail.append(f'{nid}:{type(e).__name__}')

print('抽出', n, '失败', len(fail))
print(fail[:10])

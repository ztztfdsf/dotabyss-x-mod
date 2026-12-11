"""从 Addressables catalog 里把剧情 bundle 名（带 md5）全部抽出来。"""
import re, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
d = open(sys.argv[1], 'rb').read()
pat = re.compile(rb'([A-Za-z0-9_\-]*_(?:evs|hmn|hmr|men|mas|hmv|evn)_[0-9]{8,14}[A-Za-z0-9_\-]*\.txt_[0-9a-f]{32}\.bundle)')
names = sorted(set(m.group(1).decode() for m in pat.finditer(d)))
print('剧情 txt bundle:', len(names))
ids = sorted(set(re.search(r'(?:evs|hmn|hmr|men|mas|hmv|evn)_[0-9]{8,14}', n).group() for n in names))
print('剧情 ID:', len(ids))
if len(sys.argv) > 2:
    open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(names))
    print('written', sys.argv[2])
# 也看看 InternalId 前缀长什么样
m = re.search(rb'https?://[^\x00-\x1f"]{10,200}', d)
print('URL 样本:', m.group()[:160] if m else None)
m = re.search(rb'\{[^\x00-\x1f"]{0,80}\}[A-Za-z0-9_./\-]*\.bundle', d)
print('模板样本:', m.group()[:160] if m else None)
for s in [b'aas/', b'resources/android', b'/aa/', b'dmmgames']:
    i = d.find(s)
    print(s, i, d[max(0, i-60):i+80] if i >= 0 else '')

"""解析 Addressables catalog（二进制 v2）：Header(json) + 5 个 Bucket 表。
格式参考 Unity Addressables ContentCatalogData.Serialize：
  header json: m_Keys(count) m_BucketDataPath ... 实际是
  {m_Keys:[...], m_GeneratorData?, m_InternalIdPrefixes?, m_ProviderIds..., m_SceneProviderId, m_ResourceTypes,...}
然后紧接 5 个 serialization data（OffsetData/LocationData/KeyData/BucketData/ExtraData）。
"""
import json, re, struct, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
d = open(sys.argv[1], 'rb').read()
magic, version = struct.unpack('<II', d[:8])
# v2: magic(4) version(4) jsonLen(4) json ... 然后 5 段：每段 [len(4)][data]
json_len = struct.unpack('<I', d[8:12])[0]
p = 12
hdr = d[p:p + json_len].decode('utf-8', 'replace'); p += json_len
print('header json len', json_len)
h = json.loads(hdr)
print('header keys:', list(h.keys()))
print('LocatorId:', h.get('m_LocatorId'))
print('BuildResult:', h.get('m_BuildResult'))
print('InternalIdPrefixes:', h.get('m_InternalIdPrefixes'))
print('ProviderIds 数:', len(h.get('m_ProviderIds', [])))
print('Keys 数:', h.get('m_Keys', []) and len(h['m_Keys']))

segs = []
for name in ['Offset', 'Location', 'Key', 'Bucket', 'Extra']:
    n = struct.unpack('<I', d[p:p + 4])[0]; p += 4
    segs.append((name, d[p:p + n])); p += n
    print(f'{name:8} {n}')
extra = segs[-1][1]
# ExtraData 里是 ObjectInitializationData 的序列化：内含 m_InternalIds 字符串数组
ids = sorted(set(m.group(1).decode() for m in re.finditer(rb'([A-Za-z0-9_\-./{}]*(?:evs|hmn|hmr|men)_[0-9]{8,14}[A-Za-z0-9_\-./{}]*\.txt_[0-9a-f]{32}\.bundle)', extra)))
print('剧情 txt bundle:', len(ids))
# URL 前缀
urls = sorted(set(m.group().decode() for m in re.finditer(rb'https?://[A-Za-z0-9._/\-{}%]+', extra)))
print('URL 前缀:', urls[:10])

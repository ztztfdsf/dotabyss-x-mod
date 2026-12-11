import zipfile, re, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
z = zipfile.ZipFile('official-new.apk'); o = zipfile.ZipFile('v24-ref.apk')
a = z.read('assets/bin/Data/Managed/Metadata/global-metadata.dat')
b = o.read('assets/bin/Data/Managed/Metadata/global-metadata.dat')
def strs(d):
    return set(m.group().decode('utf-8', 'replace')
               for m in re.finditer(rb'[\x20-\x7e\xe3-\xef\x80-\xbf]{8,}', d))
sa, sb = strs(a), strs(b)
add = sorted(sa - sb)
def show(title, pred, limit=60):
    print(f'=== {title} ===')
    n = 0
    for s in add:
        if pred(s):
            print('  ', s); n += 1
            if n >= limit: print('   ...'); break
show('新增 m_ 表', lambda s: s.startswith('m_') and len(s) < 60)
show('新增 Api 实体', lambda s: 'Project.Api|' in s and 'Entity' in s)
show('新增 SubScene/Scene', lambda s: re.search(r'\|(Sub)?Scene$', s) is not None and 'Project.' in s)
show('剧情/活动关键词', lambda s: re.search(r'WorldRaid|SkinGacha|EventStory|Novel', s) is not None and len(s) < 80)
show('新增 UI 文本键', lambda s: re.match(r'^(Unlock|Upgrade|Gacha|Skin|World)[A-Z]', s) is not None and len(s) < 60, 40)

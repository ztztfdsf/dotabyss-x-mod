# 译文覆盖顺序表（每次游戏更新后按此顺序推进）

> 目的：游戏更新会同时改动 **7 类文本来源**，各自走不同通路。任何一类漏掉，界面上就会留一块日文。
> 按下面的顺序从上到下推进，每一层做完就打勾，才不会漏。
>
> 顺序原则：**先上游（数据源）后下游（渲染通路）**，**先全量（能枚举完的）后零散（只能靠实测抓的）**。

---

## 总览

| # | 层 | 数据源 | 落到的表 | 能不能枚举全 | 漏了会怎样 |
|---|---|---|---|---|---|
| 1 | 版本手术面 | 官方 APK | — | 能 | 后面全白做 |
| 2 | MasterData 字段 | 设备 DownloadCache 的 `.dat` | `static/` | **能（全量 diff）** | 技能名/道具名/关卡名/角色资料显日文 |
| 3 | 本地化串 TextData | CDN `textdata` bundle | `ui_texts/__global__` | **能** | 弹窗/通知/倒计时格式串显日文 |
| 4 | UI 预制体路径 | MasterData → 预制体 dump | `ui_texts/<路径>` | 能（但路径易变） | 按钮/标题显日文 |
| 5 | 剧本正文 | CDN 每篇剧本 bundle | `novels/` | **能（catalog 全量枚举）** | 剧情整段显日文 |
| 6 | 人名 | 剧本说话人 + 角色表 | `names/` | 能 | 说话人名显日文 |
| 7 | 运行时残漏 | 设备 `Latest.log` 的 LEAK | 回填前三张表 | **不能，只能实测** | 零散漏翻 |
| 8 | 兜底合并 | 2/3/4/6 全量 | `ui_texts/__global__` | 能 | 表里有译文但界面不生效 |
| 9 | 收口校验 | — | — | — | 带病发版 |

**关键认知：第 8 步必须做。** TMP 文本钩子只查 `ui_texts`（含 `__global__` 值级兜底），
不查 `static` / `names`。不把这两张表 + 路径表全量灌进 `__global__`，
就会出现「表里明明有译文、界面上仍是日文」——这是历史上反复踩的坑。

---

## 第 1 步：版本手术面（确认能不能动）

```bash
# 官方包信息：包名 / versionCode / minSdk / ABI
aapt2 dump badging official-<ver>.apk | head -5

# 与上一版逐条目比 zip，看差异落在哪（manifest 只差版本号？dex 是否重排？metadata 多了几张表？）
python - <<'PY'
import zipfile,hashlib
a=zipfile.ZipFile('official-<旧>.apk'); b=zipfile.ZipFile('official-<新>.apk')
for n in sorted(set(a.namelist())|set(b.namelist())):
    ha=hashlib.md5(a.read(n)).hexdigest() if n in a.namelist() else None
    hb=hashlib.md5(b.read(n)).hexdigest() if n in b.namelist() else None
    if ha!=hb: print('DIFF',n)
PY
```

**必须确认的三件事**：
- `AndroidManifest.xml` 只有 `versionCode` / `versionName` 变（其余不能动）
- `global-metadata.dat` 的字符串表大小（决定 interop 要不要重生成）
- UA 补丁点 `^com\.dmm\.(app\.)*` 是否还在（dex 字符串长度前缀 `0x13`）

---

## 第 2 步：MasterData（`static/` 表）—— 能全量 diff，先做这个

```bash
# 从设备拿新版 MasterData（游戏跑过一次新版后才会落盘）
adb shell ls -l /sdcard/Android/data/<pkg>/files/DownloadCache/ | sort -k5 -n | tail -3
adb pull /sdcard/Android/data/<pkg>/files/DownloadCache/<hash>.dat md<ver>.dat

# 与旧版逐字段 diff，列出新增原文
python tools/audit_missing.py \
  --masterdata md<ver>.dat --interop interop/Il2CppProject.dll \
  --static trans_latest/static --out _audit/
```

产出 `missing.tsv` 后按类型分批翻译，回填 `trans_latest/static/zh_Hans.json`。

**判定口径**：
- 新增表整表零文本（如 `m_home_pvs`、`m_gacha_mileages`）→ 不用翻
- 只有 ID 没有自然语言 → 不用翻
- 日文字段（`name` / `description` / `profile_*` / `title`）→ 必翻

---

## 第 3 步：本地化串 TextData（`ui_texts/__global__`）

这类是服务器下发、没有 UI 路径的格式串（兑换码三态、倒计时、错误提示）。
从 CDN 的 `textdata` bundle 提取日文列，与现有 `__global__` 的 key 比对。

```bash
# 新增的日文串 → 翻译 → 写进 ui_texts 的 __global__
python tools/build_global_fallback.py --root trans_latest --dry-run   # 先看会补多少
```

**注意**：`__global__` 里**禁止出现「单字 key → 多字译文」**。剧情正文是「一个字一个 TMP 对象」
渲染的，单字 key 会命中正文单字，值多于 1 字就会折行竖排、叠压对话框。
`jp_lint` 第 ④ 项专门查这个。

---

## 第 4 步：UI 预制体路径（`ui_texts/<路径>`）

从 MasterData 的 UI 预制体 dump 出 `{预制体相对路径: {日文: 中文}}`。
历史上这张表最容易失效：预制体改版、(Clone) 形态变化、场景根变化，都会让路径匹配落空。

**所以第 4 步做完必须做第 8 步（兜底合并）**，否则路径一失效就整条漏。

---

## 第 5 步：剧本正文（`novels/`）—— 必须用 catalog 全量枚举，不能靠缓存抽样

### 5.1 拿全量剧本清单

```bash
# 设备上的 Addressables catalog 明文可读（约 16MB），里面就是全量资源清单
adb shell ls /sdcard/Android/data/<pkg>/files/com.unity.addressables/
adb pull /sdcard/Android/data/<pkg>/files/com.unity.addressables/-<id>.bin _cat_local.bin

# 抽出所有剧情 bundle 名（形如 ..._<剧本ID>_<剧本ID>.txt_<hash>.bundle）
python _cat_ids.py     # → _cat_names.txt
```

CDN 路径模板：
```
<CDN>/resources/android/r18/aas/<资源号>/aa/general-novel_assets_assets_project_lazyassets_general_novel_mainchara_<剧本ID>_<剧本ID>.txt_<hash>.bundle
```
R18 线另有 `r18-only-novel_` 同规则前缀。CDN 直连会 403，走 CF Worker 转发。

### 5.2 逐篇抽原文（**五种行类型一个都不能少**）

| 行类型 | 是什么 | 漏了会怎样 |
|---|---|---|
| `message` | 旁白/正文 | 正文整段显日文 |
| `messageTextUnder` | 画面下栏补述 | 下栏显日文 |
| `l2dmessage` | **Live2D 立绘台词**（量最大，约 8300 行） | 立绘说话时显日文 |
| `dotmessage` | Q 版气泡对话 | 气泡显日文 |
| `messageTextCenter` | 场景字幕（含 `<size=48>`） | 字幕显日文 |

```python
# 行格式：<类型>,<说话人>,<正文>,,<voiceId>,<元数据...>
# key 必须按「第一个 ASCII 逗号」截断 —— 否则尾部 ,vc_xxx 让 key 永远匹配不上
body = line.split(',')[2]
if ',' in body: body = body.split(',')[0]
```

`title` 行全是「タイトルを設定してください」占位，真标题在 MasterData，**不用翻**。

### 5.3 与现有 `novels/` 比对，得出缺失清单

```bash
python tools/audit_novels.py --raw _alldl_raw --novels trans_latest/novels
```

### 5.4 翻译

大批量用多路并行子代理（每路约 40 话 / 750 行），产出 `zh/<剧本ID>.json`（行数组，
与 `src/<剧本ID>.json` 行序严格对齐），再 `merge.py` 按行数组回并 —— **只补真缺的键，
绝不覆盖已审定译文**。

**尾部空白坑**：AbyssMod 查 novels 表是整行精确匹配、不 trim。
原文尾部多一个全角空格 `　` 就查不到。扫全量：任何尾部带 `\u3000` / 空格的原文，
都要额外补一条「带空白的别名键」。

### 5.5 子代理产出必须复审

用 4~6 路独立 reviewer 全量通读（每路约 105 行），报告逐条对照日文原文判定后才采纳 ——
**审查员也会看错**，历史上 12 条「严重」里只落实了 19 条（含推翻 3 条）。

---

## 第 6 步：人名（`names/`）

新角色的 `names` 条目只影响两处：剧情说话人名条、对话记录。
**不在**逐字渲染通路上，宽度限制宽松（实测最长 15 全角可容纳）。

---

## 第 7 步：运行时残漏（只能实测，不能枚举）

```bash
adb pull /sdcard/Android/data/<pkg>/files/MelonLoader/MelonLoader/Latest.log
grep -a '\[LEAK\]' Latest.log | grep -v 'MessageMaterialNovelText'
grep -a 'Scenario is not translated yet' Latest.log
```

### 漏翻的七类根因（按出现频率排序）

| 类 | 现象 | 修法 |
|---|---|---|
| **A 缺译文** | 表里搜不到这条原文 | 补译 |
| **B 形态不同** | 表里有、原文一字不差就是查不到 | 见下方「形态归一」 |
| **C 路径失效** | 路径表有译文但 Transform 路径对不上 | 兜底进 `__global__` |
| **D 被判无需翻译** | 纯汉字（如 `提供割合`）被 `NeedsTranslation` 拦掉 | 已在 `TextHooks` 去掉该拦截 |
| **E 口径分裂** | 同原文多套译法，界面自相矛盾 | `glossary.py` 统一 |
| **F 模板吞前缀** | **半翻译**：`あと5個`→「あと5个」、`第3話`→「第第3话」 | 见下方「模板贪婪」 |
| **G 剧本说话人** | **正文翻了、人名框还是日文**（如对话记录里 `子ども`/`司祭`） | 说话人名是剧本 CSV **第 2 列**，独立于正文第 3 列，从来没进过任何表 → 全量抽出来补进 `__global__` |

### G 类：说话人名（第 2 列）—— 每个版本都要重扫

剧本行格式：`message,<说话人名>,<正文>,<voiceId>,<mcv>,<立绘id>`。
`l2dmessage` / `dotmessage` 同样第 2 列是说话人名。以前只抽第 3 列正文，名字框走 UIDumpMod 的 TMP 查表，
表里没有就原样显日文——**日志也不会报 LEAK**（名字框被 hook 了但查不到不记日志），所以只能主动扫。

```bash
py -3 - <<'PY'
import json,glob,os,sys,collections
sp=collections.Counter()
for f in glob.glob('build/novel_src/_alldl_raw/*.txt'):
    for line in open(f,encoding='utf-8',errors='replace'):
        p=line.rstrip('\n').split(',')
        if p and p[0] in ('message','l2dmessage','dotmessage') and len(p)>1 and p[1].strip():
            sp[p[1]]+=1
gl=json.load(open('trans_latest/ui_texts/zh_Hans.json',encoding='utf-8'))['__global__']
nm=json.load(open('trans_latest/names/zh_Hans.json',encoding='utf-8'))
for k,v in sp.items():
    if k not in gl and k not in nm: print(v,k)
PY
```

规范（与项目既有惯例一致）：
- **ruby 标签保留、里面译中文**：`イライザ<娼館>` → `伊莱莎<娼馆>`、`ハツネ<コスチューム>` → `初音<服装>`
- **字母编号用全角**：`盗賊Ａ` → `盗贼Ａ`、`観客Ｃ` → `观众Ｃ`
- **组合名用原文的连接符**：`フレア・アクア` → `芙蕾尔・阿库娅`（中点）、`アクア＆フレア` → `阿库娅＆芙蕾尔`（全角＆）
- **人名框宽度紧，译文不能比原文长**：`子ども`(3)→`小孩`(2) ✓、`子どもの母親`(6)→`小孩的母亲`(5) ✓
- 杂鱼 NPC 名（`ゴロツキ`→混混、`町の男`→镇上男子）也要翻，不能留日文

### 模板贪婪（F 类）—— 半翻译，比不译更难受

模板（带 `{0}`）的占位符默认是 `.+?`，**能吞任意文本包括日文**。
以 `{0}` 打头的模板（前缀为空）最危险：`{0}個` 会把「あと5」整个人吃进 `{0}`。

**代码层已根治（2026-12-12）**：`TemplatePattern.IsNumericTemplate` —— 凡「`{0}` + 数值单位」的模板，
占位符收紧为 `[\d,，.．]+`。数值单位 24 个：
日 / 時間 / 分 / 秒 / 週間 / ヶ月 / か月 / 年 / 回 / 体 / 人 / 個 / 枚 / 話 / フロア / 層 / 階 / 円 / Lv / pt / Pt / % / ％ / F / G

改了这套规则后**必须跑** `tests/UIDumpMod.SelfTest`（有 7 条专项用例）。

**新增译文时要注意的两件事**：
1. 新模板若是「`{0}` + 数值单位」，匹配行为已自动收紧 —— 碰到「日文前缀+数字」时会落回原文，不会吐半翻译（此时补一个 `前缀{0}单位` 的显式变体）。
2. 新模板若是「`{0}` + 非数值」（`{0}に出撃します。`，`{0}` 是地名），保持宽松，**不要**把它写进数值单位表。
3. 译文值里的「第」「还剩」这类前缀只加在**原文没有该前缀**的时候：`{0}フロア` 译「{0}层」（原文无「第」），`{0}フロア目` 才译「第{0}层」。

### 形态归一（B 类）—— 三种分隔符 + 空白 + 全半角冒号

| 表里存的 | 运行时传的 | 例子 |
|---|---|---|
| `<br>` | 真换行 | `キャラクターストーリーが解放されました。\n閲覧しますか？` |
| 真换行 | **字面 `\n`**（反斜杠+n 两字符） | 灾厄气泡 `厄災が出現！\n前線基地のすぐそばです！…` |
| 无尾随空白 | 尾部 `\u3000` | novels 整行查表 |
| 半角 `:` | 全角 `：` | `戦力：9999` |

`SepNormalize.TryMatch` 现在三种形态两两互通 + 全半角冒号双向。
改这个文件后**必须跑** `tests/UIDumpMod.SelfTest`。

---

## 第 8 步：兜底合并（**最容易漏的一步，必须做**）

```bash
# static + names + ui_texts 路径表 全量灌进 ui_texts.__global__（幂等，可反复跑）
python tools/build_global_fallback.py --root trans_latest
```

规则：
- 只补 `__global__` 里还没有的键，**绝不覆盖**已人工精修的条目
- 同一原文多路径有不同译法 → 取**多数**，保证口径统一
- 跳过：单字 key（逐字渲染雷区）、占位假文（`一二三四五…` / `テキストテキスト…`）、
  编号型（`Lv1-100-ド`）、自映射（原文=译文）

做完这一步 `__global__` 应该有 1.8 万条量级。

---

## 第 9 步：收口校验（四项全绿才能发版）

```bash
# ① 数据健康：假名 / 汉字标记字 / 占位符越界 / 单字多译 —— 四项全 0
py -3 tools/jp_lint.py lint --root trans_latest

# ② 匹配逻辑自测：全部 PASS
dotnet run --project tests/UIDumpMod.SelfTest -c Release -- "trans_latest/ui_texts/zh_Hans.json"

# ③ 译名一致
py -3 tools/glossary.py --root trans_latest --report docs

# ④ 重算 manifest + 镜像 + 摘要校验
py -3 tools/build_manifest.py --root trans_latest
py -3 tools/publish_translations.py     # 结论必须是 ✅ 全绿
```

---

## 第 10 步：上线

### 路线 A：云端同步（主路径，免重装）

`AbyssMod.cfg`：

```ini
[Translation.Cache]
PreferLocalFiles = false
```

- `false` = 云端有新版就下下来覆盖本地（**必须**）
- `true` = 只问不拿，云端改了本地已有文件永不覆盖

行为差异：
- `ui_texts` / `static` / `names` → **启动时整表拉**
- `novels` → **打开那一话时才按 manifest 哈希按需拉**

提交后需走 GitHub Git Data API 绕开 `git push` 的 TLS 掐断：

```bash
py -3 tools/gh_commit.py                    # 提交本地 HEAD 那次 commit 里的文件
py -3 tools/gh_commit.py README.md docs/*.md  # 或指定路径
```

完了用 raw 逐字节比对确认云端 == 本地：

```python
requests.get('https://raw.githubusercontent.com/ztztfdsf/dotabyss-x-mod/main/'+p)
# md5(响应体) 必须 == md5(本地文件)
```

### 路线 B：重烤 APK

```bash
cd D:\- 酒馆\比较正常\dotabyss-mod
py -3 tools/rebake_v25_zh.py                 # 默认读 release/ 里的 untl 母包 → build/ 下输出
```

然后 zipalign → apksigner sign（命令见 `docs/SIGNING.md`，密钥密码在 `keys/README.txt`）
→ `apksigner verify --print-certs`（证书必须是 `8fb9c845…`）。

**顺序不能变：组装 → zipalign → apksigner → 终检。**
`resources.arsc` 必须 **STORE（不压缩）+ 4 字节对齐**，否则 targetSdk ≥ 30 的包在 Android 11+
全新安装会被系统直接拒掉（`-124 ... requires the resources.arsc ... stored uncompressed
and aligned on a 4-byte boundary`）。三条铁律：
- 组装时 `resources.arsc` 用 `ZIP_STORED` 写入（不是靠 zipalign 事后救）
- apksigner 之后**绝对不能再 zipalign**（碎签名）；zipalign 之后**也不能再改 zip**（碎对齐）
- 小米等机型的**增量安装会跳过 arsc 检查**，本地 `install -r` 成功说明不了什么，
  验证加 `--no-incremental`

签名后跑终检门禁（任何一项不过不发）：

```bash
py -3 tools/check_apk.py build/out-v<N>.apk
```

查 arsc STORE + 对齐、包名、显示名、包内 `PreferLocalFiles=false`、CDN 非死源、
译文条目与 `__global__` 计数、zip 完整性、签名证书——这些都是“包能签出来、本地也能装上，
但别人装不上或自动更新失效”的隐形坑。

**不要用 md5 对比新旧包** —— 时间戳不同 md5 必然不同。要**逐条目比 zip 的 CRC**：

```python
A=zipfile.ZipFile('new.apk'); B=zipfile.ZipFile('old.apk')
na={i.filename:i.CRC for i in A.infolist()}; nb={i.filename:i.CRC for i in B.infolist()}
diff=[k for k in set(na)&set(nb) if na[k]!=nb[k]]   # 应当只有 DLL、表、签名这几项
```

### 上传（Github Release）

```bash
py -3 tools/upload_release.py release/xxx.apk <release_id> [asset名]
```

**节点选择很关键**：大量节点对 `uploads.github.com` 直接 TLS 握手失败（返回 000）。
先逐节点探一下，能用再传：

```bash
curl -s -o /dev/null -w '%{http_code}' --max-time 12 -x http://127.0.0.1:7890 \
  -H "Authorization: Bearer $TOK" https://uploads.github.com/     # 要 302/200
```

实测（2026-12）：台湾_03、韩国02 能通；日本全系、香港、新加坡、美国大多不能。
带宽不足时 232MB 会在中途 `Connection was reset`，只能换节点重试。

上传后三重校验：
1. GitHub API `digest`（sha256）逐位一致
2. 头/中两处 Range 抽检 md5 一致（**注意** `browser_download_url` 会 302 到 CDN，range 必须加 `-L`）
3. `size` 逐字节一致

**改 Release 说明时当心**：用 API PATCH 只传 `body`，先把原 body 读回来拼接再写；
传空 body 会把原说明整个抹掉。

### 路线 C：本地直推（断网/紧急）

```bash
adb push trans_latest/<表>/zh_Hans.json <设备>/UserData/AbyssMod/translations/<表>/zh_Hans.json
adb shell md5sum …    # 必须与本地逐位一致
```

**注意**：`ui_texts` / `static` / `names` 只在启动时加载一次，进程内不重读；
`novels` 按话缓存，进过一次就不会刷新。所以热推后**必须重启游戏**。

---

## 更新日 Checklist（照抄打勾）

```
[ ] 1  官方包手术面确认（manifest/dex/metadata/UA 补丁点）
[ ] 2  MasterData diff → static 新增字段全译
[ ] 3  TextData 新增串 → __global__
[ ] 4  UI 预制体路径表新增 → ui_texts/<路径>
[ ] 5  catalog 全量剧本清单 → 5 种行类型全抽 → 缺失清单 → 翻译 → 复审
[ ] 5b 尾部空白别名键已补
[ ] 6  names 新增角色名
[ ] 7  设备实跑抓 LEAK，按 A~G 七类归因，逐条修（G 类说话人名要单独扫，日志不报）
[ ] 7b 模板自查：新增/修改的 {0} 模板有没有吐半翻译（数值单位是否已收紧、前缀变体是否齐）
[ ] 8  build_global_fallback 兜底合并
[ ] 9  jp_lint 四项 0 / SelfTest PASS / glossary / manifest / publish 全绿
[ ] 10 云端已推 + md5 逐字节一致；或重烤包 + 逐条目 CRC 对比 + 三重校验
[ ] 10b 包内 `resources.arsc` = STORE + 4 字节对齐，`tools/check_apk.py` 全绿（不过不发）
[ ] 11 设备实测：LEAK 只剩美术占位，Scenario is not translated 归零
```

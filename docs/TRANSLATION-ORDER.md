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

### 漏翻的五类根因（按出现频率排序）

| 类 | 现象 | 修法 |
|---|---|---|
| **A 缺译文** | 表里搜不到这条原文 | 补译 |
| **B 形态不同** | 表里有、原文一字不差就是查不到 | 见下方「形态归一」 |
| **C 路径失效** | 路径表有译文但 Transform 路径对不上 | 兜底进 `__global__` |
| **D 被判无需翻译** | 纯汉字（如 `提供割合`）被 `NeedsTranslation` 拦掉 | 已在 `TextHooks` 去掉该拦截 |
| **E 口径分裂** | 同原文多套译法，界面自相矛盾 | `glossary.py` 统一 |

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

提交后需走 GitHub Git Data API（blob→tree→commit）绕开 `git push` 的 TLS 掐断，
再用 raw 逐字节比对确认云端 == 本地。

### 路线 B：重烤 APK

```bash
py -3 rebake_v25_zh.py                       # 只换 assets 下的 译文 + cfg + UIDumpMod.dll
zipalign -p -f 4 <unsigned>.apk <aligned>.apk
apksigner sign --ks keys/modkey-v2.jks --ks-key-alias abyssmod \
  --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true \
  --out <final>.apk <aligned>.apk
apksigner verify --print-certs <final>.apk   # 证书必须是 8fb9c845…
```

上传后三重校验：
1. GitHub API `digest`（sha256）逐位一致
2. 头/中两处 Range 抽检 md5 一致
3. `size` 逐字节一致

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
[ ] 7  设备实跑抓 LEAK，按 A~E 五类归因，逐条修
[ ] 8  build_global_fallback 兜底合并
[ ] 9  jp_lint 四项 0 / SelfTest PASS / glossary / manifest / publish 全绿
[ ] 10 云端已推 + md5 逐字节一致；或重烤包 + 三重校验
[ ] 11 设备实测：LEAK 只剩美术占位，Scenario is not translated 归零
```

# dotabyss-x-mod 项目记忆总档

> 唯一权威记忆档。所有条目已去重、过期判断已清理。
> 更新规则：**新事实写这里，同时写进 agent 记忆**；发现矛盾以本文档为准并修正记忆。
> 最后整理：1.19.0 / v25-zh 完整翻译版发布后。

---

## 一、项目定位与工作区

| 项 | 值 |
|---|---|
| 唯一工作区 | `D:\- 酒馆\比较正常\dotabyss-mod` —— **所有核心开发文件都在这里，外部无散落** |
| 版本手术面 | `build/`（不入 git，1.7GB）：`dl-1190.out` 解码树 773MB、`tree-1190-mod` 装配树 652MB、`interop1190` 112MB、`dex` 32MB、`md1190` 15MB、`novel_src` 24MB（1537 篇剧本日文原文）、`catalog` 17MB（catalog + 1537 bundle 名）、`audit` 12MB。详见 `build/README.md` |
| 构建产物 | `release/`（不入 git，但**是交付物不要清**）：v24 / v25-untl / v25-zh 三个 APK + 发布说明 |
| 发布仓 | GitHub `ztztfdsf/dotabyss-x-mod` |
| 上游参考 | 原作者 Jitsu 的维护线 `https://release.ntr.best/mod`（覆盖不如本线，**不合并、不使用其译文**） |
| 本线策略 | 继续跟版维护，不锁死版本；只维护自己的 `trans_latest` |
| 旧路径 | `G:\tmp\dl-new` **已废弃并清空**（内容已分类归档：核心迁进 `build/` 与 `tools/`，非核心移入 `G:\回收站\20261212-dlnew收敛清理`） |

**定位**：把官方日文包移植成 `.mod` 包 + 全量简体中文译文，做成发布版 APK。

---

## 二、包名、签名、构建

| 项 | 值 |
|---|---|
| 官方包名 | `jp.co.fanzagames.dotabyss_x_a` |
| mod 包名 | `jp.co.fanzagames.dotabyss_x_a.mod` |
| 共存 | **可以共存（v26 / 1.19.1 起）**——前提是把包内三个东西一起改到 `.mod` 命名空间：① 2 个自定义权限（`<包名>.permission.C2D_MESSAGE`、`<包名>.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`）② 3 个 provider authority（`uniwebview_fileprovider` / `firebaseinitprovider` / `adjust`）。
  **只改包名不改权限会 `INSTALL_FAILED_DUPLICATE_PERMISSION`**（Android 13+ 的 `DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION` 自动带原包名前缀）；**只改权限不改 authority 会 `INSTALL_FAILED_CONFLICTING_PROVIDER`**。
  更早的 v25 及以前版本没改这些，两个包互顶，装一个必须卸另一个 |
| 桌面显示名 | mod 版 v26 起为「ドットアビスX 汉化」，官方版为「ドットアビスX for Android」 |
| 签名 keystore | `keys/modkey-v2.jks`，alias `abyssmod`，证书线 `8fb9c845…` |
| 平板 | 联想平板，已装核心破解（CorePatch），可无视签名覆盖安装；分辨率 3200×1440，锁屏无密码 |
| 官方 APK 端点 | `https://dl-app.games.dmm.com/android/jp.co.fanzagames.dotabyss_x_a?stamp=<unix时间戳>` |

**构建铁律**：
- 不能在 zip 层直接改 `AndroidManifest.xml` 二进制字节（字符串池容量/chunk 大小/偏移表会失配，aapt2 判损坏）→ 必须 apktool 重编译。
- apktool 解码/重编译**不能带 `--no-res`**：带 `--no-res` 虽然快，但重编时 `res/` 与 `resources.arsc` 会与官方包不一致（官方 res 是混淆名如 `res/0C.xml`，apktool 重编的 arsc 指向标准路径）→ **启动秒崩**。必须整套 res/arsc/manifest/dex 都来自 apktool 重编产物，只有 `assets/` 与 `lib/` 从官方包拿。
- **`resources.arsc` 必须 `ZIP_STORED` + 4 字节对齐**（Android 11+ / targetSdk≥30 硬要求），压缩了会 `-124` 装不上。
- 官方每次新包会带回 `armeabi-v7a` 32 位库和 6.7KB 的 `libmain.so` stub；打 mod 要删 32 位库、把 `libmain.so` 换回 LemonLoader 1.27MB 引导库。
- dex 里 UA 补丁点 `^com\.dmm\.(app\.)*` 是 19 字节（长度前缀 `0x13`），追加 `\.mod$|` 后 26 字节（前缀 `0x1a`）；字符串变长后所有偏移要完整重算。

**出包流程**（1.19.1 / v26 起走这个；`port_1204.py` 是当前版本的入口，下次升级按它改）：
```
py -3 tools/port_1191.py     # 官方包 → 改 manifest 包名/权限/authority → 注入 LemonLoader 树
                             # → 塞译文 + UIDumpMod.dll → 强制 cfg PreferLocalFiles=false
                             # → 断言 resources.arsc 是 STORE → build/out-v26-unsigned.apk
zipalign -p -f 4 → apksigner sign（v1+v2+v3，口令走环境变量 KS_PASS）
→ apksigner verify --print-certs（证书必须是 8fb9c845…）
→ py -3 tools/check_apk.py   # 10 项终检，不过不发
```
打包顺序固定死：**组装 → zipalign → apksigner → 终检**。颠倒任何一步都会产生能签出但装不上的包。

只换译文、不动其他东西时，用 `py -3 tools/rebake_v25_zh.py`（注意：它常量写死 1.19.0，升级版本要先改它，或者直接重跑 `port_1191.py`）。

注意：重烤出来的包与旧成品 **zip 条目 CRC 全同、md5 不同**是正常的（打包时间戳差异），验收看条目 CRC 不看 md5。

**发布工具**：`tools/upload_release.py <apk> <release_id>`、`tools/gh_commit.py [文件…]`。两者都要 GitHub token —— 优先环境变量 `GH_TOKEN`，否则读项目根 `_gh_token.txt`（不入库）。

**上传前**：先测 Clash 节点上行带宽，慢就切节点（`http://127.0.0.1:9090`，secret 在 `C:\Users\8848\AppData\Roaming\com.follow\clash\shared_preferences.json`）。
上传后**三重校验**：① API `digest`（sha256）逐位一致 ② 头/中两处 Range 抽检 md5 一致 ③ `size` 逐字节一致。

**发布命名**：tag `v<游戏版本>-v<modver>-<zh|untl>`，asset `dotabyss-<版本>-mod-v<modver>-<zh|untl>.apk`，标题前缀「【未翻译版】」/「【完成翻译】」。
同一 Release 小改版不另开 release，asset 加 `_V2`/`_V3` 后缀并在说明末尾加日期段。

---

## 三、翻译机制（架构）

### 3.1 四张表 + 剧本

| 表 | 服务的通路 | 内容 |
|---|---|---|
| `static/zh_Hans.json` | MasterData 字段替换 | 技能/道具/关卡/角色/Boss 等字段 |
| `ui_texts/zh_Hans.json` | TMP 文本钩子 | ①`__global__` 值级兜底 ②`<Transform 路径>` 精确/通配 |
| `names/zh_Hans.json` | 剧情说话人名条、对话记录 | 角色译名 |
| `novels/<剧本ID>/zh_Hans.json` | 剧本整行精确匹配 | 剧情正文（行数组） |

脚本名对照：`tools/rebake_translations.py` 是旧名，现在叫 `tools/rebake_v25_zh.py`（默认读 `release/` 里的 untl 母包）。
人名映射表：`trans_latest/names/zh_Hans.json`（本档也见第七节术语表）。

### 3.2 核心机制（多次踩坑总结）

1. **TMP 钩子只查 `ui_texts`**，不查 `static`/`names`。static 只服务 MasterData 字段，两套通路不通 → 必须把 static 全表 + names 全表 + ui_texts 路径表全量兜底灌进 `__global__`（`tools/build_global_fallback.py`，幂等）。合并规则：只补缺失不覆盖精修、同原文多译法取多数、跳过单字 key / 无汉字编号型 / 占位假文 / 自映射。做完 `__global__` ≈ 1.89 万条。
2. **剧情正文是逐字渲染**：`Novel/.../MessageArea/MessageMaterialNovelText(Clone)` 每个 TMP 对象只 set 一个字。所以 `__global__` 里任何「单字 key → 多字译文」会让第二字折行竖排、叠压对话框（实例：`朝`→`早上`）。`jp_lint` 第 ④ 项专查这个。
3. **模板必须按具体度降序匹配**：通用模板先匹配会吞掉更具体前缀，留下半翻译（`ミッション終了まで あと27天`）。另需先剥掉「×N」数量后缀、做全半角冒号归一。
4. **三种分隔符形态两两互通**：`<br>` / 真换行 / 字面 `\n`（反斜杠+n 两个字符）。`SepNormalize.TryMatch` 已支持。
5. **novels 整行精确匹配、不 trim**：原文尾部多一个全角空格 `　` 就查不到 → 需补「带空白别名键」。
6. **`ui_texts` 的 key 若只按全路径根名写会整片死键** → 必须补 UIGroup 父节点短名/子名短相对键。
7. **窄框标签单字原文不能译长**（`客`→`客人` 会竖排叠压），单字标签保持等字长。
8. **模板里的 `{0}{1}{2}` 必须保留**，译成硬编码固定串会让界面数值冻结（倒计时恒「1天8小时23分」）。
9. **纯汉字原文**（如 `提供割合`）以前会被 `NeedsTranslation` 判「无需翻译」连查表都跳过；`TextHooks.cs` 已改为查表不被该标志拦断。
10. **模板吞前缀（半翻译）**：`{0}` 默认 `.+?` 能吞日文。凡「`{0}` + 数值单位（日/時間/分/秒/週間/年/回/体/人/個/枚/話/フロア/層/階/円/Lv/pt/%/F/G）」的模板，`TemplatePattern.IsNumericTemplate` 已把占位符收紧为 `[\d,，.．]+` —— `あと5個` 不再吐「あと5个」，匹配不上就落回原文。非数值模板（`{0}に出撃します。`，`{0}` 是地名）保持宽松。改这套规则必须跑 SelfTest。
11. **`{0}フロア` 译「{0}层」，`{0}フロア目` 才译「第{0}层」** —— 原文没有「第」时不要自己加，否则输入「第3フロア」会出「第第3层」。

### 3.3 缓存与更新

- **启动**：必拉远端 manifest 对账（与 `PreferLocalFiles` 无关），`ui_texts`/`static`/`names` 整表拉取。
- **`novels` 按需拉**：打开那一话时才按 manifest 哈希逐话比对下载，不是启动批量。
- `PreferLocalFiles = false` → 云端有新版就下下来覆盖（**客户端唯一正确取值**，所有发出去的包都必须是 false）。
  **打包自动强制**：`tools/port_1191.py` 的 `_force_cloud_cfg()` 会把包内 cfg 的 `PreferLocalFiles` 改写为 false 并断言命中 1 处，防上游 untl 包里的 `true` 被照抄带出去（v26 首次打包就踩了：LemonLoader 树取自 untl 包，那个包是 true）
- `PreferLocalFiles = true` → 本地已存在文件跳过哈希比对直接用，云端改过的旧文件**永不覆盖**，只能手动 push。
- **设备（平板）当前实际设为 `true`** —— 因为 GitHub raw 的 CDN 旧缓存曾把刚推的新表反覆盖回旧版（看着“没修好”），本地优先能避免。代价：设备不会自动跟云端，改完要手推。
- 整表译文**只在启动加载一次**，进程内不重读；novels 按话进 `_novels` 缓存，进过一次就不再刷新 → 热推之后**必须重启游戏**。
- 重启游戏**不会掉登录 token**（加密存在 shared_prefs/playerprefs.xml，已重启验证数十次）。
- 登录 token 过期需经日本出口重新登录；存档在服务端绑 DMM user_id，不随本地登录态丢失。

---

## 四、设备侧操作

```bash
ADB="C:/Users/8848/Android/Sdk/platform-tools/adb.exe"   # 中文路径场景配 MSYS_NO_PATHCONV=1
# 私有目录需 root
adb shell su -c 'ls /sdcard/Android/data/jp.co.fanzagames.dotabyss_x_a.mod/files'
```

| 用途 | 路径 |
|---|---|
| 游戏私有目录 | `/sdcard/Android/data/jp.co.fanzagames.dotabyss_x_a.mod/files` |
| 日志 | 同上 `/MelonLoader/MelonLoader/Latest.log` |
| 译文热推目录 | 同上 `/MelonLoader/UserData/AbyssMod/translations` |
| cfg | 同上 `/MelonLoader/UserData/AbyssMod.cfg` |
| Addressables catalog | 同上 `/com.unity.addressables/-<id>.bin`（明文可读，约 16MB） |
| MasterData | 同上 `/DownloadCache/<hash>.dat` |

- 截图坐标：平板 3200×1440，从缩略图读到的坐标给 `input tap` 要 **×1.6667**（503,547 → 838,912）。
- 锁屏无密码：`input keyevent KEYCODE_WAKEUP` 后 `KEYCODE_MENU` 即进桌面。
- **锁屏停在通知栏时**，游戏进程虽活着但 `Latest.log` 只写约 50 字节 bootstrap，不会推进 → 必须先解锁进主界面才能验证译文加载。

---

## 五、剧本（novels）获取与翻译

### 5.1 数据来源

- **剧本是服务器资源，每篇一个独立 bundle**，名字里带内容 md5，无法猜，必须从 catalog 查。
- catalog 只有设备跑过对应版本后才落在 `com.unity.addressables` / `UnityCache`，CDN 不直接给可下载的 catalog 文件名。
- URL 模板：
```
<CDN>/resources/android/r18/aas/<资源号>/aa/general-novel_assets_assets_project_lazyassets_general_novel_mainchara_<剧本ID>_<剧本ID>.txt_<hash>.bundle
```
（R18 线另有 `r18-only-novel_` 前缀；1.19.0 资源号 `15619`）
- **CDN 直连与 7890 机场都 403**，必须走 CF Worker 第二层（p2 worker）；突发并发会触发临时 403，降速重试即恢复。
- 找新资源号**不要暴力线性扫**，先从现有版本 catalog 的 `m_InternalIds` 读 URL 结构反推。
- **备用路线**：设备 `UnityCache/Shared/<bucket>/<hash>/__data` 按大小窗口 4k~120k 打包 tar 拉回，UnityPy 遍历 TextAsset（`m_Name` 形如 `evs_/men_/hmn_/hmr_/mas_`+数字，`m_Script` 是整段脚本）；120k~900k 窗口里没有剧本。
  这条只在拿不到 catalog 时用，能拿 catalog 就用全量枚举。

### 5.2 五种行类型，一个都不能漏

| 行类型 | 是什么 |
|---|---|
| `message` | 旁白/正文 |
| `messageTextUnder` | 画面下栏补述 |
| `l2dmessage` | **Live2D 立绘台词（量最大，约 8300 行）** |
| `dotmessage` | Q 版气泡对话 |
| `messageTextCenter` | 场景字幕（含 `<size=48>`） |

- 行格式：`<类型>,<说话人>,<正文>,,<voiceId>,<元数据…>`
- **key 必须按第一个 ASCII 逗号截断**，否则尾部 `,vc_xxx` / `,,109201000G,NORMAL` 让 key 永远匹配不上（曾把 8404 行已译台词误判为缺失）。
- `title` 行全是「タイトルを設定してください」占位，真标题在 MasterData，**不用翻**。

### 5.3 翻译流程

```
UnityPy 抽 TextAsset → src/<剧本ID>.json（日文行数组）
                     → zh/<剧本ID>.json（译文行数组，行序严格对齐）
                     → py -3 tools/merge_novels.py --src <翻译目录> --apply
```
- 大批量用多路并行子代理（每路约 40 话 / 750 行）。
- 合并时**只补真正缺的键，绝不覆盖已审定译文**。
- 子代理产出**必须再过 4~6 路独立审查**（每路约 105 行全量读），报告逐条对照日文原文判定后才采纳 —— **审查员也会看错**（历史：12 条「严重」只落实 19 条含推翻 3 条）。

---

## 六、质量校验与审查

### 6.1 发版前四项必绿

```bash
py -3 tools/jp_lint.py lint --root trans_latest      # 四项全 0（见下）
dotnet run --project tests/UIDumpMod.SelfTest -c Release -- "trans_latest/ui_texts/zh_Hans.json"
py -3 tools/glossary.py --root trans_latest --report docs
py -3 tools/build_manifest.py --root trans_latest && py -3 tools/publish_translations.py
```

`jp_lint` 的四项具体是什么：
1. **假名残留**：译文里出现平假名/片假名
2. **纯汉字日文标记字**：`総合戦力` 这类日式汉字（靠 268 字标记表）
3. **占位符越界**：值里的 `{N}` 必须是原文 `{N}` 的子集，多一个就报
4. **`__global__` 单字 key 译成多字**：逐字渲染会竖排溢位（`朝`→`早上` 那种）

常用参数：`lint --root <目录>`、`--report`、设计性跳过 201 条（占位假文/编号型）。

### 6.2 审查方法

- 用 **5 个不同模型**做中英对照全量阅读，专门抓 novels 行错位这类系统性错误。
- 审查/修复类任务放后台并行跑，不阻塞主线；当版翻译未完成时优先翻完。
- 并行审查子代理对 `trans_latest` **只读**，只写自己名下的 `<模型名>.tsv` / `<模型名>.md`（主进程同时在改译文）。
- 报告里的建议译文**必须真正读懂日文原文后重写**，不得照抄现有译文；筛法噪音过大就换筛法。
- **机械筛对「意译后被串到 2 位外 key」的错位召回不稳**，必须再补一层长旁白句（key 汉字 ≥8）全量通读。
- 共享 review 目录下同名报告冲突时，先把旧文件原样移进备份子目录（只移不删），各分片用自己命名的临时目录。

### 6.3 已修过的典型系统性错误

| 错误 | 规模 | 根因 |
|---|---|---|
| novels 行错位（跨话整体后移一位） | 10 话 200+ 条 | 原文行被拆/合并后旧译文没重排（novels 以**日文原文行**为 key，不是行号）。定位靠 `names` 表的人名映射逐条比对：key 含「ファリス」而 value 缺「法莉丝」即错位，比长度比例/重复检测可靠得多 |
| 模板译成硬编码固定串 | 50 条 | `{0}{1}{2}` 丢失，倒计时冻结 |
| `あと*` 模板被批量写死 | 8 条 | 替换脚本误伤真实模板 |
| `__global__` 单字 key 译多字 | 7 条 | static/names 兜底灌进来的 |
| 台湾用字「著」 | 1042 文件 6189 处 | 持续态应为「着」（保留著名/显著/著作/土著/著者/昭著/卓著/遗著/原著/专著） |
| 繁体残留 | 13 条 | `opencc.OpenCC('t2s')` 逐条 convert 差值检出（opencc 不改「著」，那批单独扫） |
| 短原文译长挤竖排 | 2 条 | 窄框标签宽度（`客`→`客人`、`野生`→`野性本能`） |
| 模板吞前缀半翻译 | 22 条泛化模板 | 见 3.2 第 10 条 |

补充：value 末尾孤立的「/」是残留的 `<br>` 标记，可全局正则批量修，不算行错位。
台湾用字除「著」外还有「介面→界面」「点选→点击」「萤幕→屏幕」「图示→图标」。

---

## 七、术语与口径

| 原文 | 统一译法 | 备注 |
|---|---|---|
| ルクスノヴァ | 卢克斯诺瓦 | static/names 639 条主口径，`LuxNova`(249)、`露克斯诺瓦`(83) 全并过来 |
| フェレスティア | 费蕾丝提亚 | 不写「菲蕾丝蒂亚」 |
| シリアルコード | 兑换码 | 确认按钮 `入力` 译「输入」 |
| 亀頭 / 龟棱 | 龟头冠 | 既有口径 |
| 旦那さま（玛丽娜对客人） | 老板 | 不写「老板大人」 |
| 絆 | 羁绊 | 「好感」12 条已统一为「羁绊」（原文本身写「好感度」的保留） |
| 屏幕 / 图标 | — | 不写「萤幕」/「图示」 |
| 膣 | 正文不出现 | 膣内→阴道内、膣肉→阴肉；作为 key 的日文原文保留「膣」 |
| 芙蕾尔自称 | 我 | 不用「人家」（主线 90 次「我」vs 1 次「人家」） |
| やばい / ヤバい（H 场景） | 不行了 / 很刺激吧 | **正向赞叹**，不译「糟了」 |
| ウェンディ → 「你」 | 正常 | 日文人名转英文（LuxNova）也属正常译法，质检不算错 |

---

## 八、服务器下发文案

- 兑换码三态（成功/失败/已使用）文案**由服务器下发**，不在客户端 `global-metadata.dat`（35.9MB / 约 38 万字符串，搜 `シリアル`、`コードが正常`、`プレゼントボックス` 命中全 0）。
- 这类只能靠**设备实测触发 + `Latest.log` 抓取**，再补进 `ui_texts` 的 `__global__` 值级键。
- 已补：成功→「兑换码已验证成功。奖励将送至礼物箱。」、失败→「输入失败。请确认输入内容是否正确。」、已使用→「兑换码为本人已使用。」

---

## 九、版本演进记录

| 版本 | 内容 |
|---|---|
| v24 | 1.18.0 |
| v25（untl） | 1.19.0 移植，未翻译版（已被取代） |
| v25-zh | 1.19.0 完整汉化，242,897,386 B（V3），`__global__` 18917 条，novels 1537 话 |
| v26-zh | 1.19.1 完整汉化，242,913,213 B（V2，修 arsc STORE），`__global__` 18917 条，novels 1537 话；**首次可与官方包共存**（权限/provider 改 `.mod` 命名空间）+ 显示名「ドットアビスX 汉化」 |
| v27-zh | 1.20.1 完整汉化，243,433,993 B，`__global__` 20188 条，novels 1585 话（1.20.1 新增 static 1417 条 + 剧情 17 话 621 条，译文走云端更新） |
| v28-zh | 1.20.2 完整汉化，243,600,341 B，随包最新译文（1,589 文件 / novels 1,585 话 / `__global__` 20,188 / static 157 表 / names 559）；1.20.2 仅热修深渊代码弹窗逻辑无新文本 |
| v29-zh | 1.20.3 完整汉化，243,604,531 B，译文同 v28；1.20.3 仅热修战斗动作结束时的无敌标记清理（`RemoveInvincibleFlags`）无新文本 |
| v30-zh | 1.21.0 内容更新版，244,129,007 B；随包仍是 1.20.3 时的译文（1,589 文件 / 1,585 话 / `__global__` 20,188）；**1.21.0 新增文本已于 2026-12-30 补译并推云端**：剧本 74 话 3016 条（catalog 1652 话）、static 1400 条（159 表）、TextData 34 条、人名 56 条（615 条）、`__global__` 20841 条（兜底后 20841→20841），manifest `9b34beae`；**遗留 7 话 255 行已于 2026-12-30 补译完毕**（`hmr_11330100022/031/032/033/041/042/043`，novels 1652→1659 话），manifest `09a2373e` |

---

## 十、翻译顺序表

**每次游戏更新后按顺序推进 → 见 [`TRANSLATION-ORDER.md`](TRANSLATION-ORDER.md)。**
机制说明见 [`TRANSLATION.md`](TRANSLATION.md)；上游移植步骤见 `UPDATE_SOP.md`；术语全表见 `GLOSSARY.md`。

---

## 十一、工具速查（全在 `tools/`）

| 脚本 | 作用 |
|---|---|
| `jp_lint.py lint --root trans_latest` | 四项质量扫描（假名/汉字标记/占位符越界/单字多译） |
| `audit_novels.py --raw build\novel_src\_alldl_raw --novels trans_latest\novels` | 剧本覆盖率审计（五种行类型；有缺口 exit 1） |
| `spk_names.py --raw build\novel_src\_alldl_raw` | 扫说话人名（CSV 第 2 列），G 类漏翻专用 |
| `merge_novels.py --src <翻译目录> --apply` | 把批量翻译结果并回 novels（默认不覆盖已审定） |
| `unify_terms.py` | 专名/未翻译词统一（按原文词位对齐替换，不误伤） |
| `check_apk.py` | 发布前 10 项终检（arsc STORE/对齐/cfg/CDN/条目数/包名/签名…） |
| `fetch_range.py` | 分块 Range 下载官方包（`.parts` 断点续传，经单次 curl 常被掐） |
| `build_manifest.py --root trans_latest` | 重算 manifest 哈希 |
| `publish_translations.py` | `trans_latest` → `translations/` 镜像 + 摘要校验 |
| `build_global_fallback.py` | static + names + 路径表 全量兜底灌进 `__global__`（幂等） |
| `glossary.py --root trans_latest --report docs` | 专名一致性校验/重建对照表 |
| `rebake_v25_zh.py` | 只换译文的 zip 层重烤（+ 同步新 DLL、cfg）※ 常量写死 1.19.0 |
| `port_1204.py` | **当前版本的出包入口**（1.21.0）：改 manifest/注入/塞译文/断言 arsc |
| `port_1191.py` / `port_1201.py` / `port_1202.py` / `port_1203.py` | 旧版移植脚本（当模板参考） |
| `port_v25.py` | 上一版移植脚本（当模板参考） |
| `dl_all.py` / `dl_miss.py` | 按 bundle 名清单从 CDN 拉剧本（经 CF Worker） |
| `extract_all.py` | UnityPy 抽 TextAsset → 日文原文 txt |
| `cat_ids.py` / `cat_hdr.py` | 从设备 catalog 抽全部剧本 bundle 名 / 解 catalog 头 |
| `scan_aas.py` / `probe_aas.py` | 探测 aas 资源号（**别暴力线性扫**，先从已有 catalog 反推） |
| `diff_apk.py` / `meta_diff.py` | 两个 APK 逐条目比 zip / 比 `global-metadata.dat` 字符串集 |
| `gh_commit.py` / `upload_release.py` | 绕 git push 的 Git Data API 提交 / 分块上传 Release asset |
| `leak2table.py` | LEAK 日志 → 补译 |
| `noaunpack.py` / `audit_missing.py` | MasterData 读取 / 增量审计 |
| `il2dis.py` | il2cpp 元数据查询 |

CDN catalog 路径格式：`aas/<资源号>/aa/catalog_1.bin`（可返回 200）；`catalog_1.hash` 里的内容不是拼出该文件名的片段。
设备上的 catalog 不是明文 JSON，而是自定义分桶压缩格式（文件头 `0x24` 偏移处是 bucket 数）。

`tools/` 下脚本一律用 `__file__` 推导项目根，**禁止硬编码绝对路径**。

**环境限制（Windows）**：bash(MSYS) 里没有 `python`/`python3`，用 Windows `py` 启动器；
MSYS 对含中文的绝对路径会丢盘符前缀（`D:\…` 变相对路径 `d\…`，曾误建 `G:\d`）——
中文/空格路径的文件操作一律用 PowerShell + `-LiteralPath`。

---

## 十二、踩坑归档（低频但致命）

| 坑 | 处理 |
|---|---|
| 启动卡 NOW LOADING / 初始化失败 | **先装官方原装包做对照**，确认是不是包本身的问题，再回去改包 |
| 重烤包 md5 与原包不同 | 正常（zip 时间戳差异）。比 **zip 条目 CRC**，不比 md5 |
| `uploads.github.com` TLS 握手失败 | 大部分节点不行。实测可用：台湾_03、韩国02；日本全系/香港/新加坡/美国大多不通 |
| Range 抽检拿不到内容 | `browser_download_url` 会 302 到 CDN，curl 必须加 `-L` |
| 改 Release 说明后原说明消失 | API PATCH 只传 `body` 会整体覆盖，必须先把原 body 读回来拼接 |
| 设备锁屏停在通知栏 | 游戏进程活着但日志只写 50 字节 bootstrap，必须先解锁进主界面 |
| 官方说“新增 N 个类型”≠有 N 张可翻译表 | 1.19.0 新增 22 类型实际只 6 张纯 ID 零文本表（表数 424→430），以 `audit_missing.py` 逐表逐字段 diff 为准 |
| 别人装不上报 `-124`，本地 `install -r` 却成功 | `resources.arsc` 必须是 **STORE（不压缩）+ 4 字节对齐**，targetSdk ≥ 30 的硬规则。小米等机型的**增量安装会跳过该检查**，所以本地装得上不代表别人装得上；验证加 `--no-incremental`。顺序必须 组装 → `zipalign -p -f 4` → `apksigner`，反了或中间改 zip 都会破坏。发布前跑 `tools/check_apk.py` 门禁 |
| 装机后启动秒退（`network_security_config` 找不到） | 官方包的 `res/` 是**混淆文件名**（`res/0C.xml`），apktool 重编的 `resources.arsc` 指向**标准路径**（`res/xml/network_security_config.xml`）。只换 arsc 不换 res 必崩 → `res/` + `resources.arsc` + `AndroidManifest.xml` + `classes*.dex` 必须**整套来自 apktool 重编产物**，其余（assets/lib）才从官方包拿 |
| 装官方包报 `INSTALL_FAILED_DUPLICATE_PERMISSION` | 不是包名冲突，是权限名冲突：`<包名>.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION` 和 `<包名>.permission.C2D_MESSAGE` 两个包都声明了 → 权限名也要加 `.mod`；另外 3 个 provider authority 不加会 `CONFLICTING_PROVIDER` |
| MasterData 首启拉不下来卡 NOW LOADING | 出口带宽十几 KB/s 时 `MasterDataStore.DownloadFirstAsync` 连接超时，官方原装包同样卡 |
| 大 APK 上传中途被 reset | 不是 GitHub 的问题。先测节点上行，逐节点探 `uploads.github.com`（返回 302/200 才可用）再传 |
| Clash 切节点 | `PUT http://127.0.0.1:9090/proxies/<组名>`，body `{"name":"<节点>"}`，Header `Authorization: Bearer <secret>`（secret 在 `%APPDATA%\com.follow\clash\shared_preferences.json` 或 `config.yaml`） |
| 文件名为 Windows 保留名（`nul`）或尾部带空格 | `Test-Path`/`Move-Item` 会被路径规整裁掉；需 `\\?\` 前缀，且源和目标**都**要带（否则 .NET 报跨卷移动无效）。注意 `nul.bak` 也是保留名，Move 会写进空设备 |

## 十三、密钥与发布安全（2026-12-12 补）

- `keys/` 下的私钥（`modkey-v2.jks`、`abyssmod-v2-key.pem` 及 `.b64.txt`）曾在公开仓库跟踪过，
  现在已 `git rm --cached` + `.gitignore` + 从云端树删除，但 **git 历史里仍有**。
  处置：2026-12-12 已按 A 方案 `git filter-repo` 重写全部 126 个提交、force push 覆盖远端，
  工作区文件保留（`.gitignore` 已排除），证书三件保留。仓库 0 fork。
  **但旧 commit 变 unreachable 后仍可通过 SHA 下载私钥**（实测 blob API 返 200，GitHub 保留 ~90 天），
  彻底清除须 GitHub GC；**已评估并决定不发工单**（威胁模型=官方渠道可控），
  模板留档 `docs/GITHUB-PURGE-REQUEST.md`（待清 blob：私钥 `03ddf7b0…`、误推 bundle `81c57d9d…`）。
  防线=唯一发布页+证书指纹 `8fb9c845…`+sha256+版本号上限；
  触发条件（伪造包实际流传/非本人 Release）见 `docs/SIGNING.md`「什么情况下必须改主意」。
  **踩坑**：`git bundle create "../x"` 在 Git Bash 里会落到仓库根，被 `git add -A` 提交；
  备份文件必须放仓库外，`.gitignore` 已加 `*.bundle`。
  三个方案取舍与减损措施见 `docs/SIGNING.md`「已经泄露过怎么办」。
- `gh_commit.py` 的删除判断必须排在 `os.path.isfile` **之前**：`git rm --cached` 只移出索引、
  本地文件还在，先判 isfile 会把私钥当成待上传内容再推一遍（本轮中招两次）。
- 打包时 `UIDumpMod.dll` 用本地编译产物覆盖包内旧款（`port_1191.py` 的 `OUR_DLLS`），
  缺文件直接 `sys.exit`。否则"改了代码、包肉还是旧的"。

# dotabyss-x-mod

ドットアビスX for Android（Dot Abyss X / DMM GAMES）的民间简体中文整合 mod 仓库，非官方、与 EXNOA / FANZAGAMES / DMM 无关。

> ⚠️ 本仓库是上游汉化停更期间的自建延续线，现在与上游同一作者维护的版本并行；本线的差异在于翻译覆盖面更全（ui_texts / static 全表 + 剧情正文）。使用第三方客户端登录线上服务存在账号风险，请自行评估。游戏本体请在 [DMM GAMES](https://games.dmm.com/) 正版渠道下载。

**上游维护线（同一作者 Jitsu，已恢复更新）**：<https://release.ntr.best/mod> · 历史原发布处（1.14.4 时代）<https://github.com/anosu/DMM-Mod/releases/tag/mod-dotabyss-v30>

## 这是什么

对官方 APK 的整包重打包（repack），基于社区 mod 作者 Jitsu 的 AbyssMod v1.1.4（MelonLoader/LemonLoader 注入方案），随官方版本升级维护。**本仓库发行版只包含翻译功能**：

- 官方 `jp.co.fanzagames.dotabyss_x_a` → 共存包名 `jp.co.fanzagames.dotabyss_x_a.mod`（可与官方包并装）
- arm64-v8a only · **Android 7.1+（minSdk 25 / targetSdk 36）**
- 进程内挂载 .NET 运行时（LemonLoader = MelonLoader 安卓移植），加载两个 mod：
  - **AbyssMod.dll + Utility.dll**（原作者 Jitsu v1.1.4，无源码）：Harmony 补丁，剧情/UI/MasterData 翻译核心。
    原作者二进制按 1.14 interop 编译，在 1.15.0 新 interop 下有三处崩溃/错杀路径，由
    **AbyssModPatcher**（`src/AbyssModPatcher/`）在构建时做 IL 手术：拆除 Toast 渲染链、
    挖空错杀 spine CG 的三个渲染 hook。翻译逻辑零改动。
  - **UIDumpMod.dll**（本仓库自研，`src/UIDumpMod/`）：运行时 UI 兜底翻译层，修复预制体
    路径与运行时路径失配导致的数千条翻译失效
- 登录 WebView UA 与官方包对齐（消除 `.mod` 包名暴露）
- 游戏本体 `libil2cpp.so` / `libunity.so` / `global-metadata.dat` 与官方包逐字节一致，无代码注入、无其他功能改动

## 翻译是怎么加载的（重要）

**译文以本地为准，不依赖任何在线服务。**

```
APK 内置  assets/LemonLoader/deployment/UserData/AbyssMod/translations/
   ↓ 首启由 LemonLoader 释放到
设备      /sdcard/Android/data/<包名>/files/MelonLoader/UserData/AbyssMod/translations/
   ↓ AbyssMod 启动时读取（本地优先）
游戏内生效
```

- 首启后完全离线可用，不联网、不校验、不拉取。
- **译文热更（主更新通道）**：`AbyssMod.cfg` 的 `[Translation] CDN` 指向本仓
  [`translations/`](translations/) 目录（GitHub raw）。游戏启动时拉 manifest 比哈希，
  不一致就自动拉新覆盖本地——**改译文只需 `python tools/publish_translations.py` + git push，
  设备下次启动自动更新，无需重装 APK**。
- 离线/拉取失败时 AbyssMod 自动回退本地文件继续工作，只留一条 warning，不影响使用。
  想把本地锁死为一等公民，把 `[Translation.Cache] PreferLocalFiles = true` 即可。
- APK 内置的译文只是首启基线；长期更新靠云端拉取，两者互不冲突。

细节（文件布局、摘要算法、热更与排障流程）见 [`docs/TRANSLATION.md`](docs/TRANSLATION.md)。

## 仓库结构

```
src/UIDumpMod/        UIDumpMod 源码（.NET 10；Core + TextHooks + Translation/ 纯逻辑层）
src/AbyssModPatcher/  对原作者 AbyssMod/Utility 二进制做 IL 手术的工具（修复新 interop 下的崩溃点）
tests/UIDumpMod.SelfTest/  翻译逻辑自测（PC 端可跑，改逻辑先过它）
tools/  novel_pull.py     — 版本更新时剧情拉取/解包/合并流水线（SOP ⑤）
        """ 剧本工具链（catalog 全量枚举路线）"""
        cat_ids.py        — 从 catalog 抽全部剧本 bundle 名（带 md5）
        cat_hdr.py        — 解析 catalog 二进制头（Keys / InternalIdPrefixes）
        scan_aas.py       — 扫 aas 资源号（catalog_1.hash 探测）
        probe_aas.py      — 经 CF Worker 单号探测是否存在
        dl_all.py         — 拉全量 1537 个剧本 bundle → build/novel_bundles
        dl_miss.py        — 只拉缺失清单（参数：bundle 名 json）
        extract_all.py    — UnityPy 抽 TextAsset → build/novel_src/<nid>.txt
        """ 打包与发布 """
        rebake_v25_zh.py  — 只换译文的 zip 层重烤（母包 → build/ 下）
        port_v25.py       — 1.19.0 移植脚本（下次版本升级当模板改）
        diff_apk.py       — 两个 APK 逐条目比 zip（新增/删除/CRC 变化）
        meta_diff.py      — 两个包的 global-metadata.dat 字符串集 diff
        gh_commit.py      — 绕过 git push 的 Git Data API 提交
        upload_release.py — 分块上传 APK 到 GitHub Release（走 7890）
        leak2table.py     — LEAK 日志 → ui_texts 补译维护工具
        glossary.py       — 专有名词一致性校验/统一工具
        glossary-fix.json — 人工确认的译名统一表
        jp_lint.py        — 假名/纯汉字日文/繁体残留全量扫描（收口门禁）
        build_manifest.py — 重算翻译表摘要并写回 manifest
        check_manifest.py — 校验整棵译文树与 manifest 是否一致
        il2dis.py         — il2cpp 元数据便捷查询
docs/   GLOSSARY.md       — 专有名词对照表（唯一权威译名来源）
        glossary.json     — 同上，机器可读版
        UPDATE_SOP.md     — 版本更新九步流程（含 interop 重生成与二进制手术）
        TRANSLATION-ORDER.md — ★每次游戏更新后的译文覆盖顺序表（十步 + 更新日 checklist）
        TRANSLATION.md    — 翻译加载机制 / 数据格式 / 排障手册
        TRANSLATION-STATUS.md — 各表规模、版本进度、本轮修掉的系统性根因、待办
        MEMORY.md         — 项目记忆总档（工作区/构建/机制/设备/术语/发布，唯一权威）
        SIGNING.md        — 签名线、密钥位置与备份、重签命令、换线影响
        AbyssMod.decompiled.cs（原作者 mod 的反编译参考，只读）
build/  README.md         — 版本手术面说明（解码树/装配树/interop/dex/MasterData/剧本原文/catalog）
release/                — 成品 APK（v24 / v25-untl / v25-zh）与发布说明
```

接手维护请先读 [`docs/MEMORY.md`](docs/MEMORY.md)（**项目记忆总档，先看这份**）、[`src/UIDumpMod/README.md`](src/UIDumpMod/README.md)（架构与踩坑记录）、[`docs/TRANSLATION-ORDER.md`](docs/TRANSLATION-ORDER.md)（**出新版本照此顺序执行，才不会漏翻**）、[`docs/UPDATE_SOP.md`](docs/UPDATE_SOP.md)（包移植与二进制手术）、[`docs/TRANSLATION.md`](docs/TRANSLATION.md)（翻译数据怎么加载、怎么热更、怎么排障）和 [`docs/GLOSSARY.md`](docs/GLOSSARY.md)（**译名唯一权威来源，改任何名字前先查这里**）。改翻译逻辑前先跑 `dotnet run --project tests/UIDumpMod.SelfTest`，全部通过再装机。

## 翻译状态（1.19.0 / v25-zh 当前树）

| 部分 | 规模 | 说明 |
|---|---|---|
| 剧情（novels） | **1,537 话 / 67,610 条** | catalog 全量枚举的 1,537 篇剧本全部覆盖；抽取含 `message` / `messageTextUnder` / `l2dmessage` / `dotmessage` / `messageTextCenter` 五种行类型 |
| MasterData 翻译表（static） | **156 表 / 21,250 条** | 深渊层数、商店礼包、活动任务、职业、角色档案、寝室名、图鉴等全量 |
| UI 文本（ui_texts） | **7,534 路径 / 12,465 条** | 其中 `__global__` 值层 **18,874 条**（static + names + ui_texts 路径表全量兜底合并，TMP 钩子唯一入口） |
| 角色名/专有名词（names） | **539 条** | 译名统一规则见 [`docs/GLOSSARY.md`](docs/GLOSSARY.md) |
| **合计** | **120,738 条** | 详见 [`docs/TRANSLATION-STATUS.md`](docs/TRANSLATION-STATUS.md) |

收口门禁（发布前必跑，四项全 0 才算翻完）：

```
python tools/jp_lint.py lint --root trans_latest       → 假名 0 / 汉字标记字 0 / 占位符越界 0 / 单字多译 0
dotnet run --project tests/UIDumpMod.SelfTest -c Release -- "trans_latest/ui_texts/zh_Hans.json"
python tools/check_manifest.py --root translations     → manifest 摘要全部一致
python tools/glossary.py --root trans_latest --report docs → 译名一致，无旧写法残留
```

基础译文来自社区繁中镜像（`0BlueYan0/dotabyss-translation-zh_Hant`，原 anosu 布局）经 OpenCC t2s 转换（只转值不转 key），MasterData/UI 缺口部分为本仓库人工补翻。UI 残留日文的持续修复方法见 `tools/leak2table.py` 头部注释。

> **斯卡雷特（スカーレット）剧情修复（v14）**：上游镜像把该角色 6 话（`107801*`，共 12 个文件 594 行）的译文整段填成了一部中国网络小说的正文，内容与日文原文完全无关。本仓库已将这 594 行**从日文原文全部重译**并替换，同时全量扫描确认其余 1327 话无同类问题。
>
> **专有名词统一（v14）**：同一角色在旧包里存在多种译名（如 `スカーレット` 既有「斯卡蕾特」又有「斯卡雷特」、`アリシア` 有「艾利西亚/阿莉西亚」）。已在本地建立 [`docs/GLOSSARY.md`](docs/GLOSSARY.md) 作为翻译时的唯一权威译名表（配套校验工具 `tools/glossary.py`），并全库统一 1400+ 处。规则：界面显示名以 `names` 表为准，正文/表/UI 必须与之一致。

## 版本

| 版本 | 基线 | 说明 |
|---|---|---|
| 1.19.1 · mod v26（**完成翻译版**，当前发布） | 官方 1.19.1 (versionCode 40) | 官方小热修（metadata +2,348 B，`assets/bin/Data` 1,385 条中 1,383 条 CRC 相同），**新增可译文本 0 条、新增 MasterData 表 0 张**，译文直接沿用 v25 完整汉化树（novels 1,537 话 / ui_texts 7,535 路径 / 18,883 条兜底 / static 156 表 / names 539）。**本版首次做到与官方包共存**：包内 2 个自定义权限（`C2D_MESSAGE`、`DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`）和 3 个 provider authority（`uniwebview_fileprovider`/`firebaseinitprovider`/`adjust`）全部改到 `.mod` 命名空间，官方版和汉化版可同时装在一台设备上（此前会 `INSTALL_FAILED_DUPLICATE_PERMISSION`）；桌面显示名改为「ドットアビスX 汉化」。实质新增内容：3 个角色 ID（`cha_113300/113800/115300`）、世界 Boss 灾厄任务模型、奖励发放来源追踪 |
| 1.19.0 · mod v25（**完成翻译版**，Release asset `_V3.apk`） | 官方 1.19.0 (versionCode 37) | 与 `v25-untl` 只差译文：1.19.0 新增剧情 **7 话 342 条全译**（联合迎击战开场 / 半周年演唱会前后篇 / 阿库娅初次探索 / 珠里『花魁』/ 芙蕾尔 / 菲莉娅的过去）；**三类系统性漏翻根因修复**（字面 `\n` 与真实换行不匹配、纯汉字日文被跳过、static+names 全量并入 `__global__` 兜底）；补 58 条通用 UI 词；novels 1,537 话、ui_texts 7,535 路径 / 18,883 条兜底、static 156 表、names 539；**翻译自动更新改为开启**（PreferLocalFiles=false）。`_V3` 额外修**模板吞前缀半翻译**（`あと5個`→「あと5个」、`第3話`→「第第3话」）：数值类模板的占位符收紧为只吃数字。**已被 v26 取代** |
| 1.19.0 · mod v25（未翻译版） | 官方 1.19.0 (versionCode 37) | 客户端移植完成、安装包手术面与 v24 一致（manifest 版本 / arsc 包名 / 删 v7a / 换 LemonLoader 引导库 / Toast 文案）；去码与云端热更保留；**1.19.0 新增的 22 张 MasterData 表（皮肤卡池 / 世界 Boss Raid / 遭遇战加成 / 主页 PV / 卡池里程）文案未翻译**，现有译文沿用 1.18.0 权威树。**已被上方完成翻译版取代** |
| 1.16.1 · mod v20 | 官方 1.16.1 (versionCode 34) |基线升 1.16.1（vc34，官方纯数值平衡 patch：连锁技攻击加成翻倍 30 行 + 纹章冲击初始层数 20 行，零新增可译内容）；dex/resources.arsc 逐字节未变，全部手术直接继承；interop 198 个复用（绑定面 diff 21/21 无消失）；译文烤入 7,994 路径 / 13,570 条（含 Scene_ 前缀系统性修复 1,194 条运行时路径副本 + 道具页/等级同步页边角修复 + 色标词兜底）；缺口审计真缺 0 |
| 1.16.1 · mod v21 | 官方 1.16.1 (versionCode 34) | 动态 CG 马赛克根除（MosaicHooks v10：CubismRenderController.OnLateUpdate 后置处决 Mosaic drawable）；译文同步 11-15 权威树（防衛戦布阵页 82 条死键迁移 + 好友页全页 + 2,472 条 Scene_/猜根名死键降级为短相对键）；CDN 云端热更源已启用 |
| 1.18.0 · mod v24 | 1.18.0 (vc36) | 新角色阿尔巴/朱里 + 半周年活动；新剧情 27 话全译（1,247 条）；WorldDrop 世界掉落活动界面 19 条（一手 LEAK 路径）；探索界面 8 条；酒馆对话补齐；ui_texts 7,510 路径 / static 153 表 / novels 1,455 话；译文总量 97,994 条 |
| 1.17.0 · mod v22 | 1.17.0 (vc35) | [下载](https://github.com/ztztfdsf/dotabyss-x-mod/releases/tag/v1.17.0-v22) | 新角色安莉/蕾雯 + 19 话剧情全译 + 静态表 479 条 + 云端热更源烤入 |
| 1.16.0 · mod v19e | 官方 1.16.0 (versionCode 33) | 新签名线 v2 首发。基线升 1.16.0（vc33），interop 代理经 metadata diff 验证复用旧 198 个；**新剧情 32 话全译**（镜影回廊第五届 + 艾什莉/法莉丝 日常×3 + 角色剧情×9 + 寝室×3）；static 新增 336 条（1.16.0 新角色/装备/活动行）；names 新增 4 个专名；ui_texts 补齐 `難易度選択`；**边角文案补齐 164 条**（功能标签/商店/账号关联/删号/清缓存/支付订阅/下载维护/通用按钮，按深度 1~26 全层通配注入，ui_texts 6,724→6,750 路径）；缺口审计真缺 0（余 905 条为设计性跳过）；签名换新线 v2 `8fb9c845…` |
| 1.15.0 · mod v18 | 官方 1.15.0 (versionCode 32) | **纯汉字日文根治**：日文标记字表 50→268（全表反推生成法），TextData 漏翻的 148 条纯汉字日文入 `__global__`（角色筛选/装备弹窗/灾厄防卫/商店/娼馆营业/深渊事件效果/武器种类）；ui_texts 6816→**6868**；UIDumpMod **1.12.0**（仅本地构建，未发布） |
| 1.15.0 · mod v17B | 官方 1.15.0 (versionCode 32) | **当前对外版本**。修复进入 H 剧情 CG 黑屏（AbyssMod 旧 interop 渲染 hook 错杀 spine 模型，手术 no-op 定罪修复）；MasterData 全表清扫至 **152 表/18497 条**；UI 路径增至 **6570**；UIDumpMod 1.9.0 纯翻译版（Toast 已拆除） |
| 1.15.0 · mod v17 | 官方 1.15.0 (versionCode 32) | 游戏本体升级 1.15.0；interop 代理按新 metadata 重生成（修复闪退/字体丢失）；payload.json 修复；**38 话新剧情人工全译**（活动主线 + 亨丽埃塔/千寻）；Toast 改 UIDumpMod 自绘原版视觉（旧渲染链在新 interop 下 coreclr abort） |
| 1.15.0 · mod v15/v16 | 官方 1.15.0 (versionCode 32) | v15 首版（已损坏勿用）；v16 修复闪退+字体但 Toast 渲染链崩溃（已被 v17 取代） |
| 1.14.6 · mod v14 | 官方 1.14.6 (versionCode 31) | 纯翻译版：AbyssMod + UIDumpMod + 全量翻译包 + 斯卡雷特剧情重译 + 全库专名统一 |
| 1.14.6 · mod v13 | 官方 1.14.6 (versionCode 31) | 含上游斯卡雷特剧情的坏译文与旧译名（已被 v14 取代，保留存档） |

- 基线从官方 1.14.4 升级到 1.14.6 直连包，再到 1.15.0（1.15.0 的 `global-metadata.dat` 有变化，但差异为纯增量：+134/-10 类型，经 il2cpp 双版本 diff 验证旧 interop 代理与 mod DLL 兼容复用）
- 内置启动 Toast 版本号同步为 1.15.0
- 签名：**v19e 起为新签名线 v2**（`CN=AbyssMod Archive v2`）；v14～v18 为旧线（`CN=AbyssMod Archive, O=ntr.best`），两线签名不同无法互相覆盖安装。v14～v18 同线可互相覆盖安装；**与 1.14.4 时代作者的 DMMMODKE 签名不同，无法覆盖安装旧 mod，需先卸载再装**

## 已知限制

- **v19e 起换签名线（已定）**：v14～v18 使用的自签名密钥文件在 2026-11-02 的一次磁盘事故中损毁，经穷尽取证（G 盘 1.9 TB 裸盘扫描、全盘 PKCS12 普查、仓库全历史、设备端检索）确认不可恢复。
  旧线证书：`CN=AbyssMod Archive, O=ntr.best, C=JP`，SHA-256 `774a4955…370d`（已永久失效）。
  新线 v2 证书：`CN=AbyssMod Archive v2`，SHA-256 `8fb9c845…f8b1`（v19e 起生效）。
  **影响**：v19e 与 v18 及更早版本签名不同，**无法覆盖安装**，需先卸载旧 mod 再装。
  - 服务端存档、角色、进度、氪金**不受影响**
  - 本地游戏资源（`/sdcard/Android/data/<包名>/files/`，约 7 GB）会随卸载删除；想保住就在卸载前复制到其他目录，装好后拷回（同盘复制约 1–2 分钟）
  - 客户端设置、缓存重建
  - 另一条路径：设备已 root 且装了 CorePatch 时，开启「核心破解」即可忽略签名差异覆盖安装（本仓库实测可用，7 GB 资源原地保留）
  细节与重签命令见 [`docs/SIGNING.md`](docs/SIGNING.md)。
- 早期上游翻译 CDN（`anosu/dotabyss-translation`）已停止服务（HTTP 404）；本仓使用自建 `translations/` 目录作热更源（见上「译文热更」），仓库内所有 release 均不依赖旧源。
- 第三方客户端登录线上服务存在账号风险，见顶部免责。

## 安装

1. 卸载旧版 mod（如签名不同）
2. 安装 Release 中的 APK
3. 首次启动会释放 LemonLoader 运行时与 Mods（约 178MB），耐心等待
4. 需要登录 DMM 账号才能进游戏

## 免责

- 仅供学习交流，请于 24 小时内删除并支持正版
- 使用 mod 客户端登录线上服务产生的任何账号后果自负
- 本仓库不提供游戏本体下载

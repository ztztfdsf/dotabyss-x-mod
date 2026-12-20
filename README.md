# dotabyss-x-mod

ドットアビスX for Android（Dot Abyss X / DMM GAMES）的民间简体中文整合 mod。

**非官方项目，与 EXNOA / FANZAGAMES / DMM 无任何关系。** 游戏本体请走 [DMM GAMES](https://games.dmm.com/) 正版渠道。

---

## 这是什么

对官方 APK 的整包重打包（repack）。在游戏进程内挂载 .NET 运行时，加载翻译 mod，把界面、剧情、图鉴、商店、角色档案全部换成简体中文。

游戏本身的 `libil2cpp.so` / `libunity.so` / `global-metadata.dat` 与官方包逐字节一致 —— **没有代码注入，没有数值改动，没有额外功能**，只做显示层翻译。

## 能做什么

| | |
|---|---|
| **完整简中** | 剧情正文（含 Live2D 立绘台词、Q 版气泡、场景字幕）、MasterData 全表、UI 全路径、角色名与专有名词，共十万余条 |
| **可与官方包共存** | 包名、自定义权限、provider authority 全部独立命名，官方版和汉化版能装在同一台设备上，互不干扰 |
| **动态 CG 无马赛克** | Live2D 渲染层处理 |
| **译文热更** | 译文改完推到仓库，游戏下次启动自动拉取，不用重装 APK |
| **登录态对齐** | 登录 WebView 的 UA 与官方包一致，不暴露包名 |

## 只从这一处下载

**唯一官方发布页：[Releases](https://github.com/ztztfdsf/dotabyss-x-mod/releases)**。
除这里之外的任何 APK（网盘、群文件、第三方站点、"加速版/破解版/整合版"）都不是本项目的产物。

每个 Release 都附 `sha256`。装之前对一下：

```powershell
Get-FileHash .\dotabyss-*.apk -Algorithm SHA256
```

**签名证书指纹**（`apksigner verify --print-certs` 可查）：

```
SHA-256: 8fb9c84540bd6210…（完整值见 docs/SIGNING.md）
```

指纹不一致的一律不要装 —— 那意味着有人用自己的密钥重签了包，里面装什么无法保证。

> 关于密钥历史：本项目的签名私钥曾在仓库中公开过一段时间（当时是归档公告，后来本线恢复更新）。
> 已从当前代码和历史中移除，但**已泄露的副本无法追回**。
> 因此：只认上面这一处下载页，只认上面的证书指纹。
> 如果哪天真的换了签名线，会在这里明确公告。

## 安装

- Android 7.1 及以上，**仅 arm64-v8a**（32 位设备不支持）
- 首次安装直接装 APK 即可；从旧版本升级可以覆盖安装（签名线未变）
- 首次启动会释放译文到应用私有目录，之后完全离线可用

## 译文是怎么加载的

```
APK 内置译文
   ↓ 首启由注入的加载器释放到
设备私有目录
   ↓ 启动时读取（本地优先）
游戏内生效
```

译文更新走云端：游戏启动时拉取仓库里的译文清单，比对哈希，不一致就自动下载覆盖本地。**改译文只需要推送数据文件，设备下次启动自动生效。**

拉取失败或断网时自动回退到本地已有译文，只留一条 warning，不影响游戏。

## 已知情况

- 使用第三方客户端登录线上服务存在账号风险，请自行评估
- 官方新增内容上线后需要一段时间补译，期间会显示日文原文
- 极少数美术资源自带占位假文（如 Loading Tips 背景图上的假名），不属于漏译

## 给接手维护的人

| 文档 | 内容 |
|---|---|
| [`docs/MEMORY.md`](docs/MEMORY.md) | **项目记忆总档，先看这份**：工作区、构建、翻译机制、设备操作、术语、发布 |
| [`docs/TRANSLATION-ORDER.md`](docs/TRANSLATION-ORDER.md) | **每次游戏更新后照这个顺序翻，才不会漏**：十步流程 + 漏翻七类根因 + 发布 checklist |
| [`docs/UPDATE_SOP.md`](docs/UPDATE_SOP.md) | 新版本移植：APK 手术面、interop 重生成、manifest 改名、签名 |
| [`docs/TRANSLATION.md`](docs/TRANSLATION.md) | 翻译数据的加载机制、文件布局、摘要算法、热更与排障 |
| [`docs/TRANSLATION-STATUS.md`](docs/TRANSLATION-STATUS.md) | 当前覆盖状况、已修的系统性根因、遗留项 |
| [`docs/SIGNING.md`](docs/SIGNING.md) | 签名线、证书指纹、密钥泄露后的处置 |
| [`docs/GLOSSARY.md`](docs/GLOSSARY.md) | **译名唯一权威来源**，改任何名字前先查这里 |
| [`docs/SIGNING.md`](docs/SIGNING.md) | 签名线、密钥位置与备份、重签命令 |

改翻译逻辑之前先跑 PC 端自测，全过再装机：

```bash
dotnet run --project tests/UIDumpMod.SelfTest
```

翻译数据的质量门禁（发布前必跑，四项全 0 才算翻完）：

```bash
py -3 tools/jp_lint.py lint --root trans_latest
py -3 tools/check_manifest.py --root translations
```

## 目录

```
src/UIDumpMod/            运行时 UI 兜底翻译层（.NET，Core + TextHooks + Translation/）
src/AbyssModPatcher/      对上游 mod 二进制做 IL 手术的构建期工具
tests/UIDumpMod.SelfTest/ 翻译逻辑自测（PC 端可跑）
tools/                    剧本拉取 / 解包 / 合并、译文校验、打包签名、发布上传
docs/                     机制文档、术语表、流程 SOP
translations/             译文数据（云端热更源）
```

## 致谢

翻译框架基于社区 mod 作者 **Jitsu** 的 AbyssMod / Utility 二进制；初始译文来自社区繁中镜像（`0BlueYan0/dotabyss-translation-zh_Hant`），经简繁转换与大量人工重译补全。

## License

MIT + NO CLAUDE License（MITNC-1.0）。完整条款见 [LICENSE](LICENSE)。

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](https://github.com/the-shop/mitnc/blob/main/LICENSE)

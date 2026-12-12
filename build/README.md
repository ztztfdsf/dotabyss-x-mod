# build/ — 版本手术面与构建现场

> **整个目录除本 README 外都不入 git**（见根 `.gitignore`），体积约 3.5 GB（含一次性中间产物；按下方规则清掉后回落到 1.7 GB）。
> 这里放的都是「能重建但重建很贵」的东西；纯中间产物（打包出来的 apk、下载的 bundle）用完就清。

## 目录

| 目录 | 是什么 | 体积 | 谁在用 |
|---|---|---|---|
| `dl-1190.out/` | 1.19.0 的 apktool 解码树（**带资源**解出来的完整包内容） | 773 MB | `tools/noaunpack.py`、MasterData 审计、重编译 |
| `tree-1190-mod/` | 1.19.0 的 mod 装配树（官方包 + LemonLoader 树 + 译文，未压缩状态） | 652 MB | `tools/port_v25.py` 产出、重烤包对照 |
| `interop1190/` | 从 `Il2CppProject.dll` 生成的 interop 程序集（198 个 dll） | 112 MB | `tools/audit_missing.py --interop`、`dotnet build -p:GameTree=` |
| `dex/` | 反编译出的 smali（UA 补丁点、dex 重汇编参考） | 32 MB | 二进制手术、`AuthWebViewKt` UA 正则定位 |
| `md1190/` | 1.19.0 的 MasterData 原始 `.dat`（MessagePack） | 15 MB | `tools/noaunpack.py`、`tools/audit_missing.py --masterdata` |
| `novel_src/` | catalog 全量枚举的 1537 篇剧本**日文原文** txt | 24 MB | 与 `trans_latest/novels` 对照、错位审查 |
| `catalog/` | Addressables catalog 与清单（`cat_local.bin`、`cat_names.txt` 1537 个 bundle 名、`miss_bundles.json`） | 17 MB | `tools/cat_ids.py`、`tools/dl_all.py`、`tools/dl_miss.py` |
| `audit/` | 1.19.0 增量审计报告与修复脚本（missing.tsv / report.txt / fix_*.py）；`audit/health/` 是 2026-12-12 全量体检报告 | 12 MB | 历史证据，出问题可回溯 |
| `official-1.19.1.apk` | 官方 1.19.1 原包（二进制 sha256 对比基准） | 218 MB | `tools/diff_apk.py`、`tools/port_1191.py` |
| `dl-1191.out/` | 1.19.1 的 apktool 解码树（带资源，当前版本的手术面） | 176 MB | `tools/port_1191.py` |

## 会在这里生成、用完就清的

| 产物 | 由谁生成 |
|---|---|
| `novel_bundles/` | `tools/dl_all.py`（从 CDN 拉的全部剧本 bundle） |
| `out-<ver>-zh-unsigned.apk` / `-aligned.apk` / `.idsig` | `tools/rebake_v25_zh.py` → zipalign → apksigner |

## 不在这里、也不在 git 的

| 东西 | 在哪 |
|---|---|
| 成品 APK | `release/`（同样不入 git，但**不要清** —— 是交付物） |
| 签名钥 | `keys/modkey-v2.jks`（入库）+ `keys/README.txt`（密码，不入库） |
| GitHub token | 项目根 `_gh_token.txt`（不入库，`tools/gh_commit.py` / `tools/upload_release.py` 读它） |

## 版本升级后怎么处理这一层

1. 新版本解出的树另起名字（`dl-<新版本>.out`、`tree-<新版本>-mod`），**不要覆盖旧树** —— 旧树是回溯基线。
2. 确认新树能完整跑通一遍重烤包 + 签名 + 装机验证之后，旧的可以移进 `G:\回收站\<日期>-旧手术面\`（规矩：删=转移，不直接删）。
3. `interop1190` / `md1190` 同理，带版本号另建。

# 签名（APK 签名线）

本仓库的发行版用**自签名**。

## 两条签名线

| 线 | 证书 DN | 证书 SHA-256 | 生效版本 | 状态 |
|---|---|---|---|---|
| 旧线 | `CN=AbyssMod Archive, O=ntr.best, C=JP` | `774a4955c36d823c501c7a5d8ef54a1686c9aeee2c69294d9b787dab8d8c370d` | v14 ～ v18 | **密钥文件已丢失，不可用于新版本** |
| 新线 v2 | `CN=AbyssMod Archive v2, O=ntr.best, C=JP` | `8fb9c84540bd6210c41bfe35dd6ec54f24c1588f207630bb72ef4c87c8bdf8b1` | 下一版起 | 有效（2048-bit RSA / SHA256withRSA / 2026-11-03 ～ 2056-10-26） |

旧线为什么失效：2026-11-02 一次磁盘事故把 `modkey.jks` 连同整个构建树清零。之后做了穷尽取证（G 盘 1.9 TB 裸盘按 JKS magic 与证书 DER 双路扫描、C/D/E 全盘按 PKCS12 形态普查并用密码实开、仓库 30 个提交全历史、设备端 `/data` 与原 `/sdcard` 备份、卷影副本），确认数据块已被覆盖，无法恢复。私钥无法从 APK 内的证书/签名反推（RSA-2048）。

## 新线 v2 的物料

三处各放一份，内容逐字节相同（`sha256(modkey-v2.jks) = a04efb0b791ecb0f068fbce11b2b888d4594cff87fce383f357b7afb3e5f8f26`）：

```
D:\- 酒馆\比较正常\dotabyss-mod\keys\            ← 主副本（工作区）
G:\工具等其他文件存放处\安卓mod工具\keys\   ← 副副本
D:\备份-dotabyss签名钥\                ← 异盘副本（关键，G 盘出过事故）
```

每个目录里同时有：

| 文件 | 用途 |
|---|---|
| `modkey-v2.jks` | PKCS12 keystore，别名 `abyssmod`（**私钥，不入库**） |
| `abyssmod-v2-key.pem` | 私钥（PKCS#8 **明文 PEM，无口令**），keystore 损坏时的重建源（**不入库**） |
| `abyssmod-v2-cert.pem` | 单张证书（公钥，可公开） |
| `abyssmod-v2-certchain.pem` | 证书链（公钥，可公开） |
| `*.b64.txt` | 以上四者的 base64 文本形态；私钥的那两份同样**不入库** |

口令走**环境变量 `KS_PASS`**，不写在任何文件里。

> ⚠️ **2026-12-12 变更**：`modkey-v2.jks` 与 `abyssmod-v2-key.pem` 曾经在公开仓库里跟踪过
> （当时认为本线停止维护）。现已 `git rm --cached` 移出索引、`.gitignore` 加规则、
> `keys/README.txt` 与 `mover/build.sh` 里的明文口令一并清掉。
> 但 **git 历史里仍能翻出来**，那把钥已经应视为公开 —— 下节「已经泄露过怎么办」给了三个方案的取舍。

## 已经泄露过怎么办

RSA 私钥没有撤销机制（不像证书有 CRL/OCSP）。

### 现状（2026-12-12 处理完毕）

已按 A 方案执行：`git filter-repo` 重写全部 126 个提交，私钥四个文件
（`modkey-v2.jks`、`abyssmod-v2-key.pem` 及两个 `.b64.txt`）从**整条历史**移除，
force push 覆盖远端，工作区文件保留在本地（`.gitignore` 已排除）。
证书（公钥）三件保留在 `keys/`，供用户核对指纹。

**仓库 0 fork**，所以 GitHub 上没有下游副本。

> ⚠️ 同日操作失误：备份用的 `*.bundle`（含完整旧历史与私钥）因 `git bundle create "../x"`
> 在 Git Bash 里被解析到仓库根，随 `git add -A` 误提交并推送，4 分钟后发现并再次重写历史移除。
> 现已加 `.gitignore` 规则 `*.bundle`。但它的 blob 同样只能靠 GitHub GC 清掉，
> 所以 GC 请求里一并列出。**备份文件永远不要放在仓库目录内。**

### 但 A 方案不等于安全 —— 实测证据

重写后旧提交变成 unreachable，GitHub 仍保留约 90 天。实测：

```
GET /git/blobs/03ddf7b0…（私钥 blob）        → 200, 3943 B
GET /git/blobs/81c57d9d…（误推的 bundle）     → 200, 13.5 MB
GET raw.githubusercontent.com/.../6d17e48/keys/modkey-v2.jks → 200, 2652 B
```

也就是说**知道旧 commit SHA 的人仍能下载到私钥**。彻底清掉的唯一办法是让 GitHub
对不可达对象做 GC（Support 工单）。

**已评估并决定不发**（2026-12-12）。理由见下方「威胁模型」。
请求模板保留在 `docs/GITHUB-PURGE-REQUEST.md`，哪天改主意可直接用，两个待清 blob
SHA 都已填好。

### 三个选项的取舍

| 方案 | 实际效果 | 已安装用户影响 |
|---|---|---|
| **A. 重写 git 历史**（已做） | 从**可达历史**移除；unreachable 对象需 GitHub GC；已 clone 的副本留底 | 0 |
| **B. 换签名线（v3 新钥）** | **唯一真正止损**：新包证书不同，伪造包对已升到 v3 的设备无法覆盖安装 | 大：存量用户必须卸载重装 |
| **C. 保持现状 + 减损**（当前叠加在 A 上） | 不解决伪造，成本≈0 | 0 |

### 威胁模型与最终防线（这是本节的结论）

攻击者**没有本仓库的写权限**，发不出官方 Release —— 官方渠道本身是安全的。
要中招必须是用户**从别处下载并主动安装**一个伪造包。所以防线放在"让用户能识别假包"：

1. **唯一发布页**是 README 顶部写明的 Releases 链接，别处一律不是本项目产物
2. **证书指纹** `8fb9c84540bd6210…` —— 指纹不对就是重签过的包，里面装什么无法保证
3. 每个 Release 附 **`sha256`**
4. Release 说明里写明**版本号上限**：号称比它更高的（"v27""v30"）都是假的

私钥泄露的实际危害因此被限制在「能骗到不核对指纹的人」。不再发 GC 工单，
接受这个残余风险。

### 什么情况下必须改主意

出现下面任一条，立刻按 B 方案换签名线（不再讨论）：

- 发现有人拿着旧密钥签的包在实际流传（论坛、群、网盘）
- 本项目的用户反馈「装了新版但行为不对」
- 本仓库被人拿到写权限，或出现非本人的 Release

换线的代价是存量用户要卸载重装（7 GB 资源用 `mover/` 搬，不用重下），
但那时已经不是"要不要"的问题了。

### 换线（B）的具体做法（留档）

必须配硬公告，否则旧钥对没升级的设备永久有效：

- 「vN 之后旧线永久停更」
- 「今后任何『旧签名 + 更高版本号』的包都是伪造」
- 换线时要给存量用户一份搬家说明（7 GB 资源靠 `mover/` 搬，不用重下）


## 重签命令

```powershell
# 对齐 + 签名（v1/v2/v3 全开，minSdk 25 起）
zipalign -p -f 4 <unsigned>.apk <aligned>.apk
apksigner sign \
  --ks keys/modkey-v2.jks --ks-key-alias abyssmod \
  --ks-pass env:KS_PASS --key-pass env:KS_PASS \
  --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true \
  --out dotabyss-<ver>-mod.apk <aligned>.apk

# 验收：证书指纹必须是 8fb9c84540bd6210c41bfe35dd6ec54f24c1588f207630bb72ef4c87c8bdf8b1
apksigner verify --print-certs dotabyss-<ver>-mod.apk
```

## 换线对用户的影响（必须写进 Release 说明）

APK 签名是包身份的一部分，**签名不同 = 系统拒绝覆盖安装**（`INSTALL_FAILED_UPDATE_INCOMPATIBLE`）。这与 root 无关，任何安装器都绕不过（MT 管理器的"签名校验"功能是给应用自身的自检用的，不是系统安装校验）。

所以新线首发时用户必须：

1. 卸载旧 mod（服务端存档、角色、进度、氪金全部不受影响）
2. 卸载前想保住本地资源的，先把
   `/sdcard/Android/data/jp.co.fanzagames.dotabyss_x_a.mod/files/`（约 7 GB 游戏资源）
   复制到 `/sdcard/backup/` 之类的位置；装好新包后拷回，并用 root `chown` 到新 uid、`restorecon`
3. 装新包 → 首启释放 LemonLoader（约 178 MB）→ 重新登录 DMM

## 换线的技术替代（维护者参考，非用户路径）

设备已 root（KernelSU + Zygisk Next + LSPosed IT，支持 Android 16）时，可装 **CorePatch** 模块在 `system_server` 层关闭签名校验，从而允许签名不一致的覆盖升级（省掉卸载与资源搬运）。

- CorePatch 4.7（2025-06-14）初步支持 A16；4.8 起可破解 A13+ 的 V3 签名认证；4.9（2026-04-06）修 A17 崩溃
- 启用方式：LSPosed 里勾选「系统框架」作用域 → 重启设备 → `pm install -r`
- 风险：设备 `veritymode=enforcing`、bootloader locked 的环境下 hook `system_server` 有不确定性；失败通常表现为安装仍报签名冲突（退回卸载重装），极端情况需重启或停用模块

本仓库的发版流程**不依赖**该方案（用户侧不假设 root）。

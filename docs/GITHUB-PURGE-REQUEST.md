# 给 GitHub Support 的清理请求（模板 · 当前决定不发，留档备用）

> **状态：未提交。** 2026-12-12 评估后决定不发，理由与最终防线见
> `docs/SIGNING.md`「威胁模型与最终防线」。
> 触发条件（发现伪造包在流传 / 出现非本人的 Release）见同文件「什么情况下必须改主意」。
> 真到那天，按下面的步骤发即可，占位都已填好。

**怎么发**：打开 https://support.github.com/contact → 选
「Repository / Sensitive data」→ 粘贴下面的内容（把方括号里的填上）。

**什么时候发**：重写历史并 force push 之后立刻发。GitHub 的不可达对象一般保留 ~90 天，
这段时间内知道旧 commit SHA 的人仍能下载到那份私钥（已实测确认）。

---

## 正文（英文，直接粘贴）

```
Subject: Request garbage collection of unreachable objects after secret removal

Hello,

I have removed a leaked private signing key from the full history of my public
repository using git filter-repo and force-pushed the rewritten history.

Repository: https://github.com/ztztfdsf/dotabyss-x-mod

What was exposed:
- keys/modkey-v2.jks                (PKCS12 keystore containing an Android
                                     signing private key)
- keys/abyssmod-v2-key.pem          (same key, unencrypted PKCS#8 PEM)
- the .b64.txt base64 copies of both
- dotabyss-mod-backup-20261212.bundle  (a git bundle accidentally committed in
                                     commit 264a1c89 and removed 4 minutes later;
                                     it contains the full old history including
                                     the key files above)

These files existed in the history until commit [OLD_TIP_SHA] and are no longer
reachable from any branch or tag after the rewrite. Verification:

- current main tree no longer contains them
- they are still retrievable by old commit SHAs through the REST API, e.g.
  GET /repos/.../git/blobs/03ddf7b07834757a62d8ee4402e4d100535a6ad3   -> 200  (jks)
  GET /repos/.../git/blobs/81c57d9dd55d60517a53cb5daab50269ae81b171   -> 200  (bundle)
  GET raw.githubusercontent.com/.../6d17e48/keys/modkey-v2.jks        -> 200

What I am asking for:

1. Please run garbage collection on this repository so the unreachable commits
   and blobs containing the above files are permanently deleted, and so the
   cached views (raw.githubusercontent.com, API blob endpoints) stop serving
   them.
2. Please confirm when that has been done.

Additional context:
- The repository currently has 0 forks, so there are no downstream copies on
  GitHub to notify.
- No personal user data or credentials other than this signing key were in the
  repository.
- The key was used only to sign a non-official fan translation build of an
  Android game; it is not tied to any account, service or certificate authority.

Thank you.

[YOUR NAME / HANDLE]
```

## 需要填的三处

| 占位 | 从哪拿 |
|---|---|
| `[OLD_TIP_SHA]` | force push 之前远端的最后提交。本次是 `47b669803f9dcd5edc485d2b01408c91f31ca4c0` 的前一条链顶端，用备份 bundle 查：`git log --all --format='%H %s' -- keys/modkey-v2.jks` |
| 私钥 blob SHA | 固定值 `03ddf7b07834757a62d8ee4402e4d100535a6ad3` |
| bundle blob SHA | 固定值 `81c57d9dd55d60517a53cb5daab50269ae81b171`（已被移出当前树，但仍可按 SHA 取） |
| `[YOUR NAME]` | 你的 GitHub 用户名 |

## 发完之后的动作

1. 在 `docs/SIGNING.md` 记下工单号与日期
2. 大约一周后再验一次：
   `GET /repos/.../git/blobs/03ddf7b0…` 应该变成 404
3. 如果 GitHub 回复「已处理」，顺手把 README 里「已泄露的副本无法追回」
   改成「已由 GitHub 清理，仅本地 clone 副本仍有风险」

## 如果不想发

那至少保证 README 的「只从这一处下载」+ 证书指纹那一节一直在，
并且将来真的换签名线时按 `docs/SIGNING.md` 的 B 方案写硬公告。
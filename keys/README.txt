dotabyss mod 签名钥 v2（就地说明，本文件不入库）
================================================

keystore : modkey-v2.jks   (PKCS12, 2652 B)
alias    : abyssmod
password : dotabyss        (storepass 与 keypass 相同)
dname    : CN=AbyssMod Archive v2, O=ntr.best, C=JP
validity : 10950 天 (2026-11-03 ~ 2056-10-26)
RSA 2048 / SHA256withRSA

证书 SHA-256 :
  8fb9c84540bd6210c41bfe35dd6ec54f24c1588f207630bb72ef4c87c8bdf8b1

sha256(modkey-v2.jks) :
  a04efb0b791ecb0f068fbce11b2b888d4594cff87fce383f357b7afb3e5f8f26

三处副本（逐字节相同）:
  G:\tmp\dotabyss-mod\keys\
  G:\工具等其他文件存放处\安卓mod工具\keys\
  D:\备份-dotabyss签名钥\

keystore 万一损坏，用同目录的 PEM 重建：
  openssl pkcs12 -export -inkey abyssmod-v2-key.pem -in abyssmod-v2-certchain.pem \
      -name abyssmod -out modkey-v2-rebuilt.jks -passout pass:dotabyss

禁止：把本目录任何文件提交进仓库、放进 APK、发到公开渠道。

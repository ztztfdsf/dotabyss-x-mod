// UIDumpMod —— AbyssMod 的运行时 UI 兜底翻译层
//
// 一句话：AbyssMod 翻完界面文本后，如果还剩日文，我们按「路径后缀 + 去 (Clone)」规则
// 用同一份 ui_texts 表再翻一次；仍翻不出的打 [LEAK] 日志，供 tools/leak2table.py 滚动补译。
//
// 文件分工（Translation/ 下全是纯 C#，可在 PC 上用 tests/UIDumpMod.SelfTest 自测）：
//   Core.cs                         入口：加载翻译表、挂 Harmony、定时全场景扫描
//   TextHooks.cs                    Harmony 补丁 + 处理管道（取路径 → 翻译 → 回写 → 日志）
//   Translation/UiTextTable.cs      ui_texts 表与路径匹配规则（exact / suffix / {n} 模板）
//   Translation/FragmentTranslator  color 标签拼接文本的碎片级翻译（深渊事件选项等）
//   Translation/JapaneseText.cs     「是否还含日文」判定
//   Translation/TemplatePattern.cs  {n} 占位符模板
//
// 名字由来：最初是一个「dump 漏网日文」的调试工具，后演进成翻译层，名字沿用以免改动部署路径。

using System;
using System.IO;
using MelonLoader;
using MelonLoader.Utils;
using Il2CppTMPro;
using UIDumpMod.Translation;

[assembly: MelonInfo(typeof(UIDumpMod.Core), "UIDumpMod", "1.15.0", "ztztfdsf")]
[assembly: MelonGame("EXNOA LLC.", "ドットアビスX for Android")]

namespace UIDumpMod
{
    public class Core : MelonMod
    {
        private void LogCred(string name, string value) =>
            LoggerInstance.Warning($"[CRED] {name} = {value}");

        /// <summary>全场景兜底扫描间隔（帧）。120 帧 ≈ 2 秒。</summary>
        private const int SweepIntervalFrames = 120;

        /// <summary>与 AbyssMod 共用的翻译表；加载失败时为 null（mod 仍会报 [LEAK]）。</summary>
        internal static UiTextTable Table;

        private int _frame;
        private int _sweepLog;

        public override void OnInitializeMelon()
        {
            // ---- 临时调试探针：UserData/DUMP_CREDS 存在时打印 DMM OpenAPI 凭据（用于排查登录）----
            try
            {
                var flag = Path.Combine(MelonEnvironment.UserDataDirectory, "DUMP_CREDS");
                if (File.Exists(flag))
                {
                    LogCred("AppId", Il2CppAbsf.RuntimeConfig.GetAppId());
                    LogCred("AppKey", Il2CppAbsf.RuntimeConfig.GetAppKey());
                    LogCred("ConsumerKey", Il2CppAbsf.RuntimeConfig.GetConsumerKey());
                    LogCred("ConsumerSecret", Il2CppAbsf.RuntimeConfig.GetConsumerSecret());
                    LogCred("ApiUrl", Il2CppAbsf.RuntimeConfig.GetApiUrl());
                    LogCred("SessionName", Il2CppAbsf.RuntimeConfig.GetSessionName());
                    LogCred("Environment", Il2CppAbsf.RuntimeConfig.GetEnvironment());
                    foreach (var k in new[]
                    {
                        "Dmm_AppId", "Dmm_AppIdR18", "Dmm_Android_AppId", "Dmm_Android_AppIdR18",
                        "Dmm_ConsumerKey", "Dmm_ConsumerKeyR18", "Dmm_Android_ConsumerKey", "Dmm_Android_ConsumerKeyR18",
                        "Dmm_ConsumerSecret", "Dmm_ConsumerSecretR18", "Dmm_Android_ConsumerSecret", "Dmm_Android_ConsumerSecretR18",
                        "Dmm_OauthSignaturePublicKey", "Dmm_Environment", "Dmm_DevelopmentMode",
                    })
                    {
                        try { LogCred($"CFG[{k}]", Il2CppAbsf.RuntimeConfig.Get(k) ?? "<null>"); }
                        catch (Exception ex) { LogCred($"CFG[{k}]", "<err " + ex.Message + ">"); }
                    }
                }
            }
            catch (Exception ex) { LoggerInstance.Error("cred-probe failed: " + ex.Message); }

            InitTableAndHooks();
        }

        private void InitTableAndHooks()
        {
            Table = LoadTable();
            TextHooks.Apply(new HarmonyLib.Harmony("com.ztztfdsf.uidump"), LoggerInstance);
            MosaicHooks.Apply(new HarmonyLib.Harmony("com.ztztfdsf.mosaic"), LoggerInstance);
            if (Table != null)
                LoggerInstance.Msg($"UIDumpMod table: exact={Table.ExactPathCount} suffix={Table.SuffixPathCount} patterns={Table.PatternPathCount} global={Table.GlobalCount}");
        }

        /// <summary>
        /// 有些文本不经过 set_text/OnEnable（如动画换字、预制体初始值），hook 抓不到；
        /// 每 2 秒把场景里所有 TMP 组件过一遍兜底。
        /// </summary>
        public override void OnLateUpdate()
        {
            if (++_frame % SweepIntervalFrames != 0) return;
            try
            {
                // 2026-12-12：原来只扫 TextMeshProUGUI，漏掉一切 TextMeshPro(3D)/其它 TMP_Text 子类。
                // 改成基类 TMP_Text 全收，并把「扫到但仍含假名」的临时上报出来定位漏 hook 的组件。
                int nTmp = 0, nLeg = 0, kJp = 0;
                foreach (var tmp in UnityEngine.Resources.FindObjectsOfTypeAll<Il2CppTMPro.TMP_Text>())
                {
                    if (tmp == null) continue;
                    nTmp++;
                    var before = tmp.text;
                    if (Translation.JapaneseText.NeedsTranslation(before))
                        TextHooks.DumpSeen(tmp, before);
                    TextHooks.Handle(tmp, "Sweep");
                    if (tmp.text == before && Translation.JapaneseText.NeedsTranslation(before))
                        TextHooks.DumpUnhandled(tmp);
                }
                // 2026-12-12：抽卡确认弹窗用的是 Legacy UGUI Text，之前 Sweep 只扫 TMP_Text，
                // 这类组件既不被 hook 命中也不被扫到，日志里一点痕迹都没有。
                foreach (var leg in UnityEngine.Resources.FindObjectsOfTypeAll<UnityEngine.UI.Text>())
                {
                    if (leg == null) continue;
                    nLeg++;
                    var before = leg.text;
                    if (Translation.JapaneseText.NeedsTranslation(before))
                        TextHooks.DumpSeenLegacy(leg, before);
                    TextHooks.Handle(leg, "SweepLegacy");
                    if (leg.text == before && Translation.JapaneseText.NeedsTranslation(before))
                        TextHooks.DumpUnhandledLegacy(leg);
                }
                if (nTmp + nLeg > 0 && (++_sweepLog % 30 == 1))
                    LoggerInstance.Msg($"[SWEEP] tmp={nTmp} legacy={nLeg}");
            }
            catch { }
        }

        private UiTextTable LoadTable()
        {
            var path = Path.Combine(MelonEnvironment.UserDataDirectory,
                "AbyssMod", "translations", "ui_texts", "zh_Hans.json");
            try
            {
                if (File.Exists(path)) return UiTextTable.FromJson(File.ReadAllText(path));
                LoggerInstance.Warning("ui_texts json not found: " + path);
            }
            catch (Exception e)
            {
                LoggerInstance.Warning("LoadTranslations failed: " + e.Message);
            }
            return null;
        }
    }
}

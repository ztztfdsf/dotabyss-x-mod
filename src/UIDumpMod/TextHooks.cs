using System;
using System.Collections.Generic;
using System.Text;
using System.Text.RegularExpressions;
using HarmonyLib;
using MelonLoader;
using Il2CppTMPro;
using UnityEngine;
using UnityEngine.UI;
using UIDumpMod.Translation;

namespace UIDumpMod
{
    /// <summary>
    /// Harmony 补丁 + 文本处理管道。
    ///
    /// 挂点：TMP_Text.text setter、TextMeshProUGUI.OnEnable，以及 Legacy UGUI Text 的同名两处，全部 postfix。
    /// AbyssMod 在 set_text 的 prefix 里先翻；我们在 postfix 里只处理它翻完仍含日文的文本。
    ///
    /// 日志：
    ///   [FIXED] path|原文         兜底翻译成功（前 20 条逐条打，之后每 100 条打 1 条）
    ///   [LEAK]  tag|path|原文     仍翻不出的日文（同一 tag+path+文本只报一次）→ tools/leak2table.py 的输入
    /// </summary>
    public static class TextHooks
    {
        private static readonly HashSet<string> ReportedLeaks = new HashSet<string>();
        private static int _fixedCount;

        /// <summary>重入保护：我们自己回写 .text 会再次触发 setter hook。</summary>
        private static bool _writing;

        /// <summary>
        /// 列表里的「物品名 ×N」是运行时拼的（例：【連合迎撃戦】挑戦券(期間限定) ×1），
        /// 整串查表永远 miss，但剥掉数量后物品名本身是有译文的。
        /// 所以最后一次兼底：剥尾数量 → 查表 → 查到就把数量原样接回去。
        /// </summary>
        private static readonly Regex CountSuffix =
            new Regex(@"^(?<body>.+?)(?<sep>\s*[×xX＊]\s*)(?<num>\d+)$", RegexOptions.Compiled);

        // ---------- Harmony 挂载 ----------

        public static void Apply(HarmonyLib.Harmony harmony, MelonLogger.Instance log)
        {
            int ok = 0, fail = 0;
            void Patch(string name, System.Reflection.MethodBase target, string postfix)
            {
                try { harmony.Patch(target, postfix: new HarmonyMethod(typeof(TextHooks), postfix)); ok++; }
                catch (Exception e) { fail++; log.Warning($"patch failed [{name}]: {e.Message}"); }
            }
            Patch("TMP.set_text",     AccessTools.PropertySetter(typeof(TMP_Text), "text"),     nameof(TmpSetText));
            Patch("TMPUGUI.OnEnable", AccessTools.Method(typeof(TextMeshProUGUI), "OnEnable"), nameof(TmpOnEnable));
            Patch("Legacy.set_text",  AccessTools.PropertySetter(typeof(Text), "text"),         nameof(LegacySetText));
            Patch("Legacy.OnEnable",  AccessTools.Method(typeof(Text), "OnEnable"),            nameof(LegacyOnEnable));

            // 2026-12-12 根因：TMP_Text.SetText() 系列**不经过 text 属性 setter**，
            // 直接写 m_text。只挂 setter 会漏掉所有用 SetText 下发的文本，
            // 而且漏得安静（连 [LEAK] 都不记，因为 Handle 根本没被调用）。
            // 实例：剧情解锁弹窗的「キャラクターストーリーが解放されました。/ 閲覧しますか？」
            // 表里明明有译文，游戏里却全显日文，日志也没有任何记录。
            Patch("TMP.SetText_str", AccessTools.Method(typeof(TMP_Text), "SetText", new[] { typeof(string) }),     nameof(TmpSetText));
            Patch("TMP.SetText_sb",  AccessTools.Method(typeof(TMP_Text), "SetText", new[] { typeof(StringBuilder) }), nameof(TmpSetText));
            log.Msg($"UIDumpMod patched: {ok} ok, {fail} failed");
        }

        // Harmony 按参数名注入 __instance，方法必须 public static
        public static void TmpSetText(TMP_Text __instance)       => Handle(__instance, "TMP.set_text");
        public static void TmpOnEnable(TextMeshProUGUI __instance) => Handle(__instance, "TMPUGUI.OnEnable");
        public static void LegacySetText(Text __instance)        => Handle(__instance, "Legacy.set_text");
        public static void LegacyOnEnable(Text __instance)       => Handle(__instance, "Legacy.OnEnable");

        // ---------- 处理管道 ----------

        /// <summary>取文本 → 仍含日文？→ 查表 / 碎片翻译 → 回写，失败则报 [LEAK]。永不抛异常。</summary>
        public static void Handle(Component comp, string tag)
        {
            if (_writing || comp == null) return;
            try
            {
                var tmp = comp as TMP_Text;
                var legacy = comp as Text;
                var text = tmp != null ? tmp.text : legacy?.text;
                if (ForcedTexts.TryGet(text, out var forced))
                {
                    Write(tmp, legacy, forced, PathOf(comp.transform), text);
                    return;
                }
                // 2026-12-10：查表不得被 NeedsTranslation 拦住。
                // 纯汉字日文（提供割合/装備一覧）不含假名也不含标记字时 NeedsTranslation 为假，
                // 旧逻辑直接 return，导致「表里有译文却永远不命中」——先查表，查不到再退回日文判定。
                var path = PathOf(comp.transform);
                string zh = null;
                bool ok = (Core.Table != null && Core.Table.TryTranslate(path, text, out zh))
                          || (Core.Table != null && Core.Table.TryTranslateGlobal(text, out zh));
                if (!ok && JapaneseText.NeedsTranslation(text))
                    ok = TryWithoutCountSuffix(path, text, out zh);
                if (!ok && JapaneseText.NeedsTranslation(text))
                    ok = FragmentTranslator.TryTranslate(text, out zh);
                // 模板回填/自动翻译出来的句子，框架已是中文，但占位符里可能带进游戏原始数据（日文物品名）。
                // 回写前统一做一次词级清理，避免屏幕出现「要消耗アビスジェム」这种半中半日。
                if (ok && !string.IsNullOrEmpty(zh)) zh = FragmentTranslator.CleanTokens(zh);
                if (ok) Write(tmp, legacy, zh, path, text);
                else if (JapaneseText.NeedsTranslation(text)) ReportLeak(tag, path, text);
            }
            catch { }
        }

        /// <summary>「物品名 ×N」→ 剥数量查表 → 接回数量。</summary>
        private static bool TryWithoutCountSuffix(string path, string text, out string result)
        {
            result = null;
            var m = CountSuffix.Match(text);
            if (!m.Success) return false;
            var body = m.Groups["body"].Value;
            if (string.IsNullOrEmpty(body)) return false;
            string zh = null;
            bool ok = (Core.Table != null && Core.Table.TryTranslate(path, body, out zh))
                      || (Core.Table != null && Core.Table.TryTranslateGlobal(body, out zh));
            if (!ok) return false;
            result = zh + m.Groups["sep"].Value + m.Groups["num"].Value;
            return true;
        }

        private static void Write(TMP_Text tmp, Text legacy, string zh, string path, string original)
        {
            _writing = true;
            try
            {
                if (tmp != null) tmp.text = zh;
                else if (legacy != null) legacy.text = zh;
                _fixedCount++;
                // 2026-12-12：原来只打前 20 条，弹窗类的修复全被挡在后面，排查时看不见。
                // 凡是原文/译文里出现关键残留词，或译文仍含假名，一律强制打印。
                bool trace = original.Contains("アビスジェム") || original.Contains("実行しますか")
                             || zh == null || Translation.JapaneseText.NeedsTranslation(zh)
                             || original.Contains("キャラクターストーリー");
                if (trace && !_traced.Add(path + "|" + original))
                    trace = false;
                if (trace)
                    MelonLogger.Msg("[TRACE] " + path + "|" + original.Replace("\n", "\\n") + " ==> " + (zh ?? "<null>").Replace("\n", "\\n"));
                else if (_fixedCount <= 20 || _fixedCount % 100 == 0)
                    MelonLogger.Msg("[FIXED] " + path + "|" + original.Replace("\n", "\\n"));
            }
            finally { _writing = false; }
        }

        private static readonly HashSet<string> _dumped = new HashSet<string>();
        private static readonly HashSet<string> _traced = new HashSet<string>();

        /// <summary>临时诊断：扫到但仍含假名的组件，把类型/路径/原文打出来，用于定位漏 hook 的容器。</summary>
        public static void DumpUnhandled(TMP_Text tmp)
        {
            try
            {
                var path = PathOf(tmp.transform);
                var typ = tmp.GetType().FullName;
                var key = typ + "|" + path;
                if (!_dumped.Add(key)) return;
                var t = tmp.text ?? "";
                if (t.Length > 200) t = t.Substring(0, 200) + "…";
                MelonLogger.Msg("[UNHANDLED] " + typ + "|" + path + "|" + t.Replace("\n", "\\n"));
            }
            catch { }
        }

        /// <summary>临时诊断：扫描时把所有含假名的 TMP 原文记一次（含类型与路径），用于定位容器。</summary>
        public static void DumpSeen(TMP_Text tmp, string text)
        {
            try
            {
                var path = PathOf(tmp.transform);
                var typ = tmp.GetType().FullName;
                if (!_dumped.Add("SEEN|" + typ + "|" + path)) return;
                var t = text ?? "";
                if (t.Length > 160) t = t.Substring(0, 160) + "…";
                MelonLogger.Msg("[SEEN] " + typ + "|" + path + "|" + t.Replace("\n", "\\n"));
            }
            catch { }
        }

        /// <summary>临时诊断：Legacy UGUI Text 版本。</summary>
        public static void DumpSeenLegacy(Text leg, string text)
        {
            try
            {
                var path = PathOf(leg.transform);
                if (!_dumped.Add("SEENL|" + path)) return;
                var t = text ?? "";
                if (t.Length > 160) t = t.Substring(0, 160) + "…";
                MelonLogger.Msg("[SEEN-L] " + path + "|" + t.Replace("\n", "\\n"));
            }
            catch { }
        }

        public static void DumpUnhandledLegacy(Text leg)
        {
            try
            {
                var path = PathOf(leg.transform);
                if (!_dumped.Add("UNHL|" + path)) return;
                var t = leg.text ?? "";
                if (t.Length > 160) t = t.Substring(0, 160) + "…";
                MelonLogger.Msg("[UNHANDLED-L] " + path + "|" + t.Replace("\n", "\\n"));
            }
            catch { }
        }

        private static void ReportLeak(string tag, string path, string text)
        {
            if (!ReportedLeaks.Add(tag + "|" + path + "|" + text)) return;
            var shown = text.Replace("\n", "\\n").Replace("\r", "\\r");
            if (shown.Length > 300) shown = shown.Substring(0, 300) + "…";
            MelonLogger.Msg("[LEAK] " + tag + "|" + path + "|" + shown);
        }

        /// <summary>Transform 全路径，父→子，"/" 分隔（与 AbyssMod 的 ui_texts key 同格式）。</summary>
        public static string PathOf(Transform t)
        {
            var names = new List<string>();
            for (; t != null; t = t.parent) names.Add(t.name);
            names.Reverse();
            return string.Join("/", names);
        }
    }
}

using System.Collections.Generic;

namespace UIDumpMod.Translation
{
    /// <summary>
    /// 分隔符归一化匹配（2026-11-16 好感度弹窗漏翻根因修复）。
    ///
    /// 现象：弹窗正文「キャラクターストーリーが解放されました。&lt;br&gt;閲覧しますか？」在
    /// __global__ 表里存在对应译文，但运行时 set_text 进来的是另一种分隔符形态
    /// （TMP 字面 br 标签 vs 代码拼接的真实换行），字典精确查找 miss，整条漏翻。
    ///
    /// 修法：精确 + Trim + 模板全部 miss 后，把文本的分隔符在两种形态间互换再试一轮。
    /// 互换是双向的（br→换行 与 换行→br），各自带 Trim 变体，最多 4 次字典查找。
    ///
    /// 2026-12-11 补充第三种形态：**字面 `\n`**（反斜杠 + n 两个字符，prefab 序列化或
    /// 服务器下发时未转义）。灾厄气泡「厄災が出現！\n前線基地のすぐそばです！…」实测就是这种，
    /// 表里存的是真换行，于是整条 miss。三种形态两两互通。
    /// </summary>
    public static class SepNormalize
    {
        private const string Br = "<br>";
        private const string Lf = "\n";       // 真换行
        private const string LitLf = "\\n";   // 字面反斜杠 + n

        internal static bool TryMatch(UiTextTable.PathEntry entry, string text, out string result)
        {
            result = null;
            if (entry == null || text == null) return false;

            // 先把三种分隔符形态统一成真换行，再逐一回试另外两种写法。
            // 顺序：<br> → 真换行 → 字面 \n（依次替换，任一命中即返回）。
            if (text.Contains(Br) || text.Contains(LitLf))
            {
                var t = text.Replace(LitLf, Lf).Replace(Br, Lf);
                if (TryExact(entry, t, out result)) return true;
                if (TryExact(entry, t.Replace(Lf, Br), out result)) return true;
                if (TryExact(entry, t.Replace(Lf, LitLf), out result)) return true;
            }
            if (text.Contains(Lf))
            {
                if (TryExact(entry, text.Replace(Lf, Br), out result)) return true;
                if (TryExact(entry, text.Replace(Lf, LitLf), out result)) return true;
            }
            // 全角/半角冒号：表里写 "戦力: {0}"，运行时传的是 "戦力：9999"（全角）——
            // 死键整整一批。两个方向各试一次（中文输入法习惯用全角，日文 UI 也用全角）。
            if (text.Contains(':'))
            {
                if (TryExact(entry, text.Replace(':', '：'), out result)) return true;
            }
            if (text.Contains('：'))
            {
                if (TryExact(entry, text.Replace('：', ':'), out result)) return true;
            }
            return false;
        }

        private static bool TryExact(UiTextTable.PathEntry entry, string key, out string result)
        {
            if (entry.Texts.TryGetValue(key, out result)) return true;
            if (entry.Texts.TryGetValue(key.Trim(), out result)) return true;
            result = null;
            return false;
        }
    }
}

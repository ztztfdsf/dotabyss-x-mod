using System;
using System.Collections.Generic;
using System.Text;
using System.Text.RegularExpressions;

namespace UIDumpMod.Translation
{
    /// <summary>
    /// 带占位符的翻译模板：ui_texts 里形如 "あと{0}時間{1}分" → "剩余{0}小时{1}分" 的条目。
    /// 语法与 AbyssMod 的 UiTextPattern 一致：{n} 匹配任意非空文本并原样回填到译文的同号位置。
    /// </summary>
    public sealed class TemplatePattern
    {
        private static readonly Regex Placeholder = new Regex(@"\{(\d+)\}", RegexOptions.Compiled);

        private readonly Regex _source;
        private readonly string _translated;

        /// <summary>
        /// 模板的「具体度」= 去掉占位符后剩下的字面量字数。
        ///
        /// 为什么需要：模板是「首个命中即返回」，而占位符是 (.+?)，
        /// 泛化模板会把具体模板该吃的文本连前缀一起吞掉。
        /// 实例：__global__ 里的 "{0}日{1}時間{2}分" 把
        /// "ミッション終了まで あと27日17時間26分" 整串匹配成
        /// {0}="ミッション終了まで あと27"，输出 "ミッション終了まで あと27天17小时26分"
        /// —— 前缀原模原样留在屏幕上。
        /// 修法：按具体度降序排序，字面量长的先试（见 UiTextTable.MakeEntry）。
        /// </summary>
        public int Specificity { get; }

        /// <summary>原始插入顺序，作为同具体度时的稳定排序依据。</summary>
        public int Sequence { get; }

        public TemplatePattern(string sourceTemplate, string translatedTemplate, int sequence = 0)
        {
            _source = new Regex(ToRegex(sourceTemplate), RegexOptions.Compiled | RegexOptions.CultureInvariant);
            _translated = translatedTemplate;
            Sequence = sequence;
            Specificity = sourceTemplate.Length - LiteralLength(sourceTemplate);
        }

        /// <summary>占位符（含花括号与数字）占掉的字符数。</summary>
        private static int LiteralLength(string template)
        {
            var n = 0;
            foreach (Match m in Placeholder.Matches(template)) n += m.Length;
            return n;
        }

        public static bool HasPlaceholder(string s) => Placeholder.IsMatch(s);

        /// <summary>
        /// 数值单位：模板以 {0} 打头、且 {0} 后面紧跟这些字时，{0} 的语义就是「数值」。
        ///
        /// 为什么要收紧：占位符原本是 (.+?)（任意非空文本，含日文），
        /// 遇到「あと5個」这种「日文前缀 + 数字 + 单位」的运行串，
        /// 泛化模板 {0}個 会把「あと5」整个吞进 {0}，输出「あと5个」—— 日文前缀原样留在屏幕上。
        /// 这类模板通篇是数量表达，把 {0} 收紧到数字字符类后：
        ///   正常「5個」→ 命中，输出「5个」
        ///   带前缀「あと5個」→ 匹配失败 → 不再吐半翻译，留给具体模板或原文。
        /// 代价：前缀变体（如「あと{0}個」）没写进表时会是日文原文，
        /// 但那比「半翻译」诚实，且 jp_lint / LEAK 日志能把它抓出来补。
        /// </summary>
        private static readonly string[] NumericUnits =
        {
            "日", "時間", "分", "秒", "週間", "ヶ月", "か月", "年", "回", "体", "人",
            "個", "枚", "話", "フロア", "層", "階", "円", "Lv", "pt", "Pt", "%", "％", "F", "G",
        };

        private static bool IsNumericTemplate(string template)
        {
            if (!template.StartsWith("{0}", StringComparison.Ordinal)) return false;
            var rest = template.Substring(3);
            foreach (var u in NumericUnits)
                if (rest.StartsWith(u, StringComparison.Ordinal)) return true;
            return false;
        }

        /// <summary>"{0}フロア目" → "^(?&lt;p0&gt;.+?)フロア目$"；同一占位符第二次出现用反向引用。</summary>
        private static string ToRegex(string template)
        {
            // leading-{0} + 数值单位 → 把占位符收紧到数字，避免贪婪吞日文前缀
            var numeric = IsNumericTemplate(template);
            var sb = new StringBuilder("^");
            var seen = new HashSet<string>();
            int last = 0;
            foreach (Match m in Placeholder.Matches(template))
            {
                sb.Append(Regex.Escape(template.Substring(last, m.Index - last)));
                var group = "p" + m.Groups[1].Value;
                if (seen.Add(group))
                    sb.Append(numeric ? "(?<" + group + ">[\\d,，.．]+)" : "(?<" + group + ">.+?)");
                else
                    sb.Append("\\k<" + group + ">");
                last = m.Index + m.Length;
            }
            sb.Append(Regex.Escape(template.Substring(last))).Append('$');
            return sb.ToString();
        }

        public bool TryTranslate(string text, out string result)
        {
            var m = _source.Match(text);
            if (!m.Success) { result = null; return false; }
            result = Placeholder.Replace(_translated, ph =>
            {
                var g = m.Groups["p" + ph.Groups[1].Value];
                return g.Success ? g.Value : ph.Value; // 译文里有原文没有的占位符 → 原样保留
            });
            return !string.IsNullOrEmpty(result);
        }
    }
}

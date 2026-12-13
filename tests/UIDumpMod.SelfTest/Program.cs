// UIDumpMod 翻译逻辑自测（纯 PC 端，不需要设备/游戏）
//
//   dotnet run --project tests/UIDumpMod.SelfTest                       # 只跑内置用例
//   dotnet run --project tests/UIDumpMod.SelfTest -- <ui_texts/zh_Hans.json>  # 再加真实表覆盖率统计
//
// 改了 src/UIDumpMod/Translation/ 下任何文件后先跑一遍，全部 PASS 再编 mod 装机。
// 新增碎片句式 / 修匹配规则时，把对应的真实游戏文本补进下面的用例。

using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using UIDumpMod.Translation;

int pass = 0, fail = 0;
void Check(string name, string actual, string expected)
{
    if (actual == expected) { pass++; return; }
    fail++;
    Console.WriteLine($"FAIL {name}\n     expected: {expected ?? "(no translation)"}\n     actual:   {actual ?? "(no translation)"}");
}

// ---------- 日文判定 ----------
Check("kana", JapaneseText.NeedsTranslation("スキップ").ToString(), "True");
Check("中点/长音不算日文", JapaneseText.NeedsTranslation("冲击释放・真ー").ToString(), "False");
Check("日式字形汉字", JapaneseText.NeedsTranslation("総合戦力").ToString(), "True");
Check("简中常用字不误判", JapaneseText.NeedsTranslation("会断升").ToString(), "False");

// ---------- 路径匹配规则（内置小表） ----------
var table = UiTextTable.FromJson(JsonSerializer.Serialize(new Dictionary<string, Dictionary<string, string>>
{
    ["Engine/View/Canvas/Front/Popup/Text"] = new() { ["確認"] = "确认" },
    ["Scene_NetherTop/Menu/Label"] = new() { ["深淵"] = "深渊", ["あと{0}時間{1}分"] = "剩余{0}小时{1}分" },
    ["Popup_Floor/Text"] = new() { ["{0}フロア目"] = "第{0}层", ["{0}と{0}"] = "{0}和{0}" },
    ["Wild/*/Text"] = new() { ["ワイルド"] = "通配" },
}));
string T(string path, string text) => table.TryTranslate(path, text, out var r) ? r : null;

Check("exact", T("Engine/View/Canvas/Front/Popup/Text", "確認"), "确认");
Check("exact 剥 (Clone)", T("Engine/View/Canvas/Front/Popup(Clone)/Text", "確認"), "确认");
Check("suffix（运行时路径多了场景根）", T("NetherTop/UICanvas/RootUI/Scene_NetherTop/Menu/Label", "深淵"), "深渊");
Check("suffix + (Clone)", T("Root/Scene_NetherTop(Clone)/Menu/Label", "深淵"), "深渊");
Check("尾随换行 Trim 重试", T("X/Scene_NetherTop/Menu/Label", "深淵\n"), "深渊");
Check("双占位符模板", T("X/Scene_NetherTop/Menu/Label", "あと3時間15分"), "剩余3小时15分");
Check("单占位符模板", T("Engine/View/Canvas/Popup_Floor(Clone)/Text", "101フロア目"), "第101层");
Check("单占位符模板: 带日文前缀不再吐「第あと3层」", T("Engine/View/Canvas/Popup_Floor(Clone)/Text", "あと3フロア目"), null);
Check("重复占位符必须相同", T("A/Popup_Floor/Text", "1と2"), null);
Check("重复占位符相同才命中", T("A/Popup_Floor/Text", "1と1"), "1和1");
Check("路径不匹配", T("Other/Label", "深淵"), null);
Check("通配符 key 不归 UIDumpMod", T("Wild/x/Text", "ワイルド"), null);
Check("前缀不是后缀", T("Scene_NetherTop/Menu/Label/Extra", "深淵"), null);

// ---------- leading-{0} + 数值单位：收紧占位符（2026-12-12 半翻译根因）----------
// 占位符原本是 (.+?)，会把「日文前缀 + 数字」整个吞进 {0}，
// 导致「あと5個」输成「あと5个」（前缀原样留屏）。
// 修法：模板以 {0} 打头且紧跟数值单位时，占位符收紧到 [\d,，.．]+。
var numTable = UiTextTable.FromJson(JsonSerializer.Serialize(new Dictionary<string, Dictionary<string, string>>
{
    ["__global__"] = new()
    {
        ["{0}個"] = "{0}个",
        ["{0}回"] = "{0}次",
        ["{0}時間"] = "{0}小时",
        ["{0}日{1}時間{2}分"] = "{0}天{1}小时{2}分",
        ["{0}に出撃します。"] = "向{0}出击。",   // 非数值：{0} 是地名，必须保持宽松
        ["あと{0}個"] = "剩余{0}个",
    },
}));
string N(string text) => numTable.TryTranslateGlobal(text, out var r) ? r : null;
Check("数值模板: 纯数字正常命中", N("5個"), "5个");
Check("数值模板: 日文前缀不再被吞（不吐半翻译）", N("あと5個"), "剩余5个");
Check("数值模板: 无前缀变体时宁可不译，也不吐「あと5个」", N("まだ5個"), null);
Check("数值模板: 全角数字", N("５個"), "５个");
Check("数值模板: 多占位符全收紧", N("2日03時間40分"), "2天03小时40分");
Check("数值模板: 带前缀的多占位符不误吞", N("あと2日03時間40分"), null);
Check("非数值模板保持宽松（{0}是地名）", N("深渊に出撃します。"), "向深渊出击。");

// ---------- 全局值级表（TextData 本地化层）----------
var withGlobal = UiTextTable.FromJson(JsonSerializer.Serialize(new Dictionary<string, Dictionary<string, string>>
{
    ["__global__"] = new() {
        ["ミッション"] = "任务", ["あと{0}日{1}時間"] = "剩余{0}天{1}小时", ["ショップ"] = "商店",
        ["あと{0}時間{1}分{2}秒"] = "剩余{0}小时{1}分{2}秒",
        ["あと{0}分{1}秒"] = "剩余{0}分{1}秒",
        ["あと{0}秒"] = "剩余{0}秒",
        ["エラー"] = "错误",
        ["{0}フレンドPt"] = "{0}好友Pt",
    },
    ["Some/Path"] = new() { ["ショップ"] = "路径优先商店" },
}));
string G2(string path, string text) => withGlobal.TryTranslate(path, text, out var r) ? r : null;
string GG(string text) => withGlobal.TryTranslateGlobal(text, out var r) ? r : null;
Check("全局值命中（任意路径）", GG("ミッション"), "任务");
Check("全局模板命中", GG("あと3日07時間"), "剩余3天07小时");
Check("路径命中优先于全局", G2("A/Some/Path", "ショップ"), "路径优先商店");
Check("路径 miss 落到全局?（否：全局是独立兕底层）", G2("A/Other", "ショップ"), null);
Check("全局未知文本", GG("未知の文言"), null);

// ---------- 分隔符归一化（2026-11-16 好感度弹窗根因）----------
var sepTable = UiTextTable.FromJson(JsonSerializer.Serialize(new Dictionary<string, Dictionary<string, string>>
{
    ["__global__"] = new() { ["キャラクターストーリーが解放されました。<br>閲覧しますか？"] = "角色剧情已解锁。<br>要观看吗？" },
    ["Popup_A/Text"] = new() { ["先行文本<br>后缀"] = "先行文本（br形态）" },
    ["Popup_B/Text"] = new() { ["先行文本\n后缀"] = "先行文本（换行形态）" },
}));
string S(string text) => sepTable.TryTranslateGlobal(text, out var r) ? r : null;
string SP(string path, string text) => sepTable.TryTranslate(path, text, out var r) ? r : null;
Check("归一: 表<br> 运行时真换行 → 命中", S("キャラクターストーリーが解放されました。\n閲覧しますか？"), "角色剧情已解锁。<br>要观看吗？");
Check("归一: 表<br> 运行时<br> → 精确命中", S("キャラクターストーリーが解放されました。<br>閲覧しますか？"), "角色剧情已解锁。<br>要观看吗？");
Check("归一: 表换行 运行时<br> → 命中（路径层）", SP("X/Popup_B/Text", "先行文本<br>后缀"), "先行文本（换行形态）");
Check("归一: 表<br> 运行时换行 → 命中（路径层）", SP("X/Popup_A/Text", "先行文本\n后缀"), "先行文本（br形态）");
Check("归一: 无分隔符不误命中", S("无分隔符文本"), null);

// ---------- 字面 \n 形态（2026-12-11 灾厄气泡根因）----------
// 运行时文本里带的是「反斜杠 + n」两个字符（prefab 序列化 / 服务器下发未转义），
// 表里存的是真换行：三者（<br> / 真换行 / 字面 \n）必须两两互通。
Check("归一: 表真换行 运行时字面\\n → 命中", S("キャラクターストーリーが解放されました。\\n閲覧しますか？"), "角色剧情已解锁。<br>要观看吗？");
Check("归一: 表<br> 运行时字面\\n → 命中", S("キャラクターストーリーが解放されました。\\n閲覧しますか？"), "角色剧情已解锁。<br>要观看吗？");
Check("归一: 表换行 运行时字面\\n → 命中（路径层）", SP("X/Popup_B/Text", "先行文本\\n后缀"), "先行文本（换行形态）");
Check("归一: 表<br> 运行时字面\\n → 命中（路径层）", SP("X/Popup_A/Text", "先行文本\\n后缀"), "先行文本（br形态）");
Check("归一: 真换行→字面\\n方向", S("キャラクターストーリーが解放されました。\n閲覧しますか？"), "角色剧情已解锁。<br>要观看吗？");

// ---------- 碎片级翻译（真实游戏文本） ----------
string F(string s) => FragmentTranslator.TryTranslate(s, out var r) ? r : null;
Check("碎片: 代码+HP", F("<color=#FFD700>アビスコード獲得</color>\n<color=#FF4444>HP40%減少</color>"),
      "<color=#FFD700>获得深渊代码</color>\n<color=#FF4444>HP减少40%</color>");
Check("碎片: 深渊币", F("<color=#a>アビスコイン50個獲得</color>"), "<color=#a>获得50深渊币</color>");
Check("碎片: 消耗", F("<color=#a>アビスコイン50個消費</color>"), "<color=#a>消耗50个深渊币</color>");
Check("碎片: 恩恵ゲージ长句",
      F("<color=#a>インパクトコード系統の恩恵ゲージが</color><color=#b>10上昇</color><color=#a>し、セーフコード系統の恩恵ゲージが</color><color=#b>5減少</color><color=#a>しました。</color>"),
      "<color=#a>冲击代码系恩惠槽</color><color=#b>上升10</color><color=#a>，安全代码系恩惠槽</color><color=#b>减少5</color><color=#a>。</color>");
Check("碎片: 逗号拼接", F("<color=#a>HP10%回復</color>,<color=#b>侵食+3</color>"), "<color=#a>HP恢复10%</color>，<color=#b>侵蚀+3</color>");
Check("碎片: 全角％宽度归一", F("<color=#4cf37b>HP20％回復</color>"), "<color=#4cf37b>HP恢复20%</color>");
Check("碎片: 浸食率上昇", F("<color=#ff8232>浸食率20上昇</color>"), "<color=#ff8232>侵蚀率上升20</color>");
Check("碎片: 浸食率増加", F("<color=#ff8232>浸食率40増加</color>"), "<color=#ff8232>侵蚀率上升40</color>");
Check("碎片: 浸食率減少", F("<color=#4cf37b>浸食率{0}減少</color>".Replace("{0}", "15")), "<color=#4cf37b>侵蚀率降低15</color>");
Check("碎片: 谜之钥匙获得", F("<color=#4cf37b>ナゾの鍵3個獲得</color>"), "<color=#4cf37b>获得3个谜之钥匙</color>");
Check("碎片: 谜之钥匙消耗", F("<color=#ff8232>ナゾの鍵2個消費</color>"), "<color=#ff8232>消耗2个谜之钥匙</color>");
Check("碎片: 双行复合串(深渊事件选项)", F("<color=#4cf37b>アイテム獲得</color>\n<color=#ff8232>浸食率20上昇</color>"), "<color=#4cf37b>获得道具</color>\n<color=#ff8232>侵蚀率上升20</color>");
Check("碎片: 双行复合串(全角％)", F("<color=#ff8232>アビスコイン40個消費</color>\n<color=#4cf37b>HP20％回復</color>"), "<color=#ff8232>消耗40个深渊币</color>\n<color=#4cf37b>HP恢复20%</color>");
Check("碎片: 有一段翻不出 → 整体放弃", F("<color=#a>アビスコード獲得</color><color=#b>未知の効果</color>"), null);
Check("碎片: 已是中文 → 不处理", F("获得深渊代码"), null);

// ---------- 词级回退（运行时拼串日志）----------
Check("拼串: 探索队+稀有度残留", F("探索隊C发现了ランク4のエピック 粒子枪！"), "探索队C发现了阶级4的史诗 粒子枪！");
Check("拼串: 阶级+レジェンダー", F("阶级4的レジェンダー 焰刃大剑"), "阶级4的传说 焰刃大剑");
Check("拼串: 保留 color 标签", F("<color=#a>探索隊A发现了银素材！</color>"), "<color=#a>探索队A发现了银素材！</color>");
Check("拼串: 仍有假名 → 放弃", F("探索隊がなにかをした"), null);

// ---------- 倒计时带秒 / 弹窗标题（实测 LEAK 挖出来的）----------
Check("模板: 倒计时带秒", GG("あと11時間04分56秒"), "剩余11小时04分56秒");
Check("模板: 分秒", GG("あと04分56秒"), "剩余04分56秒");
Check("模板: 纯秒", GG("あと56秒"), "剩余56秒");
Check("模板: 错误标题", GG("エラー"), "错误");
Check("模板: 数字前缀+片假名后缀（200フレンドPt）", GG("200フレンドPt"), "200好友Pt");

// ---------- 纹章名（1.19 新增；m_battle_situations 表 AbyssMod 加载不到）----------
Check("纹章: 冲击", F("对最近的1个敌人造成【10HIT / 合计600%】伤害 / 对自身施加<color=#6B8CFF>紋章：衝撃</color>【1】"),
      "对最近的1个敌人造成【10HIT / 合计600%】伤害 / 对自身施加<color=#6B8CFF>纹章：冲击</color>【1】");
Check("纹章: 热情", F("对自身施加<color=#FF5050>紋章：情熱</color>【2】"),
      "对自身施加<color=#FF5050>纹章：热情</color>【2】");
Check("纹章: 觉醒效果标签", F("提升【5%】<br><color=#D7DEF8>【覚醒効果】</color>自身攻击力提升【5%】"),
      "提升【5%】<br><color=#D7DEF8>【觉醒效果】</color>自身攻击力提升【5%】");
Check("纹章: 混合句不吐半中半日", F("纹章：衝撃を付与"), null);

// ---------- 英文残留白名单 ----------
Check("英文标题命中", ForcedTexts.TryGet("System Message", out var fz) ? fz : null, "系统消息");
Check("英文标题带空白也命中", ForcedTexts.TryGet(" System Message\n", out var fz2) ? fz2 : null, "系统消息");
Check("白名单不误伤普通英文", ForcedTexts.TryGet("Stage 3 Clear", out _).ToString(), "False");

Console.WriteLine($"\nbuilt-in: {pass} passed, {fail} failed");

// ---------- 可选：真实表覆盖率 ----------
if (args.Length > 0)
{
    var json = File.ReadAllText(args[0]);
    var real = UiTextTable.FromJson(json);
    var raw = JsonSerializer.Deserialize<Dictionary<string, Dictionary<string, string>>>(json);
    int total = 0, resolved = 0;
    foreach (var (key, texts) in raw)
    {
        if (key.Contains('*')) continue;
        // 模拟运行时路径：exact 组原样；suffix 组前面加场景根（AbyssMod 自己能精确命中的那部分也算在内）
        var path = key.StartsWith("Engine/") || key.Contains("/View/Canvas/") ? key : "SceneRoot/UICanvas/" + key;
        foreach (var (jp, zh) in texts)
        {
            if (TemplatePattern.HasPlaceholder(jp)) continue;
            total++;
            if (real.TryTranslate(path, jp, out var r) && r == zh) resolved++;
        }
    }
    Console.WriteLine($"real table: exact={real.ExactPathCount} suffix={real.SuffixPathCount} patterns={real.PatternPathCount}");
    Console.WriteLine($"real table: {resolved}/{total} plain entries resolvable by UIDumpMod " +
                      $"(其余为含 (Clone) 的完整运行时路径，由 AbyssMod 精确匹配负责)");
}

return fail == 0 ? 0 : 1;

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_lyrics_a.py — V2 冻结歌词生成（条目 1–10，2026-07-25 A 机预写）

每曲一韵到底（rhyme_check 分组内相邻/隔行命中），hook 句跨 chorus/hook 逐字一致。
段名与顺序取自 assets/baseline/lyrics-frozen/briefs/item_NN-brief.json（断言核对）。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BRIEFS = ROOT / "briefs"

# 数据：title / 氛围段（纯音乐段一句提示）/ 正文段（行列表；chorus/hook 各次出现逐字一致）
SONGS = {
1: {"title": "午夜便利店",
    "atmo": {"intro": "（雨声，便利店门铃轻响）", "outro": "（雨渐停，灯牌渐暗）"},
    "sung": {
        "verse1": ["雨点斜过旧玻璃窗", "关东煮冒着白雾烫", "收银台钟声走得很长",
                    "店里只有我和灯光", "影子陪我等下一趟"],
        "chorus1": ["午夜的便利店还亮着光", "给晚归的人留一碗热汤", "我把孤独放在货架上",
                     "等一个微笑把它买光"],
        "verse2": ["雨伞收在门边小筐", "饭团暖着手心发烫", "城市睡了路灯还忙",
                    "拉长的影子也很安详", "夜班的人都不慌不忙"],
        "chorus2": "R=chorus1",
        "bridge": ["谁说深夜没人来望", "玻璃上映着小小光", "一个人的夜也不慌", "天亮之前慢慢尝"],
        "chorus3": "R=chorus1"}},
2: {"title": "草莓味的夏天",
    "atmo": {"intro": "（海浪，海鸥，笑声渐近）", "outro": "（潮汐渐远，八音盒收尾）"},
    "sung": {
        "verse1": ["海风咸咸的夏天", "你笑着跑向海岸线", "贝壳装进玻璃瓶间",
                    "浪花打湿我们脚尖", "笑声洒满整个夏天"],
        "chorus1": ["初恋是草莓味的甜", "藏在那个蓝色夏天", "你回头看我那一瞬间",
                     "全世界都安静了一点"],
        "verse2": ["单车骑过椰子林边", "汽水冒着气泡的甜", "夕阳把影子拉好远",
                    "约定明年再来这边", "拉钩的手势都没变"],
        "chorus2": "R=chorus1",
        "bridge": ["沙堡被浪慢慢推浅", "名字写在沙滩上面", "海水冲不走这份缘", "像我们许下的愿"],
        "chorus3": "R=chorus1"}},
3: {"title": "下一站，朋友",
    "atmo": {"intro": "（校园广播，蝉鸣，行李箱轮声）", "outro": "（列车进站，渐行渐远）"},
    "sung": {
        "verse1": ["行李箱滚过楼道口", "宿舍灯熄了半栋楼", "合照里笑得多自由",
                    "学士帽抛向天空时候", "拥抱都有些颤抖"],
        "chorus1": ["再见了我的朋友", "抱一下就松开手", "此去山高水也长流",
                     "记得常联系别等候"],
        "verse2": ["食堂抢饭最凶的窗口", "图书馆占座的午后", "熄灯夜话聊到了头",
                    "都成了行囊里的温柔", "陪我往远方走"],
        "chorus2": "R=chorus1",
        "bridge": ["站台上风也有些瘦", "挥手的影渐渐变旧", "青春这趟车不停留", "好在回忆能保鲜久"],
        "chorus3": "R=chorus1"}},
4: {"title": "凌晨的灯",
    "atmo": {"intro": "（键盘敲击，空调低鸣，城市夜底噪）", "outro": "（鸟鸣，晨光渐亮）"},
    "sung": {
        "verse1": ["写字楼亮到第三更", "屏幕光照着我不吭声", "方案改到第八版才成",
                    "疲惫里还咬着牙撑", "窗外夜色越来越深"],
        "chorus1": ["给自己打气的歌声", "穿过凌晨空荡的城", "累不倒的热血还沸腾",
                     "明天继续向前冲"],
        "verse2": ["末班车开过空城的灯", "便利贴写满小小梦", "泡面加蛋的小丰盛",
                    "胃暖了心就没那么冷", "喝完最后一口汤再撑"],
        "chorus2": "R=chorus1",
        "bridge": ["谁不是边喊累边撑", "黑眼圈里藏着星星", "天亮之前再撑一程", "曙光终会照亮全城"],
        "chorus3": "R=chorus1"}},
5: {"title": "仗剑天涯",
    "atmo": {"intro": "（马蹄，风沙，远处戏台锣鼓）", "instrumental": "（戏腔独奏，锣鼓点渐强）", "outro": "（驼铃渐远，风止）"},
    "sung": {
        "verse1": ["仗剑出关山色苍", "一壶浊酒敬斜阳", "马蹄踏碎塞上霜",
                    "快意恩仇少年狂", "长歌一路向远方"],
        "chorus1": ["江湖路远任我闯", "剑气如虹破天光", "戏腔一折唱兴亡",
                     "不负人间走一场"],
        "verse2": ["客栈灯昏酒旗扬", "相逢一笑泯旧伤", "刀光剑影夜未央",
                    "恩怨随风入苍茫", "明朝各自赴四方"],
        "chorus2": "R=chorus1",
        "bridge": ["谁说侠客无泪淌", "铁骨也有柔情长", "戏台锣鼓声声响", "唱尽悲欢与豪壮"],
        "chorus3": "R=chorus1"}},
6: {"title": "烟雨念",
    "atmo": {"intro": "（细雨，水巷摇橹声）", "instrumental": "（古筝与笛子对答，雨声留白）", "outro": "（雨滴檐下，渐稀）"},
    "sung": {
        "verse1": ["烟雨湿了青石楼", "乌篷摇过小桥头", "古筝声声绕指柔",
                    "一曲相思弹到秋", "心事付与门前柳"],
        "chorus1": ["思念如水向东流", "流过二十四桥头", "笛声吹落满城柳",
                     "等不到归人的舟"],
        "verse2": ["油纸伞下旧巷口", "青苔爬上了墙头", "绣帕鸳鸯还未绣",
                    "针针都是离别愁", "夜夜挑灯到更后"],
        "chorus2": "R=chorus1",
        "bridge": ["雨停后水还是流", "流年带走几春秋", "笛声咽在黄昏后", "伊人憔悴花也瘦"],
        "chorus3": "R=chorus1"}},
7: {"title": "团圆年",
    "atmo": {"intro": "（鞭炮，锣鼓，孩童嬉闹）", "instrumental": "（唢呐独奏，锣鼓欢腾）", "outro": "（烟花满天，欢声笑语）"},
    "sung": {
        "verse1": ["红灯笼挂上屋檐角", "鞭炮声里旧岁跑", "春联写满福气到",
                    "家家户户真热闹", "灶上年味咕嘟冒"],
        "chorus1": ["团圆的年味最是好", "饺子下锅翻滚闹", "爸妈的笑纹里藏宝",
                     "一年辛苦都忘掉"],
        "verse2": ["窗花剪出喜鹊叫", "新衣试穿满屋跑", "压岁红包怀里抱",
                    "守岁守到东方晓", "糖果装满小棉袄"],
        "chorus2": "R=chorus1",
        "bridge": ["戏台锣鼓咚咚敲", "舞狮踩着高跷到", "乡愁此刻全融掉", "团圆就是传家宝"],
        "chorus3": "R=chorus1"}},
8: {"title": "黄沙乡",
    "atmo": {"intro": "（风沙呼啸，驼铃悠远）", "instrumental": "（马头琴独奏，风沙渐紧）", "outro": "（羌笛一声，散入长风）"},
    "sung": {
        "verse1": ["大漠孤烟直上苍", "风沙吹老了城墙", "驼铃摇碎明月光",
                    "一身尘霜走四方", "回望关山万里长"],
        "chorus1": ["乡愁埋进黄沙长", "雁字回时天已荒", "羌笛吹彻夜微凉",
                     "梦里归途是故乡"],
        "verse2": ["烽火台上夕照黄", "戍卒鬓角已染霜", "胡笳一声断人肠",
                    "望断天涯思故乡", "归期遥遥隔万嶂"],
        "chorus2": "R=chorus1",
        "bridge": ["百战归来甲已苍", "家信摩挲纸已黄", "边关冷月照离伤", "何处笛声唤我乡"],
        "chorus3": "R=chorus1"}},
9: {"title": "霓虹午夜",
    "atmo": {"intro": "（电流启动，合成器渐起）", "breakdown": "（引擎空转，心跳采样）", "outro": "（尾气回声，城市渐静）"},
    "sung": {
        "buildup": ["引擎低吼蓄势待轰", "霓虹倒数三二一冲", "肾上腺素往上涌", "午夜赛道由我掌控"],
        "hook1": ["午夜飙车向霓虹", "数据风暴卷长空", "赛博城市在脚下动", "速度撕裂夜的梦",
                   "尾灯划破都市霓虹", "快感在血管里翻涌"],
        "drop": ["全速冲——", "别回头——"],
        "hook2": "R=hook1"}},
10: {"title": "全场向上",
     "atmo": {"intro": "（人群欢呼渐起，鼓点逼近）", "breakdown": "（万人合唱采样，呼吸声）", "outro": "（欢呼渐远，回声绵长）"},
     "sung": {
         "buildup": ["心跳跟着鼓点渐涨", "万人呼吸汇成声浪", "灯光压暗蓄势待放", "全场倒数最后一响"],
         "hook1": ["全场一起向上狂", "音浪掀翻这广场", "汗水挥成满天光", "今晚谁也不许散场",
                    "双手举过头顶晃", "声浪一浪高过一浪"],
         "drop": ["跳起来——", "再来——"],
         "hook2": "R=hook1"}},
}


def resolve(ref, sung):
    if isinstance(ref, str) and ref.startswith("R="):
        return sung[ref[2:]]
    return ref


def main():
    for iid, data in SONGS.items():
        brief = json.loads((BRIEFS / f"item_{iid:02d}-brief.json").read_text(encoding="utf-8"))
        sung = data["sung"]
        sections, text_parts = [], []
        drop_pool = list(sung.get("drop", []))
        for sec in brief["structure"]:
            if sec in sung or sec == "drop":
                if sec == "drop":
                    lines = [drop_pool.pop(0)] if drop_pool else ["——"]
                else:
                    lines = resolve(sung[sec], sung)
                sections.append({"name": sec, "lines": lines})
                text_parts.append(f"[{sec}]\n" + "\n".join(lines))
            else:
                atmo = data["atmo"].get(sec, "（纯音乐过渡）")
                sections.append({"name": sec, "lines": [atmo]})
                text_parts.append(f"[{sec}]\n{atmo}")
        names = [s["name"] for s in sections]
        assert names == brief["structure"], f"#{iid} 段序不符: {names} != {brief['structure']}"
        doc = {"brief_id": brief["brief_id"], "title": data["title"], "language": "zh",
               "lyrics_text": "\n\n".join(text_parts), "sections": sections,
               "metrics": {"rhyme_rate": None, "repetition_rate": None, "theme_score": None},
               "self_check": {"rhyme_pass": None, "repetition_pass": None,
                              "theme_pass": None, "structure_pass": True},
               "revision_count": 0, "status": "draft"}
        out = ROOT / f"item_{iid:02d}.json"
        out.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        n_lines = sum(len(s["lines"]) for s in sections if s["name"] not in ("intro", "outro", "instrumental", "breakdown"))
        print(f"#{iid:02d} 《{data['title']}》 sections={len(sections)} 正文行={n_lines} → {out.name}")
    print("PART A DONE")


if __name__ == "__main__":
    main()

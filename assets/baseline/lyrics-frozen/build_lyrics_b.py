#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_lyrics_b.py — V2 冻结歌词生成（条目 11–20，2026-07-25 A 机预写）"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BRIEFS = ROOT / "briefs"

SONGS = {
11: {"title": "失重太空",
     "atmo": {"intro": "（舱内白噪音，无线电杂音）", "breakdown": "（心跳，呼吸，漂浮感铺底）", "outro": "（信号渐弱，融入星海）"},
     "sung": {
         "buildup": ["脱离引力慢慢升空", "心跳放慢整个时空", "舱外星河静静流动", "失重的身体没有重"],
         "hook1": ["漂浮在无尽的太空", "星辰温柔把我包容", "银河缓缓流过指缝", "失重的梦没有影踪",
                    "蓝色星球就在眼中", "安静得像一个梦"],
         "drop": ["漂浮——", "失重——"],
         "hook2": "R=hook1"}},
12: {"title": "燃跑",
     "atmo": {"intro": "（跑步机履带声，节拍渐强）", "breakdown": "（喘息，心率警报声采样）", "outro": "（履带渐停，畅快呼吸）"},
     "sung": {
         "buildup": ["跑步机数字往上跳", "心率冲破最后一秒", "鞋带系紧斗志燃烧", "今天目标全速达标"],
         "hook1": ["越跑越燃不停跳", "卡路里在尽情烧", "汗水铺路向前跑", "今天的我比昨天高",
                    "极限再被我赶超", "每一步都是骄傲"],
         "drop": ["加速——", "冲刺——"],
         "hook2": "R=hook1"}},
13: {"title": "整顿职场",
     "atmo": {"intro": "（打卡机嘀声，办公室嘈杂）", "outro": "（关机声，脚步声远去）"},
     "sung": {
         "verse1": ["早会画饼听够了年", "工位划出我的界线", "无效加班一律免谈",
                     "到点关机说声再见", "摸鱼不是工作偷懒", "零零后来把规矩翻"],
         "hook1": ["整顿职场我来带头干", "加班费先给我算满", "画饼充饥没人再看",
                    "工作生活两不相欠"],
         "verse2": ["群里消息下班免看", "周末团建恕不陪伴", "团建不如回家吃饭",
                     "老板话术全都看穿", "绩效别拿情怀来换", "新一代玩法全翻篇"],
         "hook2": "R=hook1",
         "bridge": ["不是叛逆是观念转弯", "工作只是生活一半", "边界感不是种傲慢", "清醒的人最是好汉"],
         "hook3": "R=hook1"}},
14: {"title": "老地方",
     "atmo": {"intro": "（街市喧闹，烤串滋滋声）", "outro": "（碰杯声，笑骂声渐远）"},
     "sung": {
         "verse1": ["老地方还是那路口", "烧烤摊烟火气正稠", "你一开口还是那口",
                     "笑着笑着眼眶先流", "当年翻墙逃课的猴", "如今各自江湖里走"],
         "hook1": ["兄弟情义岁月带不走", "一壶老酒解千愁", "天南地北各自漂流",
                    "碰杯还是当年那口"],
         "verse2": ["还记得翻墙的午后", "网吧连坐战几宿", "你替我背锅不松口",
                     "我帮你传纸条的手", "如今娃都会叫叔喽", "情义从来没变旧"],
         "hook2": "R=hook1",
         "bridge": ["生活赶着我们奔走", "聚一次就少一次喽", "但只要一个电话吼", "天涯海角都往回走"],
         "hook3": "R=hook1"}},
15: {"title": "凌晨三点",
     "atmo": {"intro": "（雨声，lofi 底噪，时钟滴答）", "outro": "（雨停，第一声鸟叫）"},
     "sung": {
         "verse1": ["凌晨三点钟的屋里", "手机屏幕亮了又熄", "想说的话卡在喉咙里",
                     "回忆趁机来侵袭", "主角是我也是你", "散场后只剩我自己"],
         "hook1": ["睡不着的夜数着叹息", "lofi 循环着旧回忆", "把心事叠进枕头里",
                    "天亮前让我沉溺"],
         "verse2": ["雨点敲窗像你语气", "街上霓虹渐渐退去", "孤单是深夜的专利",
                     "情绪在黑暗里决堤", "假装坚强演了太久戏", "卸了妆的自己最熟悉"],
         "hook2": "R=hook1",
         "bridge": ["明天还要继续演戏", "至少此刻真实喘息", "把脆弱写进这段旋律", "就当和世界交换秘密"],
         "hook3": "R=hook1"}},
16: {"title": "县城",
     "atmo": {"intro": "（大巴刹车，集市吆喝）", "outro": "（炊烟，犬吠，暮色）"},
     "sung": {
         "verse1": ["大巴摇过最后一道梁", "县城还是那老模样", "理发店挨着豆浆坊",
                     "棋牌室烟雾里打麻将", "妈在巷口朝我张望", "一声乳名喊破我心防"],
         "hook1": ["唱给县城我的家乡", "方言说唱也最响亮", "高铁修到了村口旁",
                    "根还在那方寸土壤"],
         "verse2": ["小学门口的炸串香", "五毛钱能买一大筐", "夏天河沟摸鱼忙",
                     "冬天煤炉红薯烫", "这些味道一直在路上", "陪我闯荡给我力量"],
         "hook2": "R=hook1",
         "bridge": ["有人说县城太小太荒", "装不下年轻的梦想", "可我所有勇气和倔犟", "都是这片土地给的粮"],
         "hook3": "R=hook1"}},
17: {"title": "霓虹夜驾",
     "atmo": {"intro": "（引擎启动，电台调频杂音）", "outro": "（海浪，引擎熄火）"},
     "sung": {
         "verse1": ["霓虹擦亮午夜的风", "车窗灌满海岸的空", "电台播着八零年代梦",
                     "一路驶入灯海中", "仪表微光轻轻跳动"],
         "chorus1": ["夜驾东京霓虹梦中", "合成器浪潮轻轻送", "烦恼抛在后视镜中",
                      "今夜只属于晚风"],
         "verse2": ["便利店灯闪过瞳孔", "高架桥下回声重重", "时速八十迈的从容",
                     "城市脉搏与我同", "月光洒在车顶蓬"],
         "chorus2": "R=chorus1",
         "bridge": ["偶尔停靠海湾之中", "看灯塔摇晃着朦胧", "老磁带倒回那阵风", "吹来八零年的梦"],
         "chorus3": "R=chorus1"}},
18: {"title": "慵懒午后",
     "atmo": {"intro": "（风铃，咖啡机蒸汽声）", "outro": "（杯碟轻碰，慵懒尾音）"},
     "sung": {
         "verse1": ["周末午后阳光正柔", "推门风铃响在身后", "咖啡豆磨着慢节奏",
                     "奶泡画出小熊的头", "时光在这里变浓稠"],
         "chorus1": ["慵懒午后什么都不愁", "funk 贝斯轻轻在走", "时光泡在咖啡里柔",
                      "这样的周末最自由"],
         "verse2": ["窗外行人慢慢的走", "猫蜷窗台眯着眸", "书看两页扔到脑后",
                     "发呆也算正经事由", "糖分补充够了没有"],
         "chorus2": "R=chorus1",
         "bridge": ["拉花师手腕轻轻抖", "爵士唱片转着旧", "第三杯续到黄昏后", "慵懒是种高级享受"],
         "chorus3": "R=chorus1"}},
19: {"title": "老舞厅",
     "atmo": {"intro": "（卡带倒带声，灯球电流嗡鸣）", "outro": "（舞曲渐弱，余音绕梁）"},
     "sung": {
         "verse1": ["老舞厅的旋转灯球", "转着我们牵过的手", "合成器放着老前奏",
                     "你已不在舞池左右", "回忆跟着节拍颤抖"],
         "chorus1": ["迪斯科转着旧伤口", "霓虹碎成泪在流", "最后一支舞没能够",
                      "剩我与回忆喝闷酒"],
         "verse2": ["卡带倒到那一年的秋", "你穿喇叭裤牵我手", "舞步踩着复古节奏",
                     "如今只剩空荡的楼", "回音在舞池里游走"],
         "chorus2": "R=chorus1",
         "bridge": ["灯球转过几个秋", "伤痕酿成怀旧的酒", "下一曲响起的时候", "我学会一个人走"],
         "chorus3": "R=chorus1"}},
20: {"title": "沿海公路",
     "atmo": {"intro": "（海浪，海鸥，引擎轻快的轰鸣）", "outro": "（潮声，晚霞里的欢笑）"},
     "sung": {
         "verse1": ["敞篷车追着海的光", "公路铺向蔚蓝远方", "咸咸的风灌满车窗",
                     "假期正式开始启航", "心情跟着海鸥飞翔"],
         "chorus1": ["沿海公路一路向光", "浪花伴奏着轻轻唱", "烦恼全都丢在后方",
                      "自由是最美的行装"],
         "verse2": ["椰子树影摇晃路旁", "海鸥追着车尾翱翔", "冰汽水杯壁冒着光",
                     "音响开到最大声浪", "快乐就是这么敞亮"],
         "chorus2": "R=chorus1",
         "bridge": ["夕阳把海染成蜜糖", "停下车拍一张收藏", "此刻烦恼全部清仓", "明天继续向着光"],
         "chorus3": "R=chorus1"}},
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
    print("PART B DONE")


if __name__ == "__main__":
    main()

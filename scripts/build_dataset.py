#!/usr/bin/env python3
"""
Build the structured, normalized VirtuaReal 134-member dataset from:
1. vrp.moe (134 members, structured Chinese profiles, dates, bios, links)
2. Virtual YouTuber Wiki / Fandom (116 pages: infobox, Appearance, Personality)
3. vrp.live official API (87 members: slogans, badge colors, achievements)
4. Moegirlpedia & official standing art verification (supplemental Chinese appearance & metadata)
"""

import csv
import html
import json
import os
import re
from datetime import datetime, timezone

SCRATCH = "/home/antigravity/scratch"
OUT_DIR = "/home/antigravity/virtuareal_benchmark/data"
os.makedirs(OUT_DIR, exist_ok=True)

with open(f"{SCRATCH}/vrp_moe_all.json", encoding="utf-8") as f:
    VRP_MOE = json.load(f)
with open(f"{SCRATCH}/fandom_roster.json", encoding="utf-8") as f:
    FANDOM_ROSTER = json.load(f)
with open(f"{SCRATCH}/fandom_pages_all.json", encoding="utf-8") as f:
    FANDOM_PAGES = json.load(f)
with open(f"{SCRATCH}/vrp_api_list.json", encoding="utf-8") as f:
    VRP_LIVE_LIST = json.load(f).get("content", [])
with open(f"{SCRATCH}/vrp_refs_extra.json", encoding="utf-8") as f:
    VRP_LIVE_EXTRA = json.load(f)

# Verified supplemental metadata & Chinese appearance from Moegirlpedia + official standing art inspection
SUPPLEMENTAL = {
    "sakura-haruka": {
        "gender": "女",
        "hair_color": "棕色",
        "eye_color": "棕色",
        "oshi_mark": "🌸",
        "visual_tags": ["棕发", "棕瞳", "樱花装饰", "白色球形耳环(糖果)", "大福发饰"],
        "appearance_zh": "棕发棕瞳美少女，服装上有大量樱花主题装饰；耳垂戴白色球形糖果耳环，发间戴大福造型白色球饰。中之人公开为B站主持人软软冰。",
        "real_person_note": "中之人公开：软软冰",
    },
    "nanako": {
        "gender": "女",
        "hair_color": "白色",
        "eye_color": "灰色",
        "fan_name": "菜包z",
        "age_setting": "1800岁",
        "visual_tags": ["白发", "灰瞳", "萝莉", "双丸子头", "超长袖", "小灯笼"],
        "appearance_zh": "白发灰瞳的双丸子头萝莉形象，身穿带有宽大超长袖的服饰，手持能散发温暖治愈光芒的小灯笼。中之人公开为著名演员蔡明。",
        "real_person_note": "中之人公开：蔡明",
    },
    "ureme": {
        "gender": "女",
        "hair_color": "金色",
        "eye_color": "金色",
        "species_or_identity": "羊 / 人类情感的具象化",
        "visual_tags": ["金发", "金瞳", "双马尾", "呆毛", "羊角/羊耳"],
        "appearance_zh": "金发金瞳的双马尾少女，带有呆毛与小羊元素。中之人公开为配音演员幽舞越山。",
        "real_person_note": "中之人公开：幽舞越山",
    },
    "kingsk": {
        "gender": "男",
        "hair_color": "绿色",
        "eye_color": "异色瞳（左蓝右红）",
        "species_or_identity": "狼兽人",
        "origin": "兽人世界鹅鹅国",
        "fan_name": "盟友",
        "visual_tags": ["绿发", "异色瞳", "粉色毛皮", "狼兽人", "眼镜"],
        "appearance_zh": "少见的狼兽人形象，粉色毛皮、绿色头发、左蓝右红异色双瞳，左胸上衣口袋挂着一副眼镜。全名红狼KING科斯塔。",
    },
    "mama-mara": {
        "gender": "女",
        "hair_color": "白色",
        "eye_color": "红色",
        "species_or_identity": "外星未知生物",
        "visual_tags": ["银白长直发", "红瞳", "兽耳", "黑白紧身短裙", "黑色领带", "高帮绑带靴"],
        "appearance_zh": "银白色长直发与红色瞳孔，头戴猫/臭鼬兽耳装饰，身穿黑白配色露肩紧身短裙配黑色领带、半截黑手套与黑色高帮绑带靴。",
    },
    "suzukaze-suzuka": {
        "gender": "女",
        "hair_color": "浅金粉色（挑染紫红）",
        "eye_color": "异色瞳（左红右蓝）",
        "age_setting": "200+",
        "species_or_identity": "天使（被囚禁在高塔里）",
        "visual_tags": ["浅金粉发", "异色瞳", "恶魔小翅膀", "红白配色裙装"],
        "appearance_zh": "浅金粉色长发带紫红挑染，左红右蓝异色瞳，背后有一对暗紫色小翅膀，身穿白红配色中式风短外套与红色百褶裙。",
    },
    "sumire-hina": {
        "gender": "女",
        "hair_color": "白金香草色",
        "eye_color": "异色瞳（左金右红）",
        "species_or_identity": "狐娘",
        "age_setting": "234岁",
        "illustrator": "Paryi",
        "fan_name": "菫察",
        "visual_tags": ["白发", "异色瞳", "狐耳", "双马尾", "毛茸茸狐狸尾巴", "环形辫"],
        "appearance_zh": "白金香草色头发的狐娘少女，双马尾与王冠编发造型，左金右红异色瞳，配有狐耳和一条粗长毛茸茸的狐狸尾巴。",
    },
    "prime-star": {
        "gender": "女",
        "hair_color": "青灰色",
        "eye_color": "浅蓝绿色",
        "species_or_identity": "隐世世界未完成的NPC人型",
        "visual_tags": ["青灰发", "蓝绿瞳", "红色金纹连帽斗篷", "浅色兽尾", "白金长靴"],
        "appearance_zh": "青灰色中长发配浅蓝绿色瞳孔，身穿饰有华丽金色花纹的红色连帽斗篷与白色短裙，身后有浅米色兽尾，脚穿白金配色长筒靴。",
    },
    "lynn": {
        "gender": "女",
        "hair_color": "黑色",
        "eye_color": "紫色",
        "age_setting": "15岁",
        "fan_name": "背后0 / 00兔 / 玲食兔",
        "visual_tags": ["黑发", "紫瞳", "女高中生", "双胞胎妹妹", "凶凶的兔子宠物"],
        "appearance_zh": "黑发紫瞳的女高中生，超V学园学号00，是林伊的双胞胎妹妹，常随身带着一只看起来很凶的兔子宠物。后更名为花玲Karin以个人势活动。",
    },
    "eli": {
        "gender": "女",
        "hair_color": "黑色",
        "eye_color": "黑色",
        "age_setting": "15岁",
        "fan_name": "喜伊粉",
        "visual_tags": ["黑长直", "黑瞳", "女高中生", "双胞胎姐姐", "粉色兔子宠物"],
        "appearance_zh": "黑发黑瞳的长直发女高中生，超V学园学号01，是林玲的双胞胎姐姐，养有一只名为“冰冰”的粉色雄性兔子宠物。",
    },
    "muse": {
        "gender": "女",
        "hair_color": "黑色",
        "eye_color": "蓝色",
        "age_setting": "14岁",
        "fan_name": "糕点师",
        "visual_tags": ["黑发", "蓝瞳", "娇小体型", "班长", "制服"],
        "appearance_zh": "黑发蓝瞳的娇小少女形象（身高152cm），超V学园ClassV班长。后更名为Jo可栗_Chocolate以个人势活动。",
    },
    "seven": {
        "gender": "女",
        "hair_color": "白色",
        "eye_color": "浅灰色",
        "age_setting": "16岁",
        "visual_tags": ["白发", "浅灰瞳", "中性帅气造型", "伪郎风"],
        "appearance_zh": "白发浅灰瞳、较为中性的帅气校园造型，常被误认为是男孩子。超V学园成员。",
    },
    "rin-miyazono": {
        "gender": "女",
        "hair_color": "蓝色",
        "eye_color": "灰色",
        "age_setting": "12岁",
        "fan_name": "冰淇凛",
        "visual_tags": ["蓝发", "灰瞳", "发夹", "灯笼裤"],
        "appearance_zh": "蓝发灰瞳的少女形象，带有发夹装饰，常穿灯笼裤风格服装。曾用名H酱，原科隆萨斯学院成员，经《登乐V计划》加入VirtuaReal Link。",
    },
    "ruruna": {
        "gender": "女",
        "hair_color": "深棕色",
        "eye_color": "棕色",
        "visual_tags": ["深棕长直发", "棕瞳", "发箍", "白色泡泡袖上衣", "深棕半透明纱裙", "斜挎包"],
        "appearance_zh": "深棕色长直发配黑色发箍、棕色瞳孔，身穿白色泡泡袖上衣与半透明深棕色中长纱裙，肩背红棕色斜挎包。JRM Project成员之一。",
    },
    "mori": {
        "gender": "女",
        "hair_color": "翠绿色",
        "eye_color": "绿色",
        "visual_tags": ["翠绿短发", "绿瞳", "黑青渐变中式旗袍", "黑色长手套", "传统油纸伞"],
        "appearance_zh": "翠绿色短发与绿色瞳孔，身穿黑青渐变花卉图案高开叉中式旗袍与黑色长手套，手持绘有青绿花纹的传统油纸伞。JRM Project成员之一。",
    },
    "jinxy": {
        "gender": "女",
        "hair_color": "深紫色",
        "eye_color": "红色",
        "species_or_identity": "女机械人",
        "visual_tags": ["深紫长发", "红瞳", "红毛领机能外套", "黑色紧身裙", "机甲战靴", "武士刀"],
        "appearance_zh": "深紫/靛紫色长发配红色瞳孔，身穿红色毛领短款机能风外套与黑色紧身裙，单侧渔网袜、双腿穿黑红配色机甲战靴，手持长刀。JRM Project成员之一。",
    },
    "syo": {
        "gender": "女",
        "hair_color": "黑色",
        "eye_color": "红棕色",
        "visual_tags": ["黑长直", "蓝色发卡", "白衬衫", "黑色吊带百褶裙", "怀抱书本"],
        "appearance_zh": "黑色长直发（发尾微卷）配蓝色发卡、红棕色瞳孔，身穿白色衬衫外搭黑色吊带百褶连衣裙与黑色领结，怀抱书本、穿白色过膝袜。小名“鱼片娘”。",
    },
    "noi": {
        "gender": "女",
        "hair_color": "金色",
        "eye_color": "紫色",
        "age_setting": "19岁",
        "illustrator": "林檎果仔",
        "fan_name": "糯米团",
        "oshi_mark": "🍡🍻🎺",
        "visual_tags": ["金发", "紫瞳", "机娘/改造人", "酒吧老板娘"],
        "appearance_zh": "金发紫瞳的酒吧老板娘形象，带有改造人/机娘设定元素，形象设计为林檎果仔。",
    },
    "pax": {
        "gender": "女",
        "hair_color": "银白色",
        "eye_color": "紫色",
        "illustrator": "ほーじろ",
        "fan_name": "小狗勾",
        "visual_tags": ["白发妹妹头", "紫瞳", "长耳兔兜帽风衣", "手套", "长短靴", "绝对领域"],
        "appearance_zh": "白发妹妹头、紫色瞳孔的人造人少女，身穿带有长耳兔耳朵造型兜帽的轻便风衣，配手套与不对称长短靴。",
    },
    "keke": {
        "gender": "男",
        "hair_color": "红色",
        "eye_color": "异色瞳（左绿右黄）",
        "fan_name": "K探员",
        "species_or_identity": "沙漠王国小王子",
        "visual_tags": ["红发", "异色瞳（左绿右黄）", "沙漠王国王子", "冒险家"],
        "appearance_zh": "红发、左绿右黄异色瞳的沙漠王国小王子与冒险家造型。",
    },
    "inochi": {
        "gender": "男",
        "hair_color": "灰白色（挑染黑色）",
        "eye_color": "浅紫灰色",
        "species_or_identity": "CF21号行星外星人",
        "visual_tags": ["灰白短发黑挑染", "浅紫灰瞳", "X形发卡", "黑色铆钉项圈", "黑绿头戴耳机", "荧光绿条纹外套"],
        "appearance_zh": "灰白短发内侧及发梢挑染黑色，浅紫灰色瞳孔，刘海佩戴X形发卡，颈戴黑色铆钉项圈与黑绿配色头戴式耳机，穿黑色带荧光绿条纹外套。",
    },
    "harei": {
        "gender": "女",
        "hair_color": "黑色",
        "eye_color": "渐变瞳（上蓝下粉）",
        "illustrator": "雪泽",
        "fan_name": "小礼猫",
        "species_or_identity": "飞鼠族除灵师",
        "visual_tags": ["黑短发", "蓝粉渐变瞳", "飞鼠兽耳与尾巴", "心形呆毛", "礼帽", "美人痣", "手套"],
        "appearance_zh": "黑色短发、上蓝下粉渐变瞳孔的飞鼠娘少女，有心形呆毛、飞鼠兽耳与尾巴、眼下美人痣，佩戴礼帽、领结、耳坠与手套，手持以吸尘器炼成的除灵法器“小花”。",
    },
    "melody": {
        "gender": "女",
        "hair_color": "粉色",
        "eye_color": "蓝色（星形瞳孔）",
        "illustrator": "雪泽",
        "fan_name": "音悦生",
        "species_or_identity": "朱鹮",
        "visual_tags": ["粉长发", "蓝色星形瞳孔", "朱鹮国风礼裙", "毛绒披肩", "折扇", "过膝袜"],
        "appearance_zh": "粉色长发配红白结发饰、蓝色星形瞳孔，身穿红白渐变国风开叉改良旗袍长裙与毛绒披肩，手执折扇，造型融入朱鹮羽翼与流苏元素，身边伴有名为露露的黑猫守护灵。",
    },
    "hazel": {
        "gender": "女",
        "hair_color": "灰色（绿色挑染）",
        "eye_color": "灰色",
        "fan_name": "绿冻",
        "oshi_mark": "🩶",
        "age_setting": "永远的16岁",
        "visual_tags": ["灰短发绿挑染", "灰瞳", "校园制服", "格子百褶裙", "红色风纪委员袖章", "文件夹"],
        "appearance_zh": "灰色短发带绿色挑染单侧螺旋卷发、灰色瞳孔，身穿白衬衫、灰色针织背心与蓝灰格子百褶裙校园制服，左臂佩戴红色风纪委员袖章，手抱文件夹。",
    },
    "liko": {
        "gender": "女",
        "hair_color": "棕黑色",
        "eye_color": "橙黄色",
        "visual_tags": ["棕黑长发", "橙黄瞳", "橙黑立耳兽耳", "白黑橙冲锋衣外套", "黑色短裤", "橙色猫包", "马丁靴"],
        "appearance_zh": "棕黑色长发配头顶一对橙黑配色立耳兽耳、橙黄色瞳孔，身穿白黑橙配色休闲冲锋衣外套与黑色短裤，斜挎橙色猫咪造型小包，脚穿黑色高帮马丁靴。",
    },
    "kloa": {
        "gender": "女",
        "hair_color": "粉色",
        "eye_color": "金色",
        "age_setting": "35亿零16岁",
        "fan_name": "雅团子",
        "species_or_identity": "天使与恶魔混血（创世神盖亚遗落的草稿）",
        "visual_tags": ["粉长发", "金瞳", "黑色光环", "黑色头纱", "恶魔小翅膀", "细长恶魔尾", "白色短裙"],
        "appearance_zh": "粉色长发与金色瞳孔，头顶悬浮黑色光环并戴黑色头纱，背后长有一对小型恶魔翅膀与细长黑色恶魔尾巴，身穿白色修身短裙与白色分离袖套。",
    },
    "izayoi": {
        "gender": "女",
        "hair_color": "米绿色",
        "eye_color": "金色",
        "fan_name": "照夜萤",
        "species_or_identity": "白化小浣熊",
        "visual_tags": ["米绿短发侧单马尾", "金瞳", "白化小浣熊圆耳", "巨大条纹浣熊尾", "墨绿女仆围裙装", "腰间短刀"],
        "appearance_zh": "米绿色短发带侧单马尾、金色瞳孔，头顶有一对白化小浣熊圆耳、身后有巨大米绿条纹毛茸茸浣熊尾巴，身穿墨绿与白色配色女仆围裙装，腰间挂有红色蝴蝶结与短刀配饰。",
    },
    "viridis": {
        "gender": "女",
        "hair_color": "浅绿色",
        "eye_color": "红色",
        "fan_name": "枼绿素",
        "live2d_modeler": "天雨Rainfall",
        "species_or_identity": "人类（Homo sapiens）",
        "visual_tags": ["浅绿短发", "红瞳", "煎蛋棕色贝雷帽", "向日葵发饰", "浅绿格子马甲", "黄鼠狼领带", "园艺手套", "藤编植物篮"],
        "appearance_zh": "浅绿色短发配红色瞳孔，头戴饰有煎蛋造型与向日葵的棕色贝雷帽，身穿浅绿色格子马甲、白衬衫与黄色动物造型领带、棕色短裤，戴园艺手套并手挎装满植物与果蔬的藤编篮。",
    },
    "sumire": {
        "gender": "女",
        "hair_color": "浅紫色",
        "eye_color": "蓝色",
        "illustrator": "啵叽飘叽",
        "live2d_modeler": "天雨Rainfall",
        "fan_name": "小粉螈",
        "oshi_mark": "😁",
        "species_or_identity": "老书屋的藤蔓",
        "visual_tags": ["浅紫长卷发", "蓝瞳", "紫色花朵发饰", "暗紫黑古典连衣裙", "紫色植物藤蔓尾巴", "腿部藤蔓"],
        "appearance_zh": "浅紫色长卷发佩戴紫色花朵发饰、蓝色瞳孔，身穿暗紫黑色古典连衣短裙与蕾丝袖套，身后延伸出一根会动的紫色植物藤蔓尾巴，左腿缠绕黑色藤蔓装饰。",
    },
    "bekki": {
        "gender": "女",
        "hair_color": "蓝色",
        "eye_color": "蓝色",
        "fan_name": "恬豆包",
        "age_setting": "18岁",
        "visual_tags": ["蓝短发", "蓝瞳", "呆毛", "棒棒糖刘海", "四禧丸子团服"],
        "appearance_zh": "蓝发蓝瞳的短发元气少女，头顶带有呆毛与特色卷曲刘海（棒棒糖刘海），四禧丸子料理担当与禧运楼小老板娘，代表麻将“发财”元素。",
    },
    "lian": {
        "gender": "女",
        "hair_color": "银白色",
        "eye_color": "红色",
        "fan_name": "向心梨",
        "age_setting": "18岁",
        "visual_tags": ["银白长直发", "红瞳", "腿环", "四禧丸子团服", "折扇配饰"],
        "appearance_zh": "银白色长直发配红色瞳孔的高挑御姐美少女，四禧丸子舞蹈与门面担当，拜年纪麻将团服带有扇子配饰与“红中”腰间挂饰。",
    },
    "queenie": {
        "gender": "女",
        "hair_color": "金棕色",
        "eye_color": "蓝绿色",
        "fan_name": "小满 / 沐霂粉丝",
        "visual_tags": ["金棕高马尾", "蓝绿瞳", "红白国风舞台团服", "红色飘带", "白色过膝袜"],
        "appearance_zh": "金棕色高马尾与蓝绿色瞳孔的活力少女，身穿红白配色国风舞台团服短裙与白色过膝袜，四禧丸子队长。",
    },
    "yoyi": {
        "gender": "女",
        "hair_color": "黄色（一束青色挑染）",
        "eye_color": "黄色",
        "fan_name": "酥酥又",
        "age_setting": "18岁",
        "visual_tags": ["黄发青挑染", "黄瞳", "双马尾", "长短袜", "腿环", "四禧丸子团服"],
        "appearance_zh": "黄色双马尾带一束青色/蓝色挑染、黄色瞳孔，穿不对称长短袜与腿环，四禧丸子主唱（vocal担当）兼禧运楼舞台总管，拜年纪麻将团服带有“一筒”图案。",
    },
    "milky-green": {
        "gender": "女",
        "hair_color": "灰白色（带挑染）",
        "eye_color": "绿瞳（右眼偏黄异色瞳）",
        "age_setting": "19岁",
        "fan_name": "奶糖花",
        "visual_tags": ["灰发挑染", "绿黄异色瞳", "双马尾", "心形呆毛", "长短袜", "花店女仆/少女风"],
        "appearance_zh": "灰白色双马尾带挑染、绿瞳（右眼偏黄异色瞳），头顶有心形呆毛，穿不对称长短袜。在Laplace花店打工的19岁少女，店长是一只名为“坚果”的布偶猫。",
    },
    "andou-inari": {
        "gender": "女",
    },
    "joi": {
        "bio_zh": "“额啊……总之就是也没什么特别的。”用一句话形容自己的轴伊小声说道。看起来总是面无表情甚至让人误认为有点冷漠的轴伊，其实从心底里想要和每个人都能好好相处，为了实现这个简单的小愿望正在挑战最不适合自己的直播工作。这么说来，这个不善言辞、总是小声说话的可爱少女，多少也带着一些青春期的叛逆。逐渐学会更加敞开心扉的轴伊，期待在虚拟的世界里和真实的你相遇。",
        "fan_name": "轴芯",
    },
}

# Clean wiki markup helper
def clean_wiki(text):
    if not text:
        return ""
    s = html.unescape(text)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S | re.I)
    s = re.sub(r"<ref[^>]*/\s*>", "", s, flags=re.I)
    s = re.sub(r"<s>.*?</s>", "", s, flags=re.S | re.I)
    # {{Height|cm=160}} -> 160cm
    s = re.sub(r"\{\{Height\|(?:cm=)?([^}|]+)(?:\|[^}]*)?\}\}", lambda m: m.group(1).strip() + "cm", s, flags=re.I)
    # {{ruby|a|b}} or {{Ruby|a|b}} -> a
    s = re.sub(r"\{\{[Rr]uby\|([^|}]+)\|[^}]*\}\}", r"\1", s)
    # {{color|...|text}} -> text
    s = re.sub(r"\{\{[Cc]olor\|[^|}]+\|([^}]+)\}\}", r"\1", s)
    # Remove remaining templates conservatively
    for _ in range(3):
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    # External links [url label] -> label
    s = re.sub(r"\[https?://[^\s\]]+\s+([^\]]+)\]", r"\1", s)
    s = re.sub(r"\[https?://[^\s\]]+\]", "", s)
    # Internal links [[page|label]] -> label, [[page]] -> page
    s = re.sub(r"\[\[(?:File|Image):[^\]]+\]\]", "", s, flags=re.I)
    s = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    # Bold/italic quotes
    s = re.sub(r"'{2,}", "", s)
    # HTML br -> ;
    s = re.sub(r"<br\s*/?>", " / ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()

def parse_fandom_character_infobox(wt):
    if not wt:
        return {}
    idx = -1
    for pat in ["{{Character", "{{character", "{{Infobox"]:
        pos = wt.find(pat)
        if pos >= 0:
            idx = pos
            break
    if idx < 0:
        return {}
    depth = 0
    end = len(wt)
    i = idx
    while i < len(wt) - 1:
        if wt[i:i+2] == "{{":
            depth += 1
            i += 2
        elif wt[i:i+2] == "}}":
            depth -= 1
            i += 2
            if depth == 0:
                end = i - 2
                break
        else:
            i += 1
    block = wt[idx:end]
    # Split top-level |key = value pairs
    fields = {}
    cur_k = None
    cur_v = []
    # Walk line by line (safe for standard Fandom infoboxes)
    for line in block.splitlines()[1:]:
        m = re.match(r"^\s*\|\s*([a-zA-Z0-9_ -]+?)\s*=\s*(.*)$", line)
        if m:
            if cur_k:
                fields[cur_k] = "\n".join(cur_v).strip()
            cur_k = m.group(1).strip().lower()
            cur_v = [m.group(2)]
        else:
            if cur_k:
                cur_v.append(line)
    if cur_k:
        fields[cur_k] = "\n".join(cur_v).strip()
    return fields

def extract_fandom_section(wt, heading):
    if not wt:
        return ""
    m = re.search(rf"==\s*{re.escape(heading)}\s*==\s*(.*?)(?:\n==[^=]|$)", wt, re.S | re.I)
    if not m:
        return ""
    body = m.group(1).strip()
    if body.startswith("=="):
        return ""
    # Stop at sub-gallery or costume gallery tags
    body = re.sub(r"<gallery>.*?</gallery>", "", body, flags=re.S | re.I)
    # Remove subheadings like === Default === -> keep text concisely
    body = re.sub(r"={3,}\s*([^=]+?)\s*={3,}", r"[\1] ", body)
    return clean_wiki(body)

def infer_hair_eye_from_en(app_en):
    """Extract canonical Chinese hair & eye color tags from English Appearance text."""
    if not app_en:
        return None, None
    s = app_en.lower()
    lead = s[:750]

    color_map = [
        ("silvery", "银白色"), ("silver", "银白色"), ("white", "白色"), ("platinum", "铂金色"),
        ("black", "黑色"), ("dark blue", "深蓝色"), ("navy", "深蓝色"),
        ("blue-green", "蓝绿色"), ("light blue", "浅蓝色"), ("pastel blue", "浅蓝色"), ("blue", "蓝色"),
        ("cyan", "青色"), ("teal", "青绿色"), ("turquoise", "蓝绿色"), ("mint", "薄荷绿"), ("green", "绿色"),
        ("coral", "珊瑚粉色"), ("pinkish", "粉色"), ("pink", "粉色"), ("rose", "玫瑰粉"), ("magenta", "洋红色"),
        ("crimson", "深红色"), ("red", "红色"), ("orange", "橙色"), ("amber", "琥珀色"),
        ("goldenrod", "金黄色"), ("yellow-gold", "金黄色"), ("golden", "金色"), ("gold", "金色"),
        ("blonde", "金色"), ("blond", "金色"), ("yellow", "黄色"),
        ("lavender", "淡紫色"), ("violet", "紫色"), ("purplish", "紫色"), ("purple", "紫色"),
        ("light brown", "浅棕色"), ("brown", "棕色"), ("brunette", "棕色"), ("chestnut", "栗棕色"), ("auburn", "红棕色"),
        ("gray", "灰色"), ("grey", "灰色"), ("ash", "灰白色"), ("beige", "米色"), ("cream", "米白色"),
        ("dark", "深色"),
    ]

    def match_colors(phrase, allow_dark=False):
        found = []
        for en_c, zh_c in color_map:
            if en_c == "dark" and not allow_dark:
                continue
            if re.search(rf"\b{en_c}\b", phrase) and zh_c not in found:
                found.append(zh_c)
        return found

    hair = None
    hm = re.search(r"([a-z, -]{2,55}?)\s+(?:hair|pigtails)\b", lead)
    if hm:
        found = match_colors(hm.group(1), allow_dark=False)
        if not found:
            found = match_colors(hm.group(1), allow_dark=True)
        if found:
            hair = "、".join(found[:2])
    if not hair and "brunette" in lead:
        hair = "棕色"
    if not hair and "light hair" in lead:
        hair = "浅色/银白色"

    eye = None
    if "heterochrom" in lead or ("left eye" in lead and "right eye" in lead) or ("one eye" in lead and "other" in lead):
        m_e = re.search(r"([^.]*(?:eye|iris)[^.]*\.)", lead)
        em_ctx = m_e.group(1) if m_e else lead
        found_e = match_colors(em_ctx)
        eye = f"异色瞳（{'、'.join(found_e[:2])}）" if len(found_e) >= 2 else "异色瞳"
    else:
        for pat in [
            r"([a-z, -]{2,50}?)\s+(?:eyes|eye|irises|iris)\b",
            r"(?:eyes|irises|iris)\s+(?:are|is)\s+(?:also\s+)?(?:a\s+)?([a-z, -]{2,45})",
        ]:
            em = re.search(pat, lead)
            if em:
                found = match_colors(em.group(1))
                if found:
                    eye = "、".join(found[:2])
                    break
    return hair, eye

def extract_visual_tags_en(app_en):
    if not app_en:
        return []
    s = app_en.lower()
    tag_rules = [
        ("双马尾", [r"twintails?", r"twin tails?", r"pigtails?"]),
        ("单马尾", [r"ponytail"]),
        ("编发/麻花辫", [r"braids?", r"braided"]),
        ("丸子头", [r"\bbuns?\b"]),
        ("长发", [r"long .*?hair", r"waist-length", r"floor-length"]),
        ("短发", [r"short .*?hair", r"bob cut"]),
        ("呆毛", [r"ahoge"]),
        ("异色瞳", [r"heterochrom", r"left eye.*right eye"]),
        ("猫耳/猫娘", [r"cat ears?", r"feline"]),
        ("兔耳", [r"rabbit ears?", r"bunny ears?"]),
        ("狐耳", [r"fox ears?"]),
        ("犬/狼耳", [r"dog ears?", r"wolf ears?", r"puppy ears?"]),
        ("尖耳/精灵耳", [r"pointed ears?", r"elf ears?"]),
        ("角/恶魔角/龙角", [r"\bhorns?\b", r"antlers?"]),
        ("翅膀", [r"\bwings?\b"]),
        ("尾巴", [r"\btail\b"]),
        ("光环", [r"\bhalo\b"]),
        ("眼镜", [r"\bglasses\b", r"spectacles", r"monocle"]),
        ("眼罩", [r"eyepatch"]),
        ("礼帽/帽子", [r"tophat", r"top hat", r"\bhat\b", r"beret", r"\bcap\b", r"hoodie"]),
        ("女仆装", [r"\bmaid\b"]),
        ("洛丽塔/洋装", [r"lolita", r"victorian"]),
        ("和风/和服", [r"kimono", r"hakama", r"haori", r"yukata"]),
        ("中式/旗袍", [r"qipao", r"cheongsam", r"chinese[- ]style", r"hanfu"]),
        ("制服/水手服", [r"uniform", r"sailor", r"blazer"]),
        ("披风/斗篷", [r"\bcape\b", r"\bcloak\b", r"mantle"]),
        ("蝴蝶结", [r"\bbow\b", r"ribbons?"]),
        ("手套", [r"gloves?"]),
        ("过膝袜/丝袜", [r"thigh-high", r"stockings?", r"tights"]),
    ]
    tags = []
    for zh, pats in tag_rules:
        if any(re.search(p, s) for p in pats):
            tags.append(zh)
    return tags[:8]

def parse_zh_date(s):
    if not s:
        return None
    m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", s)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m2 = re.search(r"(\d{4})年(\d{1,2})月", s)
    if m2:
        return f"{int(m2.group(1)):04d}-{int(m2.group(2)):02d}"
    return s.strip()

# Build Fandom alias lookup -> vrp.moe slug
ALIAS_TO_SLUG = {
    "chu2u": "chuchu",
    "nana7mi": "nanami",
    "wakuhime": "waku",
    "roi eineberg": "roi",
    "yononaka seiya": "seiya",
    "lingyuan yousa": "yousa",
    "aria zuyanaxi": "aria",
    "kingsk": "kingsk",
    "suzuka": "suzukaze-suzuka",
    "mama mara": "mama-mara",
    "prime star": "prime-star",
    "reve iris": "reve-iris",
    "andou inari": "andou-inari",
    "sakura haruka": "sakura-haruka",
    "sumire hina": "sumire-hina",
    "rin miyazono": "rin-miyazono",
    "yagi michiyuki": "yagi-michiyuki",
    "momose yukie": "momose-yukie",
    "wakatsuki chiharu": "wakatsuki-chiharu",
}

fandom_by_slug = {}
for fm in FANDOM_ROSTER:
    en = fm["display_en"].replace("'''", "").strip()
    slug = ALIAS_TO_SLUG.get(en.lower()) or en.lower().replace(" ", "-")
    fandom_by_slug[slug] = fm

# Build vrp.live lookup by lower nameEn and by bilibiliUID
vrp_live_by_uid = {}
vrp_live_by_en = {}
for item in list(VRP_LIVE_LIST) + list(VRP_LIVE_EXTRA.values()):
    uid = str(item.get("bilibiliUID") or "").strip()
    en = (item.get("nameEn") or "").strip().lower()
    if uid:
        vrp_live_by_uid[uid] = item
    if en:
        vrp_live_by_en[en] = item

# Known sub-units inside generations/branches
UNIT_MAP = {
    "mizuki": "Kismet", "ayumi": "Kismet", "richi": "Kismet", "garu": "Kismet",
    "kurau": "INTRO", "hajime": "INTRO", "mikoto": "INTRO", "urushiha": "INTRO",
    "pako": "On the Trip", "nagisa": "On the Trip", "hihi": "On the Trip", "yukisyo": "On the Trip",
    "jinxy": "JRM Project", "ruruna": "JRM Project", "mori": "JRM Project",
    "lynn": "超V学园", "eli": "超V学园", "muse": "超V学园", "seven": "超V学园",
    "bekki": "四禧丸子", "lian": "四禧丸子", "queenie": "四禧丸子", "yoyi": "四禧丸子",
}

def gen_sort_key(rec):
    branch_ord = {"VirtuaReal Project": 0, "VirtuaReal Star": 1, "VirtuaReal Link": 2}.get(rec["branch"], 3)
    gen = rec.get("generation") or ""
    gm = re.match(r"(\d+)期生", gen)
    gen_num = int(gm.group(1)) if gm else 999
    debut = rec.get("debut_date") or "9999-99-99"
    return (branch_ord, gen_num, debut, rec["id"])

members = []
for slug, vm in VRP_MOE.items():
    person = vm.get("jsonld_person") or {}
    fields = vm.get("fields") or {}
    fm = fandom_by_slug.get(slug)
    fwt = FANDOM_PAGES.get(fm["fandom_page"], {}).get("wikitext") if (fm and fm.get("fandom_page")) else None
    fbox = parse_fandom_character_infobox(fwt)
    supp = SUPPLEMENTAL.get(slug, {})

    name_cn = (person.get("name") or slug).strip()
    alt_names = person.get("alternateName") or []
    name_en = alt_names[0].strip() if alt_names else (fm["display_en"].replace("'''", "").strip() if fm else slug)

    uid = (vm.get("bilibili_uid") or "").strip()
    vl = vrp_live_by_uid.get(uid) or vrp_live_by_en.get(name_en.lower())
    vl_intro = {}
    if vl and vl.get("introText"):
        try:
            vl_intro = json.loads(vl["introText"])
        except Exception:
            vl_intro = {}

    # Status and end_date
    raw_status = fields.get("状态") or ""
    status_parts = [p.strip() for p in raw_status.split("·")]
    status = status_parts[0] if status_parts and status_parts[0] else "活动中"
    end_date = parse_zh_date(status_parts[1]) if len(status_parts) > 1 else None
    if not end_date and isinstance(person.get("memberOf"), dict) and person["memberOf"].get("endDate"):
        end_date = person["memberOf"]["endDate"]

    debut_date = None
    if isinstance(person.get("memberOf"), dict) and person["memberOf"].get("startDate"):
        debut_date = person["memberOf"]["startDate"]
    if not debut_date:
        debut_date = parse_zh_date(fields.get("出道"))

    branch = vm.get("branch") or (fm["branch"] if fm else "VirtuaReal Project")
    generation = fields.get("期数") or None
    unit = UNIT_MAP.get(slug)
    if not generation and unit in ("超V学园", "四禧丸子"):
        generation = unit

    # Gender
    raw_gender = clean_wiki(fbox.get("gender", ""))
    if supp.get("gender"):
        gender = supp["gender"]
    elif "female" in raw_gender.lower():
        gender = "女"
    elif "male" in raw_gender.lower():
        gender = "男"
    elif raw_gender:
        gender = raw_gender
    else:
        # Infer from Chinese bio pronouns if unambiguous
        bio_tmp = person.get("description") or ""
        if "她" in bio_tmp and "他" not in bio_tmp:
            gender = "女"
        elif "他" in bio_tmp and "她" not in bio_tmp:
            gender = "男"
        else:
            gender = None

    # Height
    height = fields.get("身高") or (vl_intro.get("height") or "").strip() or clean_wiki(fbox.get("height", "")) or None
    if height:
        height = height.replace("厘米", "cm").strip()

    # Birthday & zodiac
    birthday = fields.get("生日") or (vl_intro.get("birthday") or "").strip() or clean_wiki(fbox.get("birthday", "")) or None
    zodiac = fields.get("星座") or (vl_intro.get("seiza") or "").strip() or None

    # Species / blood type / origin / age
    species = fields.get("种族") or supp.get("species_or_identity") or (vl_intro.get("ethnicity") or "").strip() or None
    blood_type = fields.get("血型") or (vl_intro.get("bloodType") or "").strip() or clean_wiki(fbox.get("blood_type", "")) or None
    origin = fields.get("来自") or (vl_intro.get("from") or "").strip() or None
    age_setting = supp.get("age_setting") or clean_wiki(fbox.get("age", "")) or None

    # Color
    color_hex = vm.get("color_hex") or (vl.get("badge") if vl else None) or (fm.get("color_fandom") if fm else None)
    if color_hex:
        color_hex = color_hex.strip().upper()

    # Designer, fan name, oshi mark
    raw_ill = supp.get("illustrator") or clean_wiki(fbox.get("character_designer", "")) or None
    if raw_ill:
        raw_ill = re.sub(r"^(?:Illustration|Character Design|Design|Illustrator|Art)\s*:\s*", "", raw_ill, flags=re.I).strip()
        raw_ill = re.sub(r"\s*\((?:base|original|default|1st|old|new)\)\s*", "", raw_ill, flags=re.I).strip()
    illustrator = raw_ill or None
    live2d_modeler = supp.get("live2d_modeler") or clean_wiki(fbox.get("rigger", "")) or None
    fan_name = supp.get("fan_name") or clean_wiki(fbox.get("fan_name", "")) or None
    oshi_mark = supp.get("oshi_mark") or clean_wiki(fbox.get("emoji", "")) or None
    nicknames_raw = clean_wiki(fbox.get("nick_name", ""))
    nicknames = [n.strip() for n in re.split(r"\s*/\s*|\n", nicknames_raw) if n.strip()] if nicknames_raw else []
    if slug == "nanami" and "Nana7mi" not in nicknames:
        nicknames.insert(0, "Nana7mi")

    # Slogan
    slogan = (vl_intro.get("slogan") or "").strip() or None
    if not slogan and vm.get("jsonld_page_desc"):
        sm = re.search(r"“([^”]+)”", vm["jsonld_page_desc"])
        if sm:
            slogan = sm.group(1).strip()

    # Skills / likes / dislikes
    talent_skills = fields.get("特技") or (vl_intro.get("talent") or "").strip() or None
    likes = fields.get("喜欢的事物") or (vl_intro.get("suki") or "").strip() or None
    dislikes = fields.get("讨厌的事物") or (vl_intro.get("kirai") or "").strip() or None

    # Bio / Story
    bio_zh = (person.get("description") or "").strip()
    if not bio_zh and vm.get("story_paragraphs"):
        bio_zh = "\n".join(vm["story_paragraphs"])
    if not bio_zh and vl_intro.get("intro"):
        bio_zh = vl_intro["intro"].strip()
    if not bio_zh and supp.get("bio_zh"):
        bio_zh = supp["bio_zh"]

    # Appearance
    app_en = extract_fandom_section(fwt, "Appearance")
    pers_en = extract_fandom_section(fwt, "Personality")
    hair_en, eye_en = infer_hair_eye_from_en(app_en)
    hair_color = supp.get("hair_color") or hair_en
    eye_color = supp.get("eye_color") or eye_en
    visual_tags = supp.get("visual_tags") or extract_visual_tags_en(app_en)
    appearance_zh = supp.get("appearance_zh") or None

    # Images
    images = person.get("image") or []
    tachie_url = next((im.get("url") for im in images if "tachie" in (im.get("url") or "")), f"https://vrp.moe/talents/{slug}/tachie.webp")
    avatar_url = next((im.get("url") for im in images if "avatar" in (im.get("url") or "")), f"https://vrp.moe/talents/{slug}/avatar.webp")

    # Career highlights
    career_flat = []
    for cat, items in (vm.get("career") or {}).items():
        for it in items:
            # Strip leading index numbers like "01 01 ..."
            it_clean = re.sub(r"^(?:\d{2}\s+)+", "", it).strip()
            if it_clean:
                career_flat.append(f"[{cat}] {it_clean}")

    sources = ["vrp.moe"]
    if vl:
        sources.append("vrp.live")
    if fwt:
        sources.append("virtualyoutuber.fandom.com")
    if supp:
        sources.append("moegirl.org.cn / official_tachie")

    rec = {
        "id": slug,
        "name_cn": name_cn,
        "name_en": name_en,
        "aliases": sorted(set([a for a in alt_names if a and a not in (name_cn, name_en)] + nicknames[:5])),
        "branch": branch,
        "generation": generation,
        "unit": unit,
        "status": status,
        "debut_date": debut_date,
        "end_date": end_date,
        "gender": gender,
        "birthday": birthday,
        "zodiac": zodiac,
        "height": height,
        "blood_type": blood_type,
        "species_or_identity": species,
        "age_setting": age_setting,
        "origin": origin,
        "representative_color": color_hex,
        "fan_name": fan_name,
        "oshi_mark": oshi_mark,
        "illustrator": illustrator,
        "live2d_modeler": live2d_modeler,
        "slogan": slogan,
        "talent_skills": talent_skills,
        "likes": likes,
        "dislikes": dislikes,
        "appearance": {
            "hair_color": hair_color,
            "eye_color": eye_color,
            "visual_tags": visual_tags,
            "description_zh": appearance_zh,
            "description_en": app_en or None,
            "tachie_url": tachie_url,
            "avatar_url": avatar_url,
        },
        "bio_zh": bio_zh or None,
        "personality_en": pers_en or None,
        "real_person_note": supp.get("real_person_note"),
        "career_highlights": career_flat[:10],
        "links": {
            "vrp_moe": vm.get("url"),
            "bilibili_uid": uid or None,
            "bilibili_space": vm.get("links", {}).get("bilibili_space"),
            "bilibili_live_room": vm.get("live_room_id"),
            "intro_video": vm.get("links", {}).get("intro_video"),
            "fandom_wiki": f"https://virtualyoutuber.fandom.com/wiki/{fm['fandom_page'].replace(' ', '_')}" if (fm and fm.get("fandom_page")) else None,
        },
        "sources": sources,
    }
    members.append(rec)

members.sort(key=gen_sort_key)
for idx, m in enumerate(members, 1):
    m["index"] = idx

# Compute summary statistics
from collections import Counter
stats = {
    "total_members": len(members),
    "by_branch": dict(Counter(m["branch"] for m in members)),
    "by_status": dict(Counter(m["status"] for m in members)),
    "by_gender": dict(Counter(m["gender"] or "未知" for m in members)),
    "coverage": {
        "has_debut_date": sum(1 for m in members if m["debut_date"]),
        "has_birthday": sum(1 for m in members if m["birthday"]),
        "has_height": sum(1 for m in members if m["height"]),
        "has_color": sum(1 for m in members if m["representative_color"]),
        "has_bio_zh": sum(1 for m in members if m["bio_zh"]),
        "has_appearance_text": sum(1 for m in members if m["appearance"]["description_zh"] or m["appearance"]["description_en"]),
        "has_hair_color": sum(1 for m in members if m["appearance"]["hair_color"]),
        "has_eye_color": sum(1 for m in members if m["appearance"]["eye_color"]),
        "has_illustrator": sum(1 for m in members if m["illustrator"]),
        "has_fan_name": sum(1 for m in members if m["fan_name"]),
        "has_bilibili_uid": sum(1 for m in members if m["links"]["bilibili_uid"]),
    },
    "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
}

dataset_obj = {
    "dataset_name": "VirtuaReal Complete Member Knowledge Dataset",
    "version": "1.0.0",
    "as_of_date": "2026-12-22",
    "description": "Structured dataset covering all 134 VirtuaReal members across VirtuaReal Project (1st–28th Gen), VirtuaReal Star, and VirtuaReal Link, including both active and graduated/former members, with profiles, appearance attributes, character lore, and reference links.",
    "statistics": stats,
    "members": members,
}

with open(f"{OUT_DIR}/virtuareal_members.json", "w", encoding="utf-8") as f:
    json.dump(dataset_obj, f, ensure_ascii=False, indent=2)

with open(f"{OUT_DIR}/virtuareal_members.jsonl", "w", encoding="utf-8") as f:
    for m in members:
        f.write(json.dumps(m, ensure_ascii=False) + "\n")

# Flat CSV export
csv_cols = [
    "index", "id", "name_cn", "name_en", "branch", "generation", "unit", "status",
    "debut_date", "end_date", "gender", "birthday", "zodiac", "height", "blood_type",
    "species_or_identity", "origin", "representative_color", "fan_name", "oshi_mark",
    "illustrator", "hair_color", "eye_color", "visual_tags", "appearance_summary",
    "slogan", "talent_skills", "likes", "dislikes", "bio_zh", "bilibili_uid", "vrp_moe_url"
]
with open(f"{OUT_DIR}/virtuareal_members.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=csv_cols)
    w.writeheader()
    for m in members:
        app_sum = m["appearance"]["description_zh"] or (m["appearance"]["description_en"] or "")[:300]
        w.writerow({
            "index": m["index"],
            "id": m["id"],
            "name_cn": m["name_cn"],
            "name_en": m["name_en"],
            "branch": m["branch"],
            "generation": m["generation"] or "",
            "unit": m["unit"] or "",
            "status": m["status"],
            "debut_date": m["debut_date"] or "",
            "end_date": m["end_date"] or "",
            "gender": m["gender"] or "",
            "birthday": m["birthday"] or "",
            "zodiac": m["zodiac"] or "",
            "height": m["height"] or "",
            "blood_type": m["blood_type"] or "",
            "species_or_identity": m["species_or_identity"] or "",
            "origin": m["origin"] or "",
            "representative_color": m["representative_color"] or "",
            "fan_name": m["fan_name"] or "",
            "oshi_mark": m["oshi_mark"] or "",
            "illustrator": m["illustrator"] or "",
            "hair_color": m["appearance"]["hair_color"] or "",
            "eye_color": m["appearance"]["eye_color"] or "",
            "visual_tags": "、".join(m["appearance"]["visual_tags"]),
            "appearance_summary": app_sum.replace("\n", " "),
            "slogan": m["slogan"] or "",
            "talent_skills": m["talent_skills"] or "",
            "likes": m["likes"] or "",
            "dislikes": m["dislikes"] or "",
            "bio_zh": (m["bio_zh"] or "").replace("\n", " "),
            "bilibili_uid": m["links"]["bilibili_uid"] or "",
            "vrp_moe_url": m["links"]["vrp_moe"] or "",
        })

print(json.dumps(stats, ensure_ascii=False, indent=2))
# Check any missing appearance text or hair/eye
missing_app = [m["id"] for m in members if not (m["appearance"]["description_zh"] or m["appearance"]["description_en"])]
missing_hair = [m["id"] for m in members if not m["appearance"]["hair_color"]]
missing_eye = [m["id"] for m in members if not m["appearance"]["eye_color"]]
missing_gender = [m["id"] for m in members if not m["gender"]]
print("Missing appearance text:", missing_app)
print("Missing hair_color:", missing_hair)
print("Missing eye_color:", missing_eye)
print("Missing gender:", missing_gender)

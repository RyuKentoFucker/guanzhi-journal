#!/usr/bin/env python3
"""
Curate pure, zero-AI open-access museum issues for 观止 · 每日审美期刊 (Guanzhi Journal).
Sources:
  - Victoria & Albert Museum (api.vam.ac.uk + framemark.vam.ac.uk)
  - The Metropolitan Museum of Art Open Access v1.1 (isPublicDomain=true)
  - Cleveland Museum of Art Open Access (cc0=1)

For every artwork, downloads its web thumbnail temporarily in memory to:
  1. Verify the image actually loads (HTTP 200, image/*)
  2. Read true pixel dimensions (w, h, ratio, orientation)
  3. Extract 5 harmonious dominant HEX colors via Pillow median-cut quantization

Modes:
  python3 scripts/curate_issues.py --seed-14      # Generate initial 14 issues (2026-12-16 .. 2026-12-29)
  python3 scripts/curate_issues.py --daily        # Append today's new issue (Asia/Tokyo) if missing
"""
import argparse
import concurrent.futures
import io
import json
import os
import random
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from PIL import Image

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISSUES_DIR = os.path.join(ROOT, "data", "issues")
INDEX_PATH = os.path.join(ROOT, "data", "index.json")

# 14 bespoke launch micro-themes (oldest No.001 -> newest No.014)
LAUNCH_THEMES = [
    {
        "title": "纸上几何",
        "subtitle": "秩序、比例与构成主义的静默张力",
        "kicker": "抽象构成 · 版画",
        "essay": "当画面褪去具象故事，只留下圆、方、斜线与色块，眼睛反而更容易感知重力与平衡。这一期收集了十二件早年现代主义与抽象构成作品，试着感受它们如何用极少的形状支撑起整张纸面的呼吸。",
        "prompt": "遮住标题，用手指标出每张画面里「最重」的那个几何块，看看周围留白是如何托住它的。",
        "va": ["bauhaus print", "constructivist poster", "geometric print"],
        "cma": ["geometric abstraction", "abstract print"],
        "met": ["geometric abstract print", "constructivist"],
    },
    {
        "title": "江户浮世与蓝",
        "subtitle": "普鲁士蓝、斜雨与木刻的层次",
        "kicker": "东亚版画 · 色彩",
        "essay": "江户后期，普鲁士蓝（ベロ藍）传入日本，让木版画的天空、海面与夜幕骤然有了深邃的明暗。本期精选歌川广重、葛饰北斋等经典木刻，留心观察他们如何在两三种颜色里套印出空气感。",
        "prompt": "观察每一幅作品里蓝色与暖色（赭石、纸黄或微红）的面积比——真正高级的蓝，往往只配极少一抹暖意。",
        "va": ["hiroshige print", "hokusai woodblock"],
        "cma": ["hiroshige woodblock", "japanese woodblock"],
        "met": ["hiroshige woodblock", "hokusai print"],
    },
    {
        "title": "黑白字序",
        "subtitle": "字体作为建筑，版面即舞台",
        "kicker": "平面海报 · 排版",
        "essay": "在好的平面海报里，文字从来不是填补空隙的说明，而是拥有体积与节奏的主角。从瑞士国际主义的严格网格到实验性的展览招贴，这一期邀你细看大小字号之间拉开的距离。",
        "prompt": "把眼睛眯成一条缝，暂不读出字义，只把标题看成几块深浅不一的矩形，观察它们的对齐轴线。",
        "va": ["swiss poster", "typography poster", "exhibition poster"],
        "cma": ["poster typography", "exhibition poster"],
        "met": ["poster typography"],
    },
    {
        "title": "石墙与天光",
        "subtitle": "早期建筑摄影里的几何与时间",
        "kicker": "摄影构图 · 建筑",
        "essay": "早期大画幅摄影师等待漫长曝光时，光线被迫变得极其诚实：阳光切开廊柱、石阶与穹顶，把空间压成干净的明暗平面。这一期适合慢慢翻，体会镜头平视建筑时的庄重克制。",
        "prompt": "找出每张照片里光从哪一侧进入，留意暗部是否保留了层次而不是一片死黑。",
        "va": ["architecture photograph", "stone building photograph"],
        "cma": ["architecture photograph", "temple photograph"],
        "met": ["architecture photograph", "cathedral photograph"],
    },
    {
        "title": "朱砂与宣纸",
        "subtitle": "卷轴、屏风与东方留白的偏角",
        "kicker": "东亚书画 · 构图",
        "essay": "东方绘画很少急着填满画幅。一座山角、一枝斜梅或一方细小朱印，便足以把大片素纸唤醒成雾气、湖面或时间。本期从三馆馆藏中挑选东亚书画与器物纹样，重温「计白当黑」的轻盈。",
        "prompt": "数一数画面真正着墨的面积大概占几成？空出来的那部分，在你眼里变成了什么？",
        "va": ["chinese scroll", "japanese screen"],
        "cma": ["chinese painting", "ink painting"],
        "met": ["chinese scroll painting", "japanese folding screen"],
    },
    {
        "title": "街角瞬间",
        "subtitle": "十九与二十世纪街头的人、影子与标牌",
        "kicker": "纪实摄影 · 光影",
        "essay": "不需要戏剧化修图，一条湿润石板路、一块斜挂的老招牌、几个匆匆走过的剪影，就构成了充满电影感的街景。这一期整理了早期街拍档案，看看前人如何用距离感保留尊严与气氛。",
        "prompt": "看看摄影师把前景、中景和背景里的哪两个元素放到了同一条对角线上。",
        "va": ["street photograph", "london photograph"],
        "cma": ["street photograph", "paris photograph"],
        "met": ["street photograph"],
    },
    {
        "title": "铅字与装帧",
        "subtitle": "口袋书封面、扉页与阅读的触感",
        "kicker": "书籍设计 · 编排",
        "essay": "一本好书在翻开之前，封面就已经用比例、纸色与留白定了调。本期收录经典平装书封、早年扉页与排版样张，细看那些几乎不用装饰、仅凭居中与字距就能穿越数十年的设计。",
        "prompt": "注意封面上「书名」「作者名」与「空白边距」谁先进入视线，它们之间有没有多余的边框？",
        "va": ["penguin book cover", "book cover design", "title page print"],
        "cma": ["book illustration", "title page"],
        "met": ["book cover design"],
    },
    {
        "title": "暗夜铜版",
        "subtitle": "蚀刻线条里的微光与沉思",
        "kicker": "古典版画 · 明暗",
        "essay": "铜版与美柔汀在金属板上刻出极细的交叉排线，让黑色不再平整，而是像天鹅绒一样吸收又反射微光。今晚调暗屏幕，把这期当作走进一间静悄悄的暗房版画展。",
        "prompt": "点击任意作品切换「对角线」参考线，看看微弱的高光是否恰好落在视觉交点附近。",
        "va": ["etching night", "nocturne print"],
        "cma": ["rembrandt etching", "nocturne print"],
        "met": ["nocturne etching", "dark landscape print"],
    },
    {
        "title": "静物与器形",
        "subtitle": "陶器轮廓、釉色与安静的日常",
        "kicker": "器物美学 · 釉色",
        "essay": "好的器物并不喧哗。一只温润的青瓷瓶、一件素雅的茶碗，它的轮廓线、肩部弧度与釉面的微小开片，都是工业设计与色彩学最诚实的教科书。本期慢赏东方与欧洲静物器形。",
        "prompt": "留意每件作品的底色是否刻意避开了刺眼的纯白？暖灰、石膏与暗木如何衬出釉色？",
        "va": ["japanese ceramic", "celadon bowl"],
        "cma": ["porcelain vase", "celadon"],
        "met": ["chinese ceramic vase", "japanese tea bowl"],
    },
    {
        "title": "戏剧与招贴",
        "subtitle": "黄金时代的曲线、戏院与色彩爆发",
        "kicker": "历史海报 · 插画",
        "essay": "在霓虹灯尚未普及的年代，剧院、沙龙与马戏团的石版海报必须隔着半条街抓住行人。这一期汇集十九世纪末到二十世纪初的经典招贴，欣赏平涂色块与大胆轮廓带来的张力。",
        "prompt": "打开配色条，看看这些看似热闹的复古海报，其实只用了几种油墨套印？",
        "va": ["theatre poster", "art nouveau poster", "mucha poster"],
        "cma": ["toulouse-lautrec poster", "french poster"],
        "met": ["french poster", "art nouveau poster"],
    },
    {
        "title": "剪贴与梦境",
        "subtitle": "摄影蒙太奇与错位拼贴的机智",
        "kicker": "先锋实验 · 拼贴",
        "essay": "当两张毫不相干的影像被剪刀重新缝合，比例骤然失真，日常也就生出了幽默、警惕与诗意。本期选入达达、超现实与摄影蒙太奇馆藏，享受这种不受常规束缚的视觉跳接。",
        "prompt": "今晚放松分析，只记下最让你忍不住停下来多看两秒的那一张，问自己：是错位感，还是色温反差？",
        "va": ["photomontage", "collage print", "dada poster"],
        "cma": ["collage", "surrealist print"],
        "met": ["photomontage", "collage"],
    },
    {
        "title": "草木标本",
        "subtitle": "博物学铜版、根茎与自然的精准",
        "kicker": "博物插画 · 科学",
        "essay": "在数码摄影诞生以前，植物学家与画师用最冷静的线条记录叶片脉络、花蕊剖面与果实色泽。它们没有煽情，却因为绝对克制与精准，呈现出惊人的现代装饰感。",
        "prompt": "注意植物茎干是如何有意在纸面上弯折，顺着纸张长宽比制造出舒展的动势。",
        "va": ["botanical print", "botanical drawing"],
        "cma": ["botanical print", "flower woodblock"],
        "met": ["botanical print", "flora engraving"],
    },
    {
        "title": "商号与纹章",
        "subtitle": "老包装、药瓶标签与徽记的克制",
        "kicker": "品牌识别 · 包装",
        "essay": "在过度营销出现之前，一只火柴盒、一瓶墨水或一家茶叶铺的标签，就已经把字体、边框、小插画与纸张材质配合得严丝合缝。本期带你翻阅跨越百年的包装与商业视觉档案。",
        "prompt": "观察标签里的信息层级：名称、产地、说明文字分别靠什么区分——字号、粗细，还是颜色？",
        "va": ["packaging design", "vintage label", "matchbox label"],
        "cma": ["advertisement print", "trade card"],
        "met": ["trade card", "advertisement label"],
    },
    {
        "title": "墨色与偏角",
        "subtitle": "当代东方海报与呼吸感的余韵",
        "kicker": "今日特刊 · 东亚视觉",
        "essay": "这是「观止」第 014 期，也是今日刊。我们把日本现代平面海报与水墨留白并置在一起：相隔百年的纸面，共享着同一种克制——绝不说满，只在最恰当的位置落下一笔。",
        "prompt": "翻完这一期，选出你最喜欢的 1 张打开「三分线」观察：画面重心是否故意躲开了正中央？",
        "va": ["japanese poster", "modern japanese print"],
        "cma": ["japanese print modern", "ink landscape"],
        "met": ["japanese poster", "ink painting japanese"],
    },
]

# Extra micro-theme pool for automated daily runs beyond Day 14
DAILY_POOL = [
    {
        "title": "红黑对撞",
        "subtitle": "两种原墨如何撑起整张版面",
        "kicker": "色彩实验 · 招贴",
        "essay": "只用红、黑与纸白三种颜色，迫使设计师放弃一切侥幸。每一个红色块的位置，都必须承担起引爆视线的责任。",
        "prompt": "留意红色在整张画面里的占比——越少，往往越有力。",
        "va": ["red black poster", "russian poster"],
        "cma": ["poster red"],
        "met": ["red black print"],
    },
    {
        "title": "纺织与经纬",
        "subtitle": "织锦、染布与重复纹样的韵律",
        "kicker": "纹理图案 · 工艺",
        "essay": "织物是最古老的像素艺术。经线与纬线在严格规律里允许手工染色的轻微误差，才让人百看不厌。",
        "prompt": "眯眼看图案整体，留意大节奏与细节之间是否有一两处故意打破规律的变化。",
        "va": ["japanese textile", "william morris textile"],
        "cma": ["japanese textile", "woven silk"],
        "met": ["japanese kimono textile", "ikat textile"],
    },
    {
        "title": "海岸与地平线",
        "subtitle": "低对比度里的平远与宁静",
        "kicker": "风景构图 · 留白",
        "essay": "把地平线压低，或精准地横切中央，海与天便只剩下灰度的微妙推移。这类构图最适合在睡前让眼睛放松下来。",
        "prompt": "用「中心轴」参考线检查每张作品的水天线高度——靠近 1/2、1/3 还是 1/4？",
        "va": ["seascape photograph", "horizon print"],
        "cma": ["seascape print", "coastal landscape"],
        "met": ["seascape photograph", "ocean print"],
    },
    {
        "title": "面具与剧场",
        "subtitle": "夸张轮廓与简化表情的力量",
        "kicker": "文化视觉 · 雕塑",
        "essay": "能剧面具、部落雕饰与皮影剪纸都在教同一件事：去掉多余细节，只雕刻最具辨识度的那两条转折线。",
        "prompt": "观察光线斜打在立体轮廓上形成的那道明暗交界线。",
        "va": ["noh mask", "theater mask"],
        "cma": ["mask wood", "noh mask"],
        "met": ["japanese mask", "african mask"],
    },
    {
        "title": "地图与经纬线",
        "subtitle": "信息可视化最早的浪漫",
        "kicker": "信息设计 · 制图",
        "essay": "在 GPS 之前，制图师必须把山川、洋流、风向与注记压缩在一张纸上。信息越复杂，越需要极高明的层级秩序。",
        "prompt": "看作者如何用线宽、颜色和字距区分主航道、边界与注释。",
        "va": ["antique map", "japanese map"],
        "cma": ["map engraving"],
        "met": ["antique map", "celestial chart"],
    },
    {
        "title": "玻璃与折射",
        "subtitle": "透明材质里的光斑与冷调",
        "kicker": "材质摄影 · 器物",
        "essay": "玻璃器皿从不靠不透明的色彩抢镜，它借由背后与身侧的光线，在桌面投下虚实相间的弧形倒影。",
        "prompt": "看清最亮的高光点落在哪里，背景通常需要压暗多少才能把透明感托出来。",
        "va": ["glass vessel", "glassware design"],
        "cma": ["glass bottle", "glass vase"],
        "met": ["glass vessel", "blowing glass"],
    },
    {
        "title": "书法与飞白",
        "subtitle": "墨色浓淡与速度留下的痕迹",
        "kicker": "书写美学 · 笔势",
        "essay": "书法把时间凝固在纸上：顿笔是停驻，枯笔是疾行，连笔是呼吸。即使不识字，也能一眼感受到运笔时的重心与节奏。",
        "prompt": "顺着笔锋在心里走一遍起笔与收笔的方向，看哪一块空白最紧致。",
        "va": ["chinese calligraphy", "japanese calligraphy"],
        "cma": ["calligraphy scroll"],
        "met": ["chinese calligraphy", "japanese calligraphy"],
    },
    {
        "title": "铁路与旅行招贴",
        "subtitle": "远方、透视线与速度感",
        "kicker": "旅行海报 · 透视",
        "essay": "二十世纪初的铁路与航空海报发明了最迷人的构图套路：强透视轨道、大面积平坦色域，以及让人立刻想出发的简练标语。",
        "prompt": "打开「对角线」参考线，看道路、山脊或铁轨是否精准地指向画面远方的消失点。",
        "va": ["railway poster", "travel poster"],
        "cma": ["travel poster"],
        "met": ["travel poster"],
    },
    {
        "title": "鸟羽与鳞片",
        "subtitle": "自然界克制又精密的配色课",
        "kicker": "博物美学 · 纹样",
        "essay": "花鸟画与自然史版画里的羽毛配色极少刺眼，通常是大面积低饱和灰棕，只在颊部、尾梢或喙端藏一点亮色。",
        "prompt": "对比主色调和最跳的那一个小色块，感受自然界自带的 90/10 配色法则。",
        "va": ["bird woodblock", "japanese bird print"],
        "cma": ["bird painting japanese", "audubon print"],
        "met": ["bird woodblock print", "flower bird painting"],
    },
    {
        "title": "影棚与肖像光",
        "subtitle": "侧光、姿态与安静的眼神",
        "kicker": "人像摄影 · 用光",
        "essay": "好的肖像很少需要夸张背景。一面纯灰布、一扇侧窗自然光、以及恰到好处的头部转角，就能讲清一个人的神态。",
        "prompt": "注意人物面部的亮暗分界线，以及目光看向画框外哪一侧留出更多呼吸空间。",
        "va": ["portrait photograph", "studio portrait"],
        "cma": ["portrait photograph"],
        "met": ["portrait photograph"],
    },
    {
        "title": "建筑手绘与立面",
        "subtitle": "平行投影与图纸里的诗意",
        "kicker": "建筑绘图 · 比例",
        "essay": "建筑师画立面与剖面时，世界变成安静的平行线条、淡淡水彩阴影与精确比例尺，兼具理性的冷与手工的暖。",
        "prompt": "观察立面窗户的开洞节奏：实墙与虚窗的比例怎样带来稳定感。",
        "va": ["architectural drawing", "elevation drawing"],
        "cma": ["architectural drawing"],
        "met": ["architectural elevation drawing"],
    },
    {
        "title": "金色屏风与微光",
        "subtitle": "暗室中反射烛光的金属平面",
        "kicker": "东亚工艺 · 材质",
        "essay": "屏风上的金箔并非为了炫耀富贵，而是用于在幽暗室内柔和地漫反射微弱光影，同时把四季草木推向前景。",
        "prompt": "留意金色与墨绿、深褐放在一起时，为什么一点也不显俗气？",
        "va": ["gold screen", "lacquer box"],
        "cma": ["gold lacquer", "japanese screen gold"],
        "met": ["gold leaf screen", "japanese lacquer"],
    },
]

# Balanced layout rhythm patterns for 10–12 works (never generic 3-col cards!)
SPREAD_TEMPLATES = {
    12: [
        {"type": "solo-mat", "count": 1},
        {"type": "diptych-asym", "count": 2, "flip": False},
        {"type": "bleed-wide", "count": 1},
        {"type": "triptych", "count": 3},
        {"type": "offset-quiet", "count": 1, "flip": True},
        {"type": "diptych-asym", "count": 2, "flip": True},
        {"type": "diptych-even", "count": 2},
    ],
    11: [
        {"type": "solo-mat", "count": 1},
        {"type": "diptych-asym", "count": 2, "flip": False},
        {"type": "bleed-wide", "count": 1},
        {"type": "triptych", "count": 3},
        {"type": "diptych-asym", "count": 2, "flip": True},
        {"type": "offset-quiet", "count": 1, "flip": False},
        {"type": "solo-mat", "count": 1},
    ],
    10: [
        {"type": "solo-mat", "count": 1},
        {"type": "diptych-asym", "count": 2, "flip": False},
        {"type": "bleed-wide", "count": 1},
        {"type": "diptych-even", "count": 2},
        {"type": "offset-quiet", "count": 1, "flip": True},
        {"type": "triptych", "count": 3},
    ],
}


def fetch_json(url: str, timeout: int = 12) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def clean_text(s: str, limit: int = 90) -> str:
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s[:limit]


def extract_palette_and_dims(img_url: str):
    """Download image, confirm valid, read real (w, h), extract 5 harmonious dominant HEX colors."""
    try:
        req = urllib.request.Request(img_url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=12) as resp:
            ct = resp.headers.get("Content-Type", "")
            if "image" not in ct.lower():
                return None
            raw = resp.read()
        im = Image.open(io.BytesIO(raw))
        w, h = im.size
        if w < 300 or h < 300:
            return None

        # Work on a compact RGB copy for fast, accurate median-cut palette extraction
        small = im.convert("RGB")
        small.thumbnail((160, 160))
        quant = small.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
        palette = quant.getpalette() or []
        counts = sorted(quant.getcolors() or [], reverse=True)

        def rgb_dist(c1, c2):
            return ((c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2 + (c1[2] - c2[2]) ** 2) ** 0.5

        picked = []
        for _, idx in counts:
            rgb = (palette[idx * 3], palette[idx * 3 + 1], palette[idx * 3 + 2])
            if all(rgb_dist(rgb, prev) >= 34 for prev in picked):
                picked.append(rgb)
            if len(picked) >= 5:
                break
        # Fill if image is monochrome/minimal
        if len(picked) < 5:
            for _, idx in counts:
                rgb = (palette[idx * 3], palette[idx * 3 + 1], palette[idx * 3 + 2])
                if rgb not in picked:
                    picked.append(rgb)
                if len(picked) >= 5:
                    break

        hexes = [f"#{r:02x}{g:02x}{b:02x}" for r, g, b in picked[:5]]
        return {
            "w": w,
            "h": h,
            "ratio": round(w / h, 3),
            "palette": hexes,
        }
    except Exception:
        return None


def gather_candidates(theme: dict, used_ids: set) -> list:
    candidates = []
    local_seen = set(used_ids)

    # 1. V&A Museum (best posters, typography, East Asian prints, packaging)
    for q in theme.get("va", []):
        page = random.randint(1, 3)
        url = (
            f"https://api.vam.ac.uk/v2/objects/search"
            f"?q={urllib.parse.quote(q)}&images_exist=1&page={page}&page_size=14"
        )
        try:
            data = fetch_json(url)
            recs = list(data.get("records") or [])
            random.shuffle(recs)
            for rec in recs:
                img_id = rec.get("_primaryImageId")
                title = clean_text(rec.get("_primaryTitle"))
                sys_num = rec.get("systemNumber") or ""
                wid = f"va-{sys_num}"
                if not img_id or not title or title.lower() in ("unknown", "untitled") or wid in local_seen:
                    continue
                maker = rec.get("_primaryMaker")
                artist = clean_text(maker.get("name", "") if isinstance(maker, dict) else "", 60)
                local_seen.add(wid)
                candidates.append({
                    "id": wid,
                    "title": title,
                    "artist": artist or "佚名",
                    "year": clean_text(rec.get("_primaryDate") or "—", 32),
                    "medium": clean_text(rec.get("objectType") or "Print / Poster", 48),
                    "source": "Victoria & Albert Museum",
                    "sourceShort": "V&A",
                    "sourceUrl": f"https://collections.vam.ac.uk/item/{sys_num}/",
                    "image": f"https://framemark.vam.ac.uk/collections/{img_id}/full/!960,960/0/default.jpg",
                    "fullImage": f"https://framemark.vam.ac.uk/collections/{img_id}/full/!1600,1600/0/default.jpg",
                })
                if len(candidates) >= 24:
                    break
        except Exception as e:
            print(f"  [warn] V&A '{q}': {e}", file=sys.stderr)

    # 2. Cleveland Museum of Art (CC0 open access)
    for q in theme.get("cma", []):
        skip = random.randint(0, 12)
        url = (
            f"https://openaccess-api.clevelandart.org/api/artworks/"
            f"?q={urllib.parse.quote(q)}&has_image=1&cc0=1&skip={skip}&limit=10"
        )
        try:
            data = fetch_json(url)
            recs = list(data.get("data") or [])
            random.shuffle(recs)
            for rec in recs:
                web = (rec.get("images") or {}).get("web") or {}
                img_url = web.get("url")
                title = clean_text(rec.get("title"))
                wid = f"cma-{rec.get('id')}"
                if not img_url or not title or wid in local_seen:
                    continue
                creators = rec.get("creators") or []
                artist = creators[0].get("description", "佚名") if creators else "佚名"
                artist = clean_text(artist.split("(")[0], 60) or "佚名"
                local_seen.add(wid)
                candidates.append({
                    "id": wid,
                    "title": title,
                    "artist": artist,
                    "year": clean_text(rec.get("creation_date") or "—", 32),
                    "medium": clean_text(rec.get("type") or "Artwork", 48),
                    "source": "Cleveland Museum of Art",
                    "sourceShort": "CMA",
                    "sourceUrl": rec.get("url") or "https://www.clevelandart.org/",
                    "image": img_url,
                    "fullImage": ((rec.get("images") or {}).get("print") or {}).get("url") or img_url,
                })
        except Exception as e:
            print(f"  [warn] CMA '{q}': {e}", file=sys.stderr)

    # 3. The Met Museum Open Access v1.1 (public domain only)
    for q in theme.get("met", [])[:1]:
        try:
            url = (
                f"https://collectionapi.metmuseum.org/public/collection/v1.1/search"
                f"?hasImages=true&isPublicDomain=true&q={urllib.parse.quote(q)}&limit=10"
            )
            data = fetch_json(url)
            oids = list(data.get("objectIDs") or [])
            random.shuffle(oids)
            for oid in oids[:8]:
                wid = f"met-{oid}"
                if wid in local_seen:
                    continue
                try:
                    obj = fetch_json(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}", timeout=8)
                except Exception:
                    continue
                if not obj.get("isPublicDomain") or not obj.get("primaryImageSmall"):
                    continue
                title = clean_text(obj.get("title"))
                if not title:
                    continue
                local_seen.add(wid)
                candidates.append({
                    "id": wid,
                    "title": title,
                    "artist": clean_text(obj.get("artistDisplayName") or "佚名", 60),
                    "year": clean_text(obj.get("objectDate") or "—", 32),
                    "medium": clean_text(obj.get("objectName") or obj.get("medium") or "Artwork", 48),
                    "source": "The Metropolitan Museum of Art",
                    "sourceShort": "MET",
                    "sourceUrl": obj.get("objectURL") or "https://www.metmuseum.org/art/collection",
                    "image": obj.get("primaryImageSmall"),
                    "fullImage": obj.get("primaryImage") or obj.get("primaryImageSmall"),
                })
                if len(candidates) >= 34:
                    break
        except Exception as e:
            print(f"  [warn] MET '{q}': {e}", file=sys.stderr)

    random.shuffle(candidates)
    return candidates


def compute_issue_palette(works: list) -> list:
    """Derive 5 representative colors spanning the whole issue."""
    pool = []
    for w in works:
        for hx in w.get("palette", [])[:2]:
            r, g, b = int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16)
            pool.append((r, g, b))
    if not pool:
        return ["#2c2926", "#82a6ad", "#eae6df", "#5e5a53", "#b83b2a"]

    def dist(a, b):
        return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5

    picked = [pool[0]]
    for c in pool[1:]:
        if all(dist(c, p) >= 48 for p in picked):
            picked.append(c)
        if len(picked) >= 5:
            break
    for c in pool:
        if len(picked) >= 5:
            break
        if c not in picked:
            picked.append(c)
    return [f"#{r:02x}{g:02x}{b:02x}" for r, g, b in picked[:5]]


def curate_single_issue(issue_num: int, date_str: str, theme: dict, used_ids: set, target: int = 11) -> dict:
    print(f"Curating No.{issue_num:03d} ({date_str}) — 《{theme['title']}》 ...")
    cands = gather_candidates(theme, used_ids)

    # Verify + read dims + extract palettes concurrently
    verified = []
    # Balance sources so one issue mixes museums nicely
    va_c = [c for c in cands if c["sourceShort"] == "V&A"][:10]
    other_c = [c for c in cands if c["sourceShort"] != "V&A"][:10]
    check_batch = va_c + other_c
    seen_batch = {c["id"] for c in check_batch}
    check_batch += [c for c in cands if c["id"] not in seen_batch][:10]

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        fut_map = {ex.submit(extract_palette_and_dims, c["image"]): c for c in check_batch}
        for fut in concurrent.futures.as_completed(fut_map):
            c = fut_map[fut]
            info = fut.result()
            if info:
                c.update(info)
                verified.append(c)
            if len(verified) >= target + 4:
                break

    # Pick diverse works (preferring a mix of landscape & portrait for beautiful spreads)
    random.shuffle(verified)
    selected = verified[:target]
    if len(selected) < 8:
        print(f"  [warn] Only got {len(selected)} verified works for {theme['title']}")

    for w in selected:
        used_ids.add(w["id"])

    # Sort cover candidate to front (prefer balanced portrait or dramatic vertical/square 0.62–0.92)
    cover_idx = 0
    for idx, w in enumerate(selected):
        if 0.62 <= w["ratio"] <= 0.92:
            cover_idx = idx
            break
    cover = selected.pop(cover_idx)
    # Assign a landscape work into slot 3 (bleed-wide) if available
    ordered = [cover]
    landscapes = [w for w in selected if w["ratio"] >= 1.18]
    others = [w for w in selected if w["ratio"] < 1.18]
    if landscapes:
        wide_pick = landscapes.pop(0)
        rest = landscapes + others
        ordered.extend(rest[:2])
        ordered.append(wide_pick)
        ordered.extend(rest[2:])
    else:
        ordered.extend(selected)

    count = len(ordered)
    if count >= 12:
        spreads_spec = SPREAD_TEMPLATES[12]
        ordered = ordered[:12]
    elif count == 11:
        spreads_spec = SPREAD_TEMPLATES[11]
    elif count == 10:
        spreads_spec = SPREAD_TEMPLATES[10]
    else:
        # Dynamic graceful fallback
        spreads_spec = [{"type": "solo-mat", "count": 1}]
        rem = count - 1
        while rem > 0:
            if rem >= 3:
                spreads_spec.append({"type": "triptych", "count": 3})
                rem -= 3
            elif rem == 2:
                spreads_spec.append({"type": "diptych-asym", "count": 2, "flip": False})
                rem -= 2
            else:
                spreads_spec.append({"type": "solo-mat", "count": 1})
                rem -= 1

    # Assign plate numbers 1..N
    for i, w in enumerate(ordered, 1):
        w["plate"] = i

    issue_palette = compute_issue_palette(ordered)
    museums = sorted({w["sourceShort"] for w in ordered})

    issue = {
        "number": issue_num,
        "code": f"No.{issue_num:03d}",
        "date": date_str,
        "title": theme["title"],
        "subtitle": theme["subtitle"],
        "kicker": theme["kicker"],
        "essay": theme["essay"],
        "prompt": theme["prompt"],
        "palette": issue_palette,
        "museums": museums,
        "count": len(ordered),
        "cover": ordered[0]["image"],
        "coverRatio": ordered[0]["ratio"],
        "coverTitle": ordered[0]["title"],
        "spreads": spreads_spec,
        "works": ordered,
    }
    print(f"  -> OK: {len(ordered)} works | museums={museums} | palette={issue_palette}")
    return issue


def save_issue_and_index(issue: dict):
    os.makedirs(ISSUES_DIR, exist_ok=True)
    out_path = os.path.join(ISSUES_DIR, f"{issue['date']}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(issue, f, ensure_ascii=False, indent=2)

    # Rebuild index.json sorted newest-first
    entries = []
    for fname in os.listdir(ISSUES_DIR):
        if not fname.endswith(".json"):
            continue
        d = json.load(open(os.path.join(ISSUES_DIR, fname), encoding="utf-8"))
        entries.append({
            "number": d["number"],
            "code": d["code"],
            "date": d["date"],
            "title": d["title"],
            "subtitle": d["subtitle"],
            "kicker": d["kicker"],
            "count": d["count"],
            "palette": d["palette"],
            "museums": d["museums"],
            "cover": d["cover"],
            "coverRatio": d.get("coverRatio", 0.78),
        })
    entries.sort(key=lambda x: x["date"], reverse=True)
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump({
            "name": "观止",
            "tagline": "每日审美期刊",
            "updatedAt": datetime.now(ZoneInfo("Asia/Tokyo")).isoformat(),
            "total": len(entries),
            "issues": entries,
        }, f, ensure_ascii=False, indent=2)


def load_used_ids() -> set:
    used = set()
    if not os.path.isdir(ISSUES_DIR):
        return used
    for fname in os.listdir(ISSUES_DIR):
        if fname.endswith(".json"):
            d = json.load(open(os.path.join(ISSUES_DIR, fname), encoding="utf-8"))
            for w in d.get("works", []):
                used.add(w["id"])
    return used


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed-14", action="store_true", help="Generate 14 launch issues ending today (JST)")
    parser.add_argument("--daily", action="store_true", help="Append today's new issue if absent")
    args = parser.parse_args()

    today_jst = datetime.now(ZoneInfo("Asia/Tokyo")).date()
    os.makedirs(ISSUES_DIR, exist_ok=True)

    if args.seed_14:
        used = set()
        total = len(LAUNCH_THEMES)
        for idx, theme in enumerate(LAUNCH_THEMES):
            issue_date = today_jst - timedelta(days=(total - 1 - idx))
            issue_num = idx + 1
            target = random.choice([10, 11, 12])
            issue = curate_single_issue(issue_num, issue_date.isoformat(), theme, used, target=target)
            save_issue_and_index(issue)
        print(f"\nDONE: Seeded {total} issues into {ISSUES_DIR}")
    elif args.daily:
        date_str = today_jst.isoformat()
        target_path = os.path.join(ISSUES_DIR, f"{date_str}.json")
        if os.path.exists(target_path):
            print(f"Issue {date_str} already exists. Skipping.")
            return
        index = json.load(open(INDEX_PATH, encoding="utf-8")) if os.path.exists(INDEX_PATH) else {"issues": []}
        next_num = (max((x["number"] for x in index["issues"]), default=0)) + 1
        existing_titles = {x["title"] for x in index["issues"]}
        fresh_pool = [t for t in DAILY_POOL if t["title"] not in existing_titles] or DAILY_POOL
        theme = random.choice(fresh_pool)
        used = load_used_ids()
        issue = curate_single_issue(next_num, date_str, theme, used, target=random.choice([10, 11, 12]))
        save_issue_and_index(issue)
        print(f"DONE: Appended {issue['code']} ({date_str}) — 《{issue['title']}》")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

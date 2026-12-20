#!/usr/bin/env python3
"""
Self-hosted merged icon library builder & updater for Egern / Surge / Quantumult X.

Merges 4 upstream icon libraries (lige47, KeLee, Qure, lodepuly) into 4 clean
top-level categories (no per-author directories), with purpose-based subfolders
inside apps & other:
  - flags/           国家与地区旗帜
  - foreign-apps/    国外应用 (ai / media / social / games / dev-cloud / finance-shop / tools)
  - cn-apps/         国内应用 (ai / media / social / games / dev-cloud / finance-shop / tools)
  - other/           其他     (proxy / airports / misc)

Usage:
  python3 icons/scripts/sync_icons.py
  python3 icons/scripts/sync_icons.py --upstream-dir /path/to/upstream
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

# ---------------------------------------------------------------------------
# Repository & Raw URL settings
# ---------------------------------------------------------------------------
REPO_OWNER = "magicdan3688"
REPO_NAME = "Egern"
REPO_BRANCH = "main"
ICONS_SUBDIR = "icons"
RAW_BASE = f"https://raw.githubusercontent.com/{REPO_OWNER}/{REPO_NAME}/{REPO_BRANCH}/{ICONS_SUBDIR}"

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

# Dedup priority order (lower index = higher priority)
SOURCE_PRIORITY = ["lige47", "kelee", "qure", "lodepuly"]

UPSTREAM_REPOS = {
    "lige_icon": "https://github.com/lige47/lige_icon.git",
    "QuanX-icon-rule": "https://github.com/lige47/QuanX-icon-rule.git",
    "IconResource": "https://github.com/luestr/IconResource.git",
    "Qure": "https://github.com/Koolson/Qure.git",
    "lodepuly_iconlibrary": "https://gitlab.com/lodepuly/iconlibrary.git",
}

# 4 top-level categories (strictly ordered for icons-all.json)
CATEGORIES = [
    ("flags", "icons-flags.json", "国家", "Countries & Regions"),
    ("foreign-apps", "icons-foreign-apps.json", "国外应用", "Foreign Apps"),
    ("cn-apps", "icons-cn-apps.json", "国内应用", "Chinese Apps"),
    ("other", "icons-other.json", "其他", "Proxy, Airports & Misc"),
]

# Sub-category ordering inside foreign-apps / cn-apps and other
APP_SUBS = ["ai", "media", "social", "games", "dev-cloud", "finance-shop", "tools"]
OTHER_SUBS = ["proxy", "airports", "misc"]

SUB_LABELS = {
    "ai": "AI 与大模型",
    "media": "影音与阅读",
    "social": "社交与社区",
    "games": "游戏与电竞",
    "dev-cloud": "开发、云与网盘",
    "finance-shop": "金融、支付与购物",
    "tools": "效率与日常工具",
    "proxy": "代理客户端与策略",
    "airports": "机场 Logo",
    "misc": "杂项与装饰",
}

# ---------------------------------------------------------------------------
# Top-level classification rules (flags / foreign-apps / cn-apps / other)
# ---------------------------------------------------------------------------

CJK_RE = re.compile(r"[\u4e00-\u9fff]")

QURE_FLAGS = {
    "africa_map", "america_map", "asia_map", "china_map", "europe_map",
    "la_map", "oceania_map", "united_states_map", "world_map", "area",
    "ar", "argentina", "au", "australia", "br", "brazil", "ca", "canada",
    "china", "cn", "de", "eg", "egypt", "eu", "european_union",
    "fi", "finland", "fr", "france", "germany", "hk", "hong_kong",
    "in", "india", "japan", "jp", "korea", "kr", "la", "macao",
    "malaysia", "mo", "my", "null_nation", "ph", "philippines",
    "pirate_nation", "ru", "russia", "sg", "singapore", "taiwan",
    "th", "thailand", "tr", "turkey", "tw", "ua", "uk", "ukraine",
    "un", "united_kingdom", "united_nations", "united_states", "us",
}

QURE_CN_APPS = {
    "alibaba", "bilibili", "iqiyi", "iqiyi&bilibili", "netease_music",
    "netease_music_unlock", "qq", "taobao", "wechat", "weibo",
    "wetv", "wetv_letter",
}

QURE_PROXY = {
    "quantumult_x", "qure", "direct", "proxy", "reject", "static", "available",
    "round_robin", "ssid", "ulb", "global", "domestic", "domesticmedia",
    "streamingse", "hkmtmedia", "auto", "streaming", "foreignmedia", "back",
    "streamingcn", "streaming!cn", "final", "hijacking", "advertising",
    "adwhite", "adblack", "blackhole", "bypass", "filter", "unlock",
    "bgp", "gia", "iepl", "iplc", "ssl", "wifi", "cellular", "server",
    "speedtest", "airport", "loop", "music_enhance",
}

QURE_AIRPORTS = {
    "amytelecom", "blinkload", "boslife", "catnet", "creamdata", "linkcube",
    "nfcloud", "renzhe", "sslinks", "tag", "aga", "aia", "cc", "hc",
}

QURE_MISC = {
    "frog", "star", "bamboo", "cat", "lambda", "panda", "bot", "daily",
    "dinosaur", "download", "drill", "flamingo", "heart", "lab", "lock",
    "luffy", "magic", "mickey", "mouse", "ox", "pig", "puzzle", "stack",
    "want_want", "vip", "rainbow", "ninja", "ryan", "apeach", "brown",
    "ring", "fries", "naiko", "game", "media", "ai", "cryptocurrency",
}

LIGE_CNSOFT_TO_FOREIGN = {
    "apple", "applefitness+", "appleintelligence", "applepodcasts", "appletv",
    "appstore", "duolingo", "ea", "goodnotes", "infuse", "jellyfin",
    "microsoft", "nike", "onedrive", "outlook", "pcloud", "pikpak", "siri",
    "steam", "teams", "testflight", "tmdb", "kfc", "mcdonalds",
}

LIGE_CNSOFT_TO_OTHER_PROXY = {"speedtest"}
LIGE_CNSOFT_TO_OTHER_MISC = {
    "dazhongpingqiu", "guangya", "lishinianlun", "lovekey", "niubizhushou",
    "pukoudaixiaoyuan", "shengshenghuozhu", "vista", "waixingren",
    "wangfeimaowfm", "xiangxiu", "yybx",
}

LIGE_PROXYSOFT_TO_OTHER_PROXY = {"tailscale", "sub", "bitznet"}
LIGE_PROXYSOFT_TO_OTHER_AIRPORTS = {"ppflight", "sharon", "datawave", "pigsec"}
LIGE_PROXYSOFT_TO_OTHER_MISC = {"fan", "smoothrase", "zeno"}

LIGE_PROXYSOFT_TO_CN = {"51chigua", "linuxdo", "nodeseek", "v2ex", "manus", "omofun"}

LIGE_05ICON_PROXY = {
    "ad", "blacklist", "chaxun", "direct", "doudi", "fuzai", "ip", "jichang",
    "lightning", "liuliang", "proxy", "quanqiu", "rocket", "wangluo",
    "xunhuan", "zhuanyi",
}

KELEE_CN_ASCII = {
    "12306", "1919", "5eplay", "b612咔叽", "cc直播", "digitalheartbeat",
    "dj多多", "dlabel云标签", "dreame", "ecovacs home", "followrss",
    "foodie", "keep", "kimi", "kook", "okok", "oopz", "picooc", "qq",
    "roborock", "rqrun", "soul", "taptap", "uki", "vvebo", "wps", "yy",
    "zaker", "deepseek", "feiniufnos", "fileball", "senplayer", "vidhub",
    "xmind", "cubox", "stay",
}

KELEE_OTHER_PROXY = {
    "loon", "1.1.1.1", "speedtest", "boxjs", "dns防泄露", "httpdns",
    "节点检测工具", "script-hub", "sub-store", "广告拦截", "远程资源转换器",
    "腾讯广告", "字节跳动广告",
}

# ---------------------------------------------------------------------------
# App sub-category rules (ai / media / social / games / dev-cloud / finance-shop / tools)
# ---------------------------------------------------------------------------

APP_SUB_EXACT: dict[str, str] = {
    # ai
    "chatgpt": "ai", "chatgpt-green": "ai", "chatgpt4.0": "ai", "claude": "ai",
    "gemini": "ai", "google gemini": "ai", "copilot": "ai", "microsoft copilot": "ai",
    "deepseek": "ai", "grok": "ai", "perplexity": "ai", "kimi": "ai",
    "mistral ai": "ai", "cursor": "ai", "manus": "ai", "suno": "ai", "dola": "ai",
    "appleintelligence": "ai", "海螺ai": "ai", "通义": "ai", "智谱清言": "ai",
    "muse": "ai", "openminds": "ai",

    # media
    "max": "media", "tvb": "media", "fox": "media", "pbs": "media", "nbc": "media",
    "itv": "media", "all4": "media", "my5": "media", "viu": "media", "viutv": "media",
    "wetv": "media", "wetv_letter": "media", "tubi": "media", "hulu": "media",
    "dazn": "media", "starz": "media", "star+": "media", "nowe": "media",
    "nowplayer": "media", "litv": "media", "linetv": "media", "friday": "media",
    "fubotv": "media", "kktv": "media", "kkbox": "media", "joox": "media",
    "tidal": "media", "deezer": "media", "pandora": "media", "peacock": "media",
    "paramount": "media", "paramount+": "media", "discovery+": "media",
    "espn+": "media", "nba": "media", "f1": "media", "vimeo": "media",
    "niconico": "media", "bahamut": "media", "bahamute": "media", "abematv": "media",
    "afreecatv": "media", "encoretvb": "media", "mytv_super": "media",
    "sling_tv": "media", "tvbanywhere": "media", "5itv": "media", "pornhub": "media",
    "exhentai": "media", "wyy": "media", "yy": "media", "omofun": "media",
    "vidhub": "media", "vidora": "media", "filmix": "media", "fileball": "media",
    "infuse": "media", "infuse_7": "media", "senplayer": "media", "reflix": "media",
    "rex": "media", "forward": "media", "jellyfin": "media", "plex": "media",
    "emby": "media", "tmdb": "media", "trakt": "media", "tubemax": "media",
    "reelshort": "media", "audiomack": "media", "damai": "media", "大麦": "media",
    "maoyan": "media", "taopiaopiao": "media", "淘票票": "media", "摩天轮": "media",
    "纷玩岛": "media", "djmusic": "media", "dj多多": "media", "pear": "media",
    "aqiyi": "media", "minibili": "media", "woniu4k": "media", "hamhub": "media",
    "tangxinvlog": "media", "yealico": "media", "bookpedia": "media",
    "acfun": "media", "qidian": "media", "ximalaya": "media", "himalaya": "media",
    "xiaoyuzhou": "media", "qingtingfm": "media", "lanrentingshu": "media",
    "fanqiexiaoshuo": "media", "hongguoduanju": "media", "hanxiaoquan": "media",
    "renrenzhuiju": "media", "nanguadianying": "media", "fengxingshipin": "media",
    "leshishipin": "media", "mangguotv": "media", "migushipin": "media",
    "youkushipin": "media", "tengxunshipin": "media", "tengxuntiyu": "media",
    "aiqiyitiyu": "media", "douyuzhibo": "media", "huyazhibo": "media",
    "kuaishou": "media", "pipixia": "media", "zuiyou": "media",
    "qishuiyinyue": "media", "bodianyinyue": "media", "kugou": "media",
    "kuwomusic": "media", "xiaohuanrodelplayer": "media", "18akmanhua": "media",
    "manxiaosihanman": "media", "51chigua": "media", "sofascore": "media",
    "dongqiudi": "media", "直播吧": "media", "每日赛车": "media", "bbc": "media",
    "bbc_iplayer": "media", "apple_news": "media", "prime video": "media",
    "漫客栈": "media", "腾讯动漫": "media", "韩小圈": "media", "网易新闻": "media",
    "凤凰新闻": "media", "jinritoutiao": "media", "zaker": "media",

    # social
    "x": "social", "qq": "social", "tt": "social", "line": "social",
    "soul": "social", "uki": "social", "elk": "social", "kook": "social",
    "oopz": "social", "dcard": "social", "v2ex": "social", "vvebo": "social",
    "linuxdo": "social", "nodeseek": "social", "nodeloc": "social",
    "clubhouse": "social", "slack": "social", "teams": "social",
    "signal": "social", "kakao": "social", "kakaotalk": "social",
    "talkatone": "social", "wetalk": "social", "pingme": "social",
    "turrit": "social", "nagram": "social", "nicegram": "social",
    "swiftgram": "social", "truth-social": "social", "bluesky": "social",
    "blueskysocial": "social", "threads": "social", "pinterest": "social",
    "pixiv": "social", "tumblr": "social", "linkedin": "social",
    "meta": "social", "dingding": "social", "douban": "social",
    "zhihu": "social", "weibo": "social", "wechat": "social",
    "xiaohongshu": "social", "baidutieba": "social", "52pojie": "social",
    "kuancoolapk": "social", "ithome": "social", "威锋": "social",
    "虎扑": "social", "贴吧": "social", "知乎": "social", "豆瓣": "social",
    "微博": "social", "微信": "social", "小红书": "social", "脉脉": "social",
    "陌陌": "social", "他趣": "social", "比心": "social", "知识星球": "social",
    "微脉圈": "social", "半次元": "social", "堆糖": "social", "触站": "social",
    "萌娘百科": "social", "飞客": "social", "酷安": "social", "it之家": "social",
    "最右": "social", "皮皮虾": "social", "yy语音": "social",

    # games
    "ea": "games", "lol": "games", "steam": "games", "epic": "games",
    "epic_games": "games", "playstation": "games", "xbox": "games",
    "nintendo": "games", "switch": "games", "ubisoft": "games",
    "roblox": "games", "ingress": "games", "league_of_legends": "games",
    "taptap": "games", "5eplay": "games", "zhangshanglol": "games",
    "wanmeishijiedianjing": "games", "小黑盒": "games", "米游社": "games",
    "库街区": "games", "王者营地": "games", "和平营地": "games",
    "网易大神": "games", "推栏": "games", "剑网三无界": "games",
    "完美世界电竞": "games", "掌上英雄联盟": "games", "掌上无畏契约": "games",
    "掌上穿越火线": "games",

    # dev-cloud
    "115": "dev-cloud", "123": "dev-cloud", "189": "dev-cloud",
    "github": "dev-cloud", "github_letter": "dev-cloud", "docker": "dev-cloud",
    "cloudflare": "dev-cloud", "azure": "dev-cloud", "oracle": "dev-cloud",
    "googlecloud": "dev-cloud", "alicloud": "dev-cloud", "equinix": "dev-cloud",
    "arista": "dev-cloud", "cisco": "dev-cloud", "proxmox": "dev-cloud",
    "debian": "dev-cloud", "ubuntu": "dev-cloud", "xterm256": "dev-cloud",
    "banwagong": "dev-cloud", "greencloud": "dev-cloud", "legendvps": "dev-cloud",
    "racknerd": "dev-cloud", "raksmart": "dev-cloud", "vmiss": "dev-cloud",
    "feiniufnos": "dev-cloud", "alist": "dev-cloud", "openlist": "dev-cloud",
    "clouddrive2": "dev-cloud", "alidrive": "dev-cloud", "baidunetdisk": "dev-cloud",
    "onedrive": "dev-cloud", "icloud": "dev-cloud", "google_drive": "dev-cloud",
    "googledrive": "dev-cloud", "googleone": "dev-cloud", "dropbox": "dev-cloud",
    "mega": "dev-cloud", "pcloud": "dev-cloud", "pikpak": "dev-cloud",
    "filen": "dev-cloud", "terabox": "dev-cloud", "jianguoyun": "dev-cloud",
    "quark": "dev-cloud", "xunlei": "dev-cloud", "chinamobilemcloud": "dev-cloud",
    "chinaunicomcloud": "dev-cloud", "1password": "dev-cloud",
    "enpass password manager": "dev-cloud", "proton pass": "dev-cloud",
    "proton drive": "dev-cloud", "proton vpn": "dev-cloud", "figma": "dev-cloud",
    "lcsign": "dev-cloud", "cydia": "dev-cloud", "爱思助手": "dev-cloud",
    "爱啪思道": "dev-cloud", "迅雷": "dev-cloud", "夸克": "dev-cloud",
    "百度网盘": "dev-cloud", "阿里云盘": "dev-cloud", "123云盘": "dev-cloud",
    "中国移动云盘": "dev-cloud", "比特球云盘": "dev-cloud", "向日葵": "dev-cloud",

    # finance-shop
    "bian": "finance-shop", "okx": "finance-shop", "bybit": "finance-shop",
    "bitget": "finance-shop", "coinbase": "finance-shop", "kraken": "finance-shop",
    "gateio": "finance-shop", "huobi": "finance-shop", "mexc": "finance-shop",
    "bitcoin": "finance-shop", "ether": "finance-shop", "usdt": "finance-shop",
    "gnosis": "finance-shop", "backpack": "finance-shop", "onekey": "finance-shop",
    "polymarket": "finance-shop", "paypal": "finance-shop", "stripe": "finance-shop",
    "wise": "finance-shop", "alipay": "finance-shop", "yunshanfu": "finance-shop",
    "redotpay": "finance-shop", "googlepay": "finance-shop", "googleadsense": "finance-shop",
    "hsbc": "finance-shop", "n26": "finance-shop", "capitalone": "finance-shop",
    "longbridge": "finance-shop", "dongfangcaifu": "finance-shop",
    "xueqiu": "finance-shop", "zhaoshangyinhang": "finance-shop",
    "zhangshangshenghuo": "finance-shop", "amazon": "finance-shop",
    "alibaba": "finance-shop", "taobao": "finance-shop", "taobaoshangou": "finance-shop",
    "jingdong": "finance-shop", "pinduoduo": "finance-shop", "xianyu": "finance-shop",
    "dewu": "finance-shop", "shihuo": "finance-shop", "nike": "finance-shop",
    "shop": "finance-shop", "meituan": "finance-shop", "kfc": "finance-shop",
    "mcdonalds": "finance-shop", "1919": "finance-shop", "paga": "finance-shop",
    "msx": "finance-shop", "bagel": "finance-shop", "支付宝": "finance-shop",
    "云闪付": "finance-shop", "淘宝": "finance-shop", "京东": "finance-shop",
    "京东金融": "finance-shop", "京东外卖": "finance-shop", "拼多多": "finance-shop",
    "闲鱼": "finance-shop", "得物": "finance-shop", "转转": "finance-shop",
    "微店": "finance-shop", "盒马": "finance-shop", "沃尔玛": "finance-shop",
    "朴朴超市": "finance-shop", "叮咚买菜": "finance-shop", "小象买菜": "finance-shop",
    "美团外卖": "finance-shop", "饿了么": "finance-shop", "瑞幸咖啡": "finance-shop",
    "什么值得买": "finance-shop", "省钱快报": "finance-shop", "粉象生活": "finance-shop",
    "雪球": "finance-shop", "新浪财经": "finance-shop", "华尔街见闻": "finance-shop",
    "金十数据": "finance-shop", "财联社": "finance-shop", "财新": "finance-shop",
    "caixin": "finance-shop", "wind金融终端": "finance-shop", "随手记": "finance-shop",
    "挖财记账": "finance-shop", "中国人保": "finance-shop", "收银通商户端": "finance-shop",
    "小店掌柜": "finance-shop", "天猫校园": "finance-shop", "小蚕霸王餐": "finance-shop",
    "爱企查": "finance-shop", "启信宝": "finance-shop", "风鸟": "finance-shop",
    "zhongguoticai": "finance-shop", "jingcai": "finance-shop",
}

APP_SUB_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("ai", ("chatgpt", "openai", "claude", "gemini", "copilot", "deepseek", "grok", "perplexity", "mistral", "appleintelligence")),
    ("media", (
        "youtube", "netflix", "disney", "hbo", "spotify", "tiktok", "twitch",
        "bilibili", "iqiyi", "aiqiyi", "youku", "emby", "plex", "infuse",
        "appletv", "apple_tv", "apple_music", "applepodcasts", "primevideo",
        "prime_video", "netease_music", "qq音乐", "网易云", "酷狗", "酷我",
        "汽水音乐", "波点音乐", "视频", "电影", "电视", "剧场", "短剧", "追剧",
        "直播", "斗鱼", "虎牙", "芒果", "哔哩", "爱奇艺", "优酷", "喜马拉雅",
        "蜻蜓", "猫耳", "小宇宙", "听书", "畅听", "小说", "漫画", "读书", "看书",
        "k歌", "唱吧", "配音", "铃声", "播放器", "投屏", "央视频", "阅读", "快手",
        "阅友", "掌阅", "帆书", "书旗", "七猫", "起点", "番茄", "纵横", "得间",
    )),
    ("social", (
        "telegram", "whatsapp", "discord", "instagram", "facebook", "twitter",
        "reddit", "wechat", "weibo", "xiaohongshu", "zhihu", "douban", "tieba",
        "swiftgram", "nicegram", "kakaotalk", "linkedin", "bluesky", "clubhouse",
        "微信", "微博", "小红书", "知乎", "豆瓣", "贴吧", "虎扑",
    )),
    ("games", (
        "steam", "epic", "playstation", "xbox", "nintendo", "ubisoft", "roblox",
        "电竞", "游戏", "营地", "英雄联盟", "无畏契约", "穿越火线", "剑网",
    )),
    ("dev-cloud", (
        "adobe", "github", "gitlab", "docker", "cloudflare", "azure", "oracle",
        "cloud", "drive", "网盘", "云盘", "alist", "nas", "proxmox", "vps",
        "debian", "ubuntu", "1password", "enpass", "figma", "webdav",
    )),
    ("finance-shop", (
        "paypal", "alipay", "stripe", "wise", "bank", "银行", "金融", "财经",
        "证券", "基金", "记账", "支付", "闪付", "crypto", "bitcoin", "usdt",
        "amazon", "taobao", "jingdong", "pinduoduo", "meituan", "外卖", "买菜",
        "超市", "购物", "商城", "优惠", "省钱",
    )),
]


def normalize_key(name: str) -> str:
    k = name.strip()
    if k.lower().endswith(".png"):
        k = k[:-4]
    k = re.sub(r"(\([^)]*\))+$", "", k)
    k = re.sub(r"\(\(\d+$", "", k)
    k = re.sub(r"_\d+$", "", k)
    return k.strip().lower()


def classify_app_sub(raw_lower: str, norm: str) -> str:
    for cand in (raw_lower, norm):
        if cand in APP_SUB_EXACT:
            return APP_SUB_EXACT[cand]
    for sub, keywords in APP_SUB_KEYWORDS:
        for kw in keywords:
            if kw in raw_lower or kw in norm:
                return sub
    return "tools"


def classify_icon(source: str, rel_dir: str, name: str) -> tuple[str, str]:
    """Return (top_category, sub_category). sub_category is '' for flags."""
    raw_lower = name.strip().removesuffix(".png").removesuffix(".PNG").lower()
    norm = normalize_key(name)

    # 1. lodepuly -> flags
    if source == "lodepuly":
        return "flags", ""

    # 2. lige47
    if source == "lige47":
        if rel_dir == "icon/01Country":
            return "flags", ""
        if rel_dir == "icon/02ProxySoftLogo":
            return "other", "proxy"
        if rel_dir == "icon/06jichang":
            return "other", "airports"
        if rel_dir == "icon/05icon":
            if raw_lower in LIGE_05ICON_PROXY or norm in LIGE_05ICON_PROXY:
                return "other", "proxy"
            return "other", "misc"
        if rel_dir == "icon":
            return "other", "misc"
        if rel_dir == "icon/03CNSoft":
            if raw_lower in LIGE_CNSOFT_TO_OTHER_PROXY or norm in LIGE_CNSOFT_TO_OTHER_PROXY:
                return "other", "proxy"
            if raw_lower in LIGE_CNSOFT_TO_OTHER_MISC or norm in LIGE_CNSOFT_TO_OTHER_MISC:
                return "other", "misc"
            if raw_lower in LIGE_CNSOFT_TO_FOREIGN or norm in LIGE_CNSOFT_TO_FOREIGN:
                return "foreign-apps", classify_app_sub(raw_lower, norm)
            return "cn-apps", classify_app_sub(raw_lower, norm)
        if rel_dir == "icon/04ProxySoft":
            if raw_lower in LIGE_PROXYSOFT_TO_OTHER_PROXY or norm in LIGE_PROXYSOFT_TO_OTHER_PROXY:
                return "other", "proxy"
            if raw_lower in LIGE_PROXYSOFT_TO_OTHER_AIRPORTS or norm in LIGE_PROXYSOFT_TO_OTHER_AIRPORTS:
                return "other", "airports"
            if raw_lower in LIGE_PROXYSOFT_TO_OTHER_MISC or norm in LIGE_PROXYSOFT_TO_OTHER_MISC:
                return "other", "misc"
            if raw_lower in LIGE_PROXYSOFT_TO_CN or norm in LIGE_PROXYSOFT_TO_CN:
                return "cn-apps", classify_app_sub(raw_lower, norm)
            return "foreign-apps", classify_app_sub(raw_lower, norm)
        return "other", "misc"

    # 3. kelee
    if source == "kelee":
        if raw_lower in KELEE_OTHER_PROXY or norm in KELEE_OTHER_PROXY:
            return "other", "proxy"
        if rel_dir in ("Other_icon/120px", "Website_icon/120px"):
            return "other", "misc"
        if raw_lower == "javascript转换器":
            return "other", "misc"
        if raw_lower in KELEE_CN_ASCII or norm in KELEE_CN_ASCII:
            return "cn-apps", classify_app_sub(raw_lower, norm)
        if CJK_RE.search(name):
            if raw_lower in ("必应", "pdf点睛"):
                return "foreign-apps", classify_app_sub(raw_lower, norm)
            return "cn-apps", classify_app_sub(raw_lower, norm)
        return "foreign-apps", classify_app_sub(raw_lower, norm)

    # 4. qure
    if source == "qure":
        if raw_lower in QURE_FLAGS or norm in QURE_FLAGS:
            return "flags", ""
        if raw_lower in QURE_PROXY or norm in QURE_PROXY:
            return "other", "proxy"
        if raw_lower in QURE_AIRPORTS or norm in QURE_AIRPORTS:
            return "other", "airports"
        if raw_lower in QURE_MISC or norm in QURE_MISC:
            return "other", "misc"
        if raw_lower in QURE_CN_APPS or norm in QURE_CN_APPS:
            return "cn-apps", classify_app_sub(raw_lower, norm)
        return "foreign-apps", classify_app_sub(raw_lower, norm)

    return "other", "misc"


# ---------------------------------------------------------------------------
# Upstream resolution & PNG conversion
# ---------------------------------------------------------------------------

def ensure_upstream_repos(upstream_dir: Path) -> None:
    upstream_dir.mkdir(parents=True, exist_ok=True)
    for folder, repo_url in UPSTREAM_REPOS.items():
        target = upstream_dir / folder
        if target.exists():
            print(f"[reuse] {folder}")
            continue
        print(f"[clone] {repo_url} -> {target}")
        subprocess.run(
            ["git", "clone", "--depth", "1", repo_url, str(target)],
            check=True,
        )


def resolve_local_file(upstream_dir: Path, source: str, url: str) -> tuple[Path, str]:
    u = urlparse(url)
    parts = [unquote(p) for p in u.path.strip("/").split("/")]
    if source == "lige47":
        rel_parts = parts[3:]
        p = upstream_dir / "QuanX-icon-rule" / Path(*rel_parts)
        if not p.exists():
            p = upstream_dir / "lige_icon" / Path(*rel_parts)
        return p, "/".join(rel_parts[:-1])
    if source == "kelee":
        rel_parts = parts[3:]
        return upstream_dir / "IconResource" / Path(*rel_parts), "/".join(rel_parts[:-1])
    if source == "qure":
        rel_parts = parts[3:]
        return upstream_dir / "Qure" / Path(*rel_parts), "/".join(rel_parts[:-1])
    if source == "lodepuly":
        idx = parts.index("main")
        rel_parts = parts[idx + 1 :]
        return upstream_dir / "lodepuly_iconlibrary" / Path(*rel_parts), "/".join(rel_parts[:-1])
    raise ValueError(f"Unknown source: {source}")


def copy_as_valid_png(src_file: Path, dst_file: Path) -> tuple[bool, str]:
    dst_file.parent.mkdir(parents=True, exist_ok=True)
    data = src_file.read_bytes()
    converted = False

    if data.startswith(PNG_MAGIC):
        dst_file.write_bytes(data)
    else:
        converted = True
        try:
            from PIL import Image  # type: ignore

            with Image.open(src_file) as im:
                im.save(dst_file, format="PNG")
        except ImportError:
            subprocess.run(
                ["sips", "-s", "format", "png", str(src_file), "--out", str(dst_file)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

    out_bytes = dst_file.read_bytes()
    if not out_bytes.startswith(PNG_MAGIC):
        raise RuntimeError(f"Failed to produce valid PNG: {dst_file}")
    return converted, hashlib.sha256(out_bytes).hexdigest()


def build_raw_url(cat_id: str, sub_id: str, filename: str) -> str:
    segs = [RAW_BASE, quote(cat_id, safe="")]
    if sub_id:
        segs.append(quote(sub_id, safe=""))
    segs.append(quote(filename, safe=""))
    return "/".join(segs)


def write_json(path: Path, name: str, description: str, icons: list[dict]) -> None:
    payload = {
        "name": name,
        "description": description,
        "icons": icons,
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def generate_readme(
    icons_dir: Path,
    all_count: int,
    cat_counts: dict[str, int],
    sub_counts: dict[tuple[str, str], int],
    source_counts: Counter,
) -> None:
    lines = [
        "# 自建聚合图标库（Self-Hosted Icon Library）",
        "",
        "聚合整理自 4 个常用代理图标库，**所有 PNG 文件均自托管在本仓库**，所有 JSON 索引均指向本仓库 GitHub Raw 地址，不依赖上游外链。",
        "",
        f"- **图标总数**：`{all_count}` 个（已去重并通过 PNG 魔数校验，文件与 JSON 一一对应）",
        "- **分类方式**：顶层分为 **国家 / 国外应用 / 国内应用 / 其他** 四大类，不再按原作者分目录；应用与其他目录内部再按用途（`ai` / `media` / `social` / `games` / `dev-cloud` / `finance-shop` / `tools` 等）细分",
        "",
        "## JSON 订阅链接（可直接导入 Egern / Surge / Quantumult X）",
        "",
        "| 分类 | 目录 | 图标数 | JSON 订阅链接 |",
        "|---|---|---:|---|",
        f"| **全部合集（按四大类及子类排序）** | `./` | {all_count} | `{RAW_BASE}/icons-all.json` |",
    ]

    for cat_id, jname, cn, _en in CATEGORIES:
        cnt = cat_counts.get(cat_id, 0)
        lines.append(f"| {cn} | `{cat_id}/` | {cnt} | `{RAW_BASE}/{jname}` |")

    lines.extend([
        "",
        "## 目录结构与子类统计",
        "",
        "```text",
        f"icons/",
        f"├── flags/                  # 国家与地区旗帜 ({cat_counts.get('flags', 0)})",
        f"├── foreign-apps/           # 国外应用 ({cat_counts.get('foreign-apps', 0)})",
    ])
    for i, s in enumerate(APP_SUBS):
        branch = "└──" if i == len(APP_SUBS) - 1 else "├──"
        lines.append(f"│   {branch} {s:13s}      # {SUB_LABELS[s]} ({sub_counts.get(('foreign-apps', s), 0)})")
    lines.append(f"├── cn-apps/                # 国内应用 ({cat_counts.get('cn-apps', 0)})")
    for i, s in enumerate(APP_SUBS):
        branch = "└──" if i == len(APP_SUBS) - 1 else "├──"
        lines.append(f"│   {branch} {s:13s}      # {SUB_LABELS[s]} ({sub_counts.get(('cn-apps', s), 0)})")
    lines.append(f"├── other/                  # 其他 ({cat_counts.get('other', 0)})")
    for i, s in enumerate(OTHER_SUBS):
        branch = "└──" if i == len(OTHER_SUBS) - 1 else "├──"
        lines.append(f"│   {branch} {s:13s}      # {SUB_LABELS[s]} ({sub_counts.get(('other', s), 0)})")
    lines.extend([
        "├── icons-all.json          # 全量合集",
        "├── icons-flags.json        # 国家",
        "├── icons-foreign-apps.json # 国外应用",
        "├── icons-cn-apps.json      # 国内应用",
        "├── icons-other.json        # 其他",
        "└── scripts/                # 自动同步脚本",
        "```",
        "",
        "## 上游来源与致谢",
        "",
        "本目录仅做镜像自托管与分类整理，图标版权归各原作者所有（重名优先级：`lige47 > KeLee > Qure > lodepuly`）：",
        "",
        "| 来源 | 仓库 | 最终收录数 |",
        "|---|---|---:|",
        f"| lige47（离歌） | https://github.com/lige47/lige_icon | {source_counts['lige47']} |",
        f"| KeLee（可莉 / luestr） | https://github.com/luestr/IconResource | {source_counts['kelee']} |",
        f"| Qure（Koolson） | https://github.com/Koolson/Qure | {source_counts['qure']} |",
        f"| lodepuly（彩色静态旗帜） | https://gitlab.com/lodepuly/iconlibrary | {source_counts['lodepuly']} |",
        f"| 自定义补充 (`icons/custom/`) | 本仓库自维护 | {source_counts['custom']} |",
        "",
        "## 自动同步",
        "",
        "- 已配置 GitHub Actions（`.github/workflows/sync-icons.yml`），每月 1 日自动拉取上游更新，也支持在 Actions 页面随时手动 `Run workflow`。",
        "- 本地运行：`python3 icons/scripts/sync_icons.py`",
        "",
    ])

    (icons_dir / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync and build 4-category icon library with purpose subfolders.")
    parser.add_argument(
        "--upstream-dir",
        type=Path,
        default=None,
        help="Optional directory with already-cloned upstream repos.",
    )
    parser.add_argument(
        "--icons-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Target icons directory (defaults to repo's icons/).",
    )
    args = parser.parse_args()

    icons_dir: Path = args.icons_dir.resolve()
    icons_dir.mkdir(parents=True, exist_ok=True)

    tmp_ctx = None
    if args.upstream_dir is not None:
        upstream_dir = args.upstream_dir.resolve()
        ensure_upstream_repos(upstream_dir)
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="icon-sync-")
        upstream_dir = Path(tmp_ctx.name)
        ensure_upstream_repos(upstream_dir)

    try:
        # Clean all existing category folders & JSONs (preserve scripts/ and custom/)
        for child in icons_dir.iterdir():
            if child.is_dir() and child.name not in ("scripts", "custom"):
                shutil.rmtree(child)
        for old_json in icons_dir.glob("icons-*.json"):
            old_json.unlink()

        manifest_sources = [
            ("lige47", upstream_dir / "lige_icon/ligeicon.json"),
            ("kelee", upstream_dir / "IconResource/KeLee_icon.json"),
            ("qure", upstream_dir / "Qure/Other/QureColor.json"),
            ("lodepuly", upstream_dir / "lodepuly_iconlibrary/Flag_icon/ColorfulStaticFlag.json"),
        ]

        seen_names: set[str] = set()
        seen_shas: set[str] = set()
        seen_dir_filenames: set[tuple[str, str, str]] = set()

        kept_entries: list[dict] = []
        by_cat: dict[str, list[dict]] = defaultdict(list)
        sub_counts: Counter = Counter()
        source_counts: Counter = Counter()
        converted_files: list[str] = []
        missing_files: list[str] = []
        dup_stats: Counter = Counter()

        # 0. Ingest custom icons first (highest priority, preserved across syncs)
        custom_dir = icons_dir / "custom"
        if custom_dir.exists():
            valid_cats = {cid for cid, _, _, _ in CATEGORIES}
            for src_file in sorted(custom_dir.rglob("*.png")):
                rel_parts = src_file.relative_to(custom_dir).parts
                if len(rel_parts) == 2 and rel_parts[0] in valid_cats:
                    cat_id, sub_id = rel_parts[0], ""
                elif len(rel_parts) == 3 and rel_parts[0] in valid_cats:
                    cat_id, sub_id = rel_parts[0], rel_parts[1]
                else:
                    print(f"[WARN] Skip custom icon with unexpected path: {src_file}")
                    continue

                clean_name = src_file.stem
                out_filename = src_file.name
                dst_dir = icons_dir / cat_id / sub_id if sub_id else icons_dir / cat_id
                dst_file = dst_dir / out_filename
                was_converted, sha256 = copy_as_valid_png(src_file, dst_file)
                if was_converted:
                    rel_converted = f"{cat_id}/{sub_id}/{out_filename}" if sub_id else f"{cat_id}/{out_filename}"
                    converted_files.append(rel_converted)

                seen_names.add(clean_name.lower())
                seen_shas.add(sha256)
                seen_dir_filenames.add((cat_id, sub_id, out_filename.lower()))

                entry = {
                    "name": clean_name,
                    "url": build_raw_url(cat_id, sub_id, out_filename),
                    "category": cat_id,
                    "sub": sub_id,
                    "source": "custom",
                }
                kept_entries.append(entry)
                by_cat[cat_id].append(entry)
                sub_counts[(cat_id, sub_id)] += 1
                source_counts["custom"] += 1

        for source, json_path in manifest_sources:
            data = json.loads(json_path.read_text(encoding="utf-8"))
            for item in data.get("icons", []):
                raw_name = item["name"].strip()
                clean_name = raw_name[:-4] if (source == "qure" and raw_name.lower().endswith(".png")) else raw_name

                src_file, rel_dir = resolve_local_file(upstream_dir, source, item["url"])
                if not src_file.exists():
                    missing_files.append(f"{source}:{raw_name} ({src_file})")
                    continue

                nk = clean_name.lower()
                if nk in seen_names:
                    dup_stats["name"] += 1
                    continue

                cat_id, sub_id = classify_icon(source, rel_dir, clean_name)

                # Resolve filename safely (avoid case-insensitive collision in same folder)
                out_filename = src_file.name
                if (cat_id, sub_id, out_filename.lower()) in seen_dir_filenames:
                    stem = Path(out_filename).stem
                    suffix = Path(out_filename).suffix
                    idx = 2
                    out_filename = f"{stem}_{idx}{suffix}"
                    while (cat_id, sub_id, out_filename.lower()) in seen_dir_filenames:
                        idx += 1
                        out_filename = f"{stem}_{idx}{suffix}"

                dst_dir = icons_dir / cat_id / sub_id if sub_id else icons_dir / cat_id
                dst_file = dst_dir / out_filename
                was_converted, sha256 = copy_as_valid_png(src_file, dst_file)

                if sha256 in seen_shas:
                    dst_file.unlink()
                    dup_stats["sha256"] += 1
                    continue

                if was_converted:
                    rel_converted = f"{cat_id}/{sub_id}/{out_filename}" if sub_id else f"{cat_id}/{out_filename}"
                    converted_files.append(rel_converted)

                seen_names.add(nk)
                seen_shas.add(sha256)
                seen_dir_filenames.add((cat_id, sub_id, out_filename.lower()))

                entry = {
                    "name": clean_name,
                    "url": build_raw_url(cat_id, sub_id, out_filename),
                    "category": cat_id,
                    "sub": sub_id,
                    "source": source,
                }
                kept_entries.append(entry)
                by_cat[cat_id].append(entry)
                sub_counts[(cat_id, sub_id)] += 1
                source_counts[source] += 1

        if missing_files:
            print(f"[WARN] Missing {len(missing_files)} files")

        cat_rank = {cid: idx for idx, (cid, _, _, _) in enumerate(CATEGORIES)}
        sub_rank = {s: idx for idx, s in enumerate([""] + APP_SUBS + OTHER_SUBS)}

        def sort_key(e: dict) -> tuple[int, int, str]:
            return (cat_rank[e["category"]], sub_rank.get(e["sub"], 99), e["name"].lower())

        # Write 4 category JSONs (ordered by sub-category, then alphabetical)
        cat_counts: dict[str, int] = {}
        for cat_id, jname, cn, en in CATEGORIES:
            items = sorted(by_cat.get(cat_id, []), key=sort_key)
            write_json(
                icons_dir / jname,
                name=f"自建图标库 - {cn}",
                description=f"{cn} ({en}) | 自托管于 {REPO_OWNER}/{REPO_NAME}",
                icons=[{"name": e["name"], "url": e["url"]} for e in items],
            )
            cat_counts[cat_id] = len(items)

        # Write icons-all.json (ordered by major category -> sub-category -> name)
        all_sorted = sorted(kept_entries, key=sort_key)
        write_json(
            icons_dir / "icons-all.json",
            name="自建聚合图标库（全量）",
            description=f"国家 / 国外应用 / 国内应用 / 其他，自托管于 {REPO_OWNER}/{REPO_NAME}",
            icons=[{"name": e["name"], "url": e["url"]} for e in all_sorted],
        )

        # Write README.md
        generate_readme(
            icons_dir=icons_dir,
            all_count=len(all_sorted),
            cat_counts=cat_counts,
            sub_counts=sub_counts,
            source_counts=source_counts,
        )

        print("\n=== Build Summary ===")
        print(f"Total icons (files == JSON) : {len(all_sorted)}")
        print(f"Deduplicated                : {dup_stats['name']} name dups + {dup_stats['sha256']} sha256 dups")
        print(f"Converted to PNG            : {len(converted_files)} {converted_files}")
        for cat_id, jname, cn, _ in CATEGORIES:
            print(f"  {cat_id:14s} | {cat_counts[cat_id]:4d} | {cn} ({jname})")
            subs = APP_SUBS if cat_id in ("foreign-apps", "cn-apps") else (OTHER_SUBS if cat_id == "other" else [])
            for s in subs:
                print(f"    - {s:12s}: {sub_counts[(cat_id, s)]:4d}")
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


if __name__ == "__main__":
    main()

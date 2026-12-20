#!/usr/bin/env python3
"""
Self-hosted merged icon library builder & updater for Egern / Surge / Quantumult X.

Merges 4 upstream icon libraries into a unified, purpose-based directory structure
under `icons/` in this repository, validates/normalizes PNG files, deduplicates JSON
entries while keeping all source files intact for stable direct links, and generates
category JSON manifests + README.md.

Usage:
  # Clone upstream repos to a temp directory and sync:
  python3 icons/scripts/sync_icons.py

  # Reuse an existing local directory containing cloned upstream repos:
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

# Purpose-based categories (ordered)
CATEGORIES = [
    ("01-flags", "icons-flags.json", "国家与地区旗帜", "Flags & Regions"),
    ("02-proxy", "icons-proxy.json", "代理工具与策略", "Proxy Clients, Policies & Network"),
    ("03-airports", "icons-airports.json", "机场与节点服务", "Airports & Node Providers"),
    ("04-ai", "icons-ai.json", "AI 与大模型", "AI & LLM"),
    ("05-media", "icons-media.json", "影音、流媒体与音乐", "Media, Streaming, Music & Reading"),
    ("06-social", "icons-social.json", "社交、通讯与社区", "Social, Messaging & Forums"),
    ("07-games", "icons-games.json", "游戏与电竞平台", "Gaming & Esports"),
    ("08-dev-cloud", "icons-dev-cloud.json", "开发、云服务、网盘与主机", "Dev, Cloud, Storage & Hosting"),
    ("09-finance-shop", "icons-finance-shop.json", "金融、支付、加密与购物", "Finance, Payment, Crypto & Shopping"),
    ("10-apps", "icons-apps.json", "日常应用与效率工具", "Daily Apps, Productivity & Utilities"),
    ("11-misc", "icons-misc.json", "其他与装饰图标", "Misc & Decorative"),
]

CAT_META = {cid: (jname, cn, en) for cid, jname, cn, en in CATEGORIES}

# ---------------------------------------------------------------------------
# Purpose-based classification rules
# ---------------------------------------------------------------------------

# Exact lowercase normalized-name -> category overrides (highest priority after pure folders)
EXACT_CATEGORY: dict[str, str] = {
    # 01-flags (Qure flags, ISO codes & maps)
    "africa_map": "01-flags", "america_map": "01-flags", "asia_map": "01-flags",
    "china_map": "01-flags", "europe_map": "01-flags", "la_map": "01-flags",
    "oceania_map": "01-flags", "united_states_map": "01-flags", "world_map": "01-flags",
    "ar": "01-flags", "argentina": "01-flags", "au": "01-flags", "australia": "01-flags",
    "br": "01-flags", "brazil": "01-flags", "ca": "01-flags", "canada": "01-flags",
    "china": "01-flags", "cn": "01-flags", "de": "01-flags", "eg": "01-flags",
    "egypt": "01-flags", "eu": "01-flags", "european_union": "01-flags",
    "fi": "01-flags", "finland": "01-flags", "fr": "01-flags", "france": "01-flags",
    "germany": "01-flags", "hk": "01-flags", "hong_kong": "01-flags",
    "in": "01-flags", "india": "01-flags", "japan": "01-flags", "jp": "01-flags",
    "korea": "01-flags", "kr": "01-flags", "la": "01-flags", "macao": "01-flags",
    "malaysia": "01-flags", "mo": "01-flags", "my": "01-flags", "null_nation": "01-flags",
    "ph": "01-flags", "philippines": "01-flags", "pirate_nation": "01-flags",
    "ru": "01-flags", "russia": "01-flags", "sg": "01-flags", "singapore": "01-flags",
    "taiwan": "01-flags", "th": "01-flags", "thailand": "01-flags", "tr": "01-flags",
    "turkey": "01-flags", "tw": "01-flags", "ua": "01-flags", "uk": "01-flags",
    "ukraine": "01-flags", "un": "01-flags", "united_kingdom": "01-flags",
    "united_nations": "01-flags", "united_states": "01-flags", "us": "01-flags",
    "area": "01-flags",

    # 02-proxy (clients, policies, routing, DNS, adblock, speedtest)
    "quantumult_x": "02-proxy", "qure": "02-proxy", "loon": "02-proxy",
    "direct": "02-proxy", "proxy": "02-proxy", "reject": "02-proxy",
    "static": "02-proxy", "available": "02-proxy", "round_robin": "02-proxy",
    "ssid": "02-proxy", "ulb": "02-proxy", "global": "02-proxy",
    "domestic": "02-proxy", "final": "02-proxy", "auto": "02-proxy",
    "back": "02-proxy", "hijacking": "02-proxy", "advertising": "02-proxy",
    "adwhite": "02-proxy", "adblack": "02-proxy", "blackhole": "02-proxy",
    "bypass": "02-proxy", "filter": "02-proxy", "unlock": "02-proxy",
    "bgp": "02-proxy", "gia": "02-proxy", "iepl": "02-proxy", "iplc": "02-proxy",
    "ssl": "02-proxy", "wifi": "02-proxy", "cellular": "02-proxy",
    "server": "02-proxy", "speedtest": "02-proxy", "1.1.1.1": "02-proxy",
    "tailscale": "02-proxy", "proton vpn": "02-proxy", "sub-store": "02-proxy",
    "sub": "02-proxy", "boxjs": "02-proxy", "script-hub": "02-proxy",
    "dns防泄露": "02-proxy", "httpdns": "02-proxy", "节点检测工具": "02-proxy",
    "广告拦截": "02-proxy", "远程资源转换器": "02-proxy", "腾讯广告": "02-proxy",
    "字节跳动广告": "02-proxy", "ad": "02-proxy", "blacklist": "02-proxy",
    "doudi": "02-proxy", "fuzai": "02-proxy", "ip": "02-proxy",
    "liuliang": "02-proxy", "quanqiu": "02-proxy", "wangluo": "02-proxy",
    "xunhuan": "02-proxy", "zhuanyi": "02-proxy", "chaxun": "02-proxy",
    "rocket": "02-proxy", "lightning": "02-proxy", "loop": "02-proxy",
    "bitznet": "02-proxy", "airport": "02-proxy", "jichang": "02-proxy",

    # 03-airports (Qure airport icons)
    "amytelecom": "03-airports", "blinkload": "03-airports", "boslife": "03-airports",
    "catnet": "03-airports", "creamdata": "03-airports", "linkcube": "03-airports",
    "nfcloud": "03-airports", "renzhe": "03-airports", "sslinks": "03-airports",
    "tag": "03-airports", "aga": "03-airports", "aia": "03-airports",
    "cc": "03-airports", "hc": "03-airports", "ppflight": "03-airports",
    "sharon": "03-airports", "datawave": "03-airports", "pigsec": "03-airports",

    # 04-ai
    "ai": "04-ai", "chatgpt": "04-ai", "chatgpt-green": "04-ai", "chatgpt4.0": "04-ai",
    "claude": "04-ai", "gemini": "04-ai", "google gemini": "04-ai",
    "copilot": "04-ai", "microsoft copilot": "04-ai", "deepseek": "04-ai",
    "grok": "04-ai", "perplexity": "04-ai", "kimi": "04-ai", "mistral ai": "04-ai",
    "cursor": "04-ai", "manus": "04-ai", "suno": "04-ai", "dola": "04-ai",
    "appleintelligence": "04-ai", "海螺ai": "04-ai", "通义": "04-ai",
    "智谱清言": "04-ai", "muse": "04-ai", "openminds": "04-ai",

    # 05-media (streaming, video, music, podcasts, manga/novels)
    "max": "05-media", "tvb": "05-media", "fox": "05-media", "pbs": "05-media",
    "nbc": "05-media", "itv": "05-media", "all4": "05-media", "my5": "05-media",
    "viu": "05-media", "viutv": "05-media", "wetv": "05-media", "wetv_letter": "05-media",
    "tubi": "05-media", "hulu": "05-media", "dazn": "05-media", "starz": "05-media",
    "star+": "05-media", "nowe": "05-media", "nowplayer": "05-media", "litv": "05-media",
    "linetv": "05-media", "friday": "05-media", "fubotv": "05-media", "kktv": "05-media",
    "kkbox": "05-media", "joox": "05-media", "tidal": "05-media", "deezer": "05-media",
    "pandora": "05-media", "peacock": "05-media", "paramount": "05-media", "paramount+": "05-media",
    "discovery+": "05-media", "espn+": "05-media", "nba": "05-media", "f1": "05-media",
    "vimeo": "05-media", "niconico": "05-media", "bahamut": "05-media", "bahamute": "05-media",
    "abematv": "05-media", "afreecatv": "05-media", "encoretvb": "05-media",
    "prime video": "05-media", "漫客栈": "05-media", "腾讯动漫": "05-media", "韩小圈": "05-media",
    "mytv_super": "05-media", "sling_tv": "05-media", "tvbanywhere": "05-media",
    "5itv": "05-media", "pornhub": "05-media", "exhentai": "05-media",
    "wyy": "05-media", "yy": "05-media", "omofun": "05-media", "vidhub": "05-media",
    "vidora": "05-media", "filmix": "05-media", "fileball": "05-media", "infuse": "05-media",
    "infuse_7": "05-media", "senplayer": "05-media", "reflix": "05-media", "rex": "05-media",
    "forward": "05-media", "jellyfin": "05-media", "plex": "05-media", "emby": "05-media",
    "tmdb": "05-media", "trakt": "05-media", "tubemax": "05-media", "reelshort": "05-media",
    "audiomack": "05-media", "media": "05-media", "streaming": "05-media",
    "streamingse": "05-media", "streamingcn": "05-media", "streaming!cn": "05-media",
    "domesticmedia": "05-media", "foreignmedia": "05-media", "hkmtmedia": "05-media",
    "music_enhance": "05-media", "play": "05-media", "damai": "05-media", "大麦": "05-media",
    "maoyan": "05-media", "taopiaopiao": "05-media", "淘票票": "05-media", "摩天轮": "05-media",
    "纷玩岛": "05-media", "djmusic": "05-media", "dj多多": "05-media", "pear": "05-media",
    "aqiyi": "05-media", "minibili": "05-media", "woniu4k": "05-media", "hamhub": "05-media",
    "tangxinvlog": "05-media", "yealico": "05-media", "bookpedia": "05-media",
    "acfun": "05-media", "qidian": "05-media", "ximalaya": "05-media", "himalaya": "05-media",
    "xiaoyuzhou": "05-media", "qingtingfm": "05-media", "lanrentingshu": "05-media",
    "fanqiexiaoshuo": "05-media", "hongguoduanju": "05-media", "hanxiaoquan": "05-media",
    "renrenzhuiju": "05-media", "nanguadianying": "05-media", "fengxingshipin": "05-media",
    "leshishipin": "05-media", "mangguotv": "05-media", "migushipin": "05-media",
    "youkushipin": "05-media", "tengxunshipin": "05-media", "tengxuntiyu": "05-media",
    "aiqiyitiyu": "05-media", "douyuzhibo": "05-media", "huyazhibo": "05-media",
    "kuaishou": "05-media", "pipixia": "05-media", "zuiyou": "05-media",
    "qishuiyinyue": "05-media", "bodianyinyue": "05-media", "kugou": "05-media",
    "kuwomusic": "05-media", "xiaohuanrodelplayer": "05-media", "18akmanhua": "05-media",
    "manxiaosihanman": "05-media", "51chigua": "05-media", "sofascore": "05-media",
    "dongqiudi": "05-media", "直播吧": "05-media", "每日赛车": "05-media",
    "bbc": "05-media", "bbc_iplayer": "05-media", "apple_news": "05-media",

    # 06-social
    "x": "06-social", "qq": "06-social", "tt": "06-social", "line": "06-social",
    "soul": "06-social", "uki": "06-social", "elk": "06-social", "kook": "06-social",
    "oopz": "06-social", "dcard": "06-social", "v2ex": "06-social", "vvebo": "06-social",
    "linuxdo": "06-social", "nodeseek": "06-social", "nodeloc": "06-social",
    "clubhouse": "06-social", "slack": "06-social", "teams": "06-social",
    "signal": "06-social", "kakao": "06-social", "kakaotalk": "06-social",
    "talkatone": "06-social", "wetalk": "06-social", "pingme": "06-social",
    "turrit": "06-social", "nagram": "06-social", "nicegram": "06-social",
    "swiftgram": "06-social", "truth-social": "06-social", "bluesky": "06-social",
    "blueskysocial": "06-social", "threads": "06-social", "pinterest": "06-social",
    "pixiv": "06-social", "tumblr": "06-social", "linkedin": "06-social",
    "meta": "06-social", "dingding": "06-social", "douban": "06-social",
    "zhihu": "06-social", "weibo": "06-social", "wechat": "06-social",
    "xiaohongshu": "06-social", "baidutieba": "06-social", "52pojie": "06-social",
    "kuancoolapk": "06-social", "ithome": "06-social", "威锋": "06-social",
    "虎扑": "06-social", "贴吧": "06-social", "知乎": "06-social", "豆瓣": "06-social",
    "微博": "06-social", "微信": "06-social", "小红书": "06-social", "脉脉": "06-social",
    "陌陌": "06-social", "他趣": "06-social", "比心": "06-social", "知识星球": "06-social",
    "微脉圈": "06-social", "半次元": "06-social", "堆糖": "06-social", "触站": "06-social",
    "萌娘百科": "06-social", "飞客": "06-social", "酷安": "06-social", "it之家": "06-social",
    "最右": "06-social", "皮皮虾": "06-social", "yy语音": "06-social",

    # 07-games
    "ea": "07-games", "lol": "07-games", "game": "07-games", "steam": "07-games",
    "epic": "07-games", "epic_games": "07-games", "playstation": "07-games",
    "xbox": "07-games", "nintendo": "07-games", "switch": "07-games",
    "ubisoft": "07-games", "roblox": "07-games", "ingress": "07-games",
    "league_of_legends": "07-games", "taptap": "07-games", "5eplay": "07-games",
    "zhangshanglol": "07-games", "wanmeishijiedianjing": "07-games",
    "小黑盒": "07-games", "米游社": "07-games", "库街区": "07-games",
    "王者营地": "07-games", "和平营地": "07-games", "网易大神": "07-games",
    "推栏": "07-games", "剑网三无界": "07-games", "完美世界电竞": "07-games",
    "掌上英雄联盟": "07-games", "掌上无畏契约": "07-games", "掌上穿越火线": "07-games",

    # 08-dev-cloud (dev tools, cloud, hosting/VPS, storage/NAS, security/password)
    "115": "08-dev-cloud", "123": "08-dev-cloud", "189": "08-dev-cloud",
    "github": "08-dev-cloud", "github_letter": "08-dev-cloud", "docker": "08-dev-cloud",
    "cloudflare": "08-dev-cloud", "azure": "08-dev-cloud", "oracle": "08-dev-cloud",
    "googlecloud": "08-dev-cloud", "alicloud": "08-dev-cloud", "equinix": "08-dev-cloud",
    "arista": "08-dev-cloud", "cisco": "08-dev-cloud", "proxmox": "08-dev-cloud",
    "debian": "08-dev-cloud", "ubuntu": "08-dev-cloud", "xterm256": "08-dev-cloud",
    "banwagong": "08-dev-cloud", "greencloud": "08-dev-cloud", "legendvps": "08-dev-cloud",
    "racknerd": "08-dev-cloud", "raksmart": "08-dev-cloud", "vmiss": "08-dev-cloud",
    "nas": "08-dev-cloud", "qunhuiguanjia": "08-dev-cloud", "feiniufnos": "08-dev-cloud",
    "alist": "08-dev-cloud", "openlist": "08-dev-cloud", "clouddrive2": "08-dev-cloud",
    "webdav": "08-dev-cloud", "alidrive": "08-dev-cloud", "baidunetdisk": "08-dev-cloud",
    "onedrive": "08-dev-cloud", "icloud": "08-dev-cloud", "google_drive": "08-dev-cloud",
    "googledrive": "08-dev-cloud", "googleone": "08-dev-cloud", "dropbox": "08-dev-cloud",
    "mega": "08-dev-cloud", "pcloud": "08-dev-cloud", "pikpak": "08-dev-cloud",
    "filen": "08-dev-cloud", "terabox": "08-dev-cloud", "jianguoyun": "08-dev-cloud",
    "quark": "08-dev-cloud", "xunlei": "08-dev-cloud", "chinamobilemcloud": "08-dev-cloud",
    "chinaunicomcloud": "08-dev-cloud", "1password": "08-dev-cloud",
    "enpass password manager": "08-dev-cloud", "proton pass": "08-dev-cloud",
    "proton drive": "08-dev-cloud", "figma": "08-dev-cloud", "revenuecat": "08-dev-cloud",
    "ipatool": "08-dev-cloud", "lcsign": "08-dev-cloud", "cydia": "08-dev-cloud",
    "javascript转换器": "08-dev-cloud", "爱思助手": "08-dev-cloud", "爱啪思道": "08-dev-cloud",
    "迅雷": "08-dev-cloud", "夸克": "08-dev-cloud", "百度网盘": "08-dev-cloud",
    "阿里云盘": "08-dev-cloud", "123云盘": "08-dev-cloud", "中国移动云盘": "08-dev-cloud",
    "比特球云盘": "08-dev-cloud", "向日葵": "08-dev-cloud",

    # 09-finance-shop (finance, banks, crypto, e-commerce, food delivery)
    "bian": "09-finance-shop", "okx": "09-finance-shop", "bybit": "09-finance-shop",
    "bitget": "09-finance-shop", "coinbase": "09-finance-shop", "kraken": "09-finance-shop",
    "gateio": "09-finance-shop", "huobi": "09-finance-shop", "mexc": "09-finance-shop",
    "bitcoin": "09-finance-shop", "ether": "09-finance-shop", "usdt": "09-finance-shop",
    "gnosis": "09-finance-shop", "backpack": "09-finance-shop", "onekey": "09-finance-shop",
    "polymarket": "09-finance-shop", "cryptocurrency": "09-finance-shop",
    "paypal": "09-finance-shop", "stripe": "09-finance-shop", "wise": "09-finance-shop",
    "alipay": "09-finance-shop", "yunshanfu": "09-finance-shop", "redotpay": "09-finance-shop",
    "googlepay": "09-finance-shop", "googleadsense": "09-finance-shop",
    "hsbc": "09-finance-shop", "n26": "09-finance-shop", "capitalone": "09-finance-shop",
    "longbridge": "09-finance-shop", "dongfangcaifu": "09-finance-shop",
    "xueqiu": "09-finance-shop", "zhaoshangyinhang": "09-finance-shop",
    "zhangshangshenghuo": "09-finance-shop", "amazon": "09-finance-shop",
    "alibaba": "09-finance-shop", "taobao": "09-finance-shop", "taobaoshangou": "09-finance-shop",
    "jingdong": "09-finance-shop", "pinduoduo": "09-finance-shop", "xianyu": "09-finance-shop",
    "dewu": "09-finance-shop", "shihuo": "09-finance-shop", "nike": "09-finance-shop",
    "shop": "09-finance-shop", "meituan": "09-finance-shop", "kfc": "09-finance-shop",
    "mcdonalds": "09-finance-shop", "1919": "09-finance-shop", "paga": "09-finance-shop",
    "msx": "09-finance-shop", "bagel": "09-finance-shop", "银行": "09-finance-shop",
    "支付宝": "09-finance-shop", "云闪付": "09-finance-shop", "淘宝": "09-finance-shop",
    "京东": "09-finance-shop", "京东金融": "09-finance-shop", "京东外卖": "09-finance-shop",
    "拼多多": "09-finance-shop", "闲鱼": "09-finance-shop", "得物": "09-finance-shop",
    "转转": "09-finance-shop", "微店": "09-finance-shop", "盒马": "09-finance-shop",
    "沃尔玛": "09-finance-shop", "朴朴超市": "09-finance-shop", "叮咚买菜": "09-finance-shop",
    "小象买菜": "09-finance-shop", "美团外卖": "09-finance-shop", "饿了么": "09-finance-shop",
    "瑞幸咖啡": "09-finance-shop", "什么值得买": "09-finance-shop", "省钱快报": "09-finance-shop",
    "粉象生活": "09-finance-shop", "雪球": "09-finance-shop", "新浪财经": "09-finance-shop",
    "华尔街见闻": "09-finance-shop", "金十数据": "09-finance-shop", "财联社": "09-finance-shop",
    "财新": "09-finance-shop", "caixin": "09-finance-shop", "wind金融终端": "09-finance-shop",
    "随手记": "09-finance-shop", "挖财记账": "09-finance-shop", "中国人保": "09-finance-shop",
    "收银通商户端": "09-finance-shop", "小店掌柜": "09-finance-shop", "天猫校园": "09-finance-shop",
    "小蚕霸王餐": "09-finance-shop", "爱企查": "09-finance-shop", "启信宝": "09-finance-shop",
    "风鸟": "09-finance-shop", "zhongguoticai": "09-finance-shop", "jingcai": "09-finance-shop",

    # 10-apps (explicit overrides from Other_icon / 05icon)
    "app store": "10-apps", "mail": "10-apps",

    # 11-misc (decorative / animals / characters / brand logos / generic symbols)
    "lige": "11-misc", "可莉": "11-misc", "frog": "11-misc", "bamboo": "11-misc",
    "cat": "11-misc", "lambda": "11-misc", "panda": "11-misc", "dinosaur": "11-misc",
    "flamingo": "11-misc", "heart": "11-misc", "luffy": "11-misc", "magic": "11-misc",
    "mickey": "11-misc", "mouse": "11-misc", "ox": "11-misc", "pig": "11-misc",
    "puzzle": "11-misc", "rainbow": "11-misc", "star": "11-misc", "vip": "11-misc",
    "want_want": "11-misc", "ninja": "11-misc", "ryan": "11-misc", "apeach": "11-misc",
    "brown": "11-misc", "ring": "11-misc", "fries": "11-misc", "naiko": "11-misc",
    "bot": "11-misc", "drill": "11-misc", "lab": "11-misc", "lock": "11-misc",
    "stack": "11-misc", "daily": "11-misc", "download": "11-misc", "home": "11-misc",
    "tianping": "11-misc", "yu": "11-misc", "fan": "11-misc", "yybx": "11-misc",
    "waixingren": "11-misc", "zeno": "11-misc", "smoothrase": "11-misc",
    "wangfeimaowfm": "11-misc", "dazhongpingqiu": "11-misc", "pukoudaixiaoyuan": "11-misc",
    "shengshenghuozhu": "11-misc", "lishinianlun": "11-misc", "guangya": "11-misc",
    "niubizhushou": "11-misc", "xiangxiu": "11-misc", "lovekey": "11-misc",
    "vista": "11-misc",
}

# Substring patterns checked in order when exact name doesn't match
KEYWORD_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("04-ai", (
        "chatgpt", "openai", "claude", "gemini", "copilot", "deepseek", "grok",
        "perplexity", "mistral", "appleintelligence", "智能体",
    )),
    ("02-proxy", (
        "clash", "surge", "egern", "quanx", "quantumult", "singbox", "mihomo",
        "stash", "surfboard", "shadowrocket", "loon", "proxy", "vpn", "dns",
        "speedtest", "adblock", "广告",
    )),
    ("05-media", (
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
    ("06-social", (
        "telegram", "whatsapp", "discord", "instagram", "facebook", "twitter",
        "reddit", "wechat", "weibo", "xiaohongshu", "zhihu", "douban", "tieba",
        "swiftgram", "nicegram", "kakaotalk", "linkedin", "bluesky", "clubhouse",
        "微信", "微博", "小红书", "知乎", "豆瓣", "贴吧", "虎扑", "社群",
    )),
    ("07-games", (
        "steam", "epic", "playstation", "xbox", "nintendo", "ubisoft", "roblox",
        "电竞", "游戏", "营地", "英雄联盟", "无畏契约", "穿越火线", "剑网",
    )),
    ("08-dev-cloud", (
        "adobe", "github", "gitlab", "docker", "cloudflare", "azure", "oracle",
        "cloud", "drive", "网盘", "云盘", "alist", "nas", "proxmox", "vps",
        "server", "linux", "debian", "ubuntu", "1password", "enpass", "figma",
        "webdav", "代码", "开发",
    )),
    ("09-finance-shop", (
        "paypal", "alipay", "stripe", "wise", "bank", "银行", "金融", "财经",
        "证券", "基金", "记账", "支付", "闪付", "crypto", "bitcoin", "usdt",
        "amazon", "taobao", "jingdong", "pinduoduo", "meituan", "外卖", "买菜",
        "超市", "购物", "商城", "优惠", "省钱",
    )),
]


def normalize_key(name: str) -> str:
    """Strip variant suffixes like (1), (2), _1, _2, (red), (black) for matching."""
    k = name.strip()
    if k.lower().endswith(".png"):
        k = k[:-4]
    # Remove trailing parenthetical variants e.g. "(1)", "((2)", "(green)(1)"
    k = re.sub(r"(\([^)]*\))+$", "", k)
    k = re.sub(r"\(\(\d+$", "", k)
    # Remove trailing _1, _2 numeric suffixes
    k = re.sub(r"_\d+$", "", k)
    return k.strip().lower()


def classify_icon(source: str, rel_dir: str, name: str) -> str:
    """Determine the purpose-based category ID for an icon."""
    # 1. Pure upstream folders
    if source == "lodepuly":
        return "01-flags"
    if source == "lige47":
        if rel_dir == "icon/01Country":
            return "01-flags"
        if rel_dir == "icon/02ProxySoftLogo":
            return "02-proxy"
        if rel_dir == "icon/06jichang":
            return "03-airports"

    # 2. Exact match on full lowercase name or normalized base name
    raw_lower = name.strip().removesuffix(".png").removesuffix(".PNG").lower()
    norm = normalize_key(name)
    for candidate in (raw_lower, norm):
        if candidate in EXACT_CATEGORY:
            return EXACT_CATEGORY[candidate]

    # 3. Keyword rules
    for cat_id, keywords in KEYWORD_RULES:
        for kw in keywords:
            if kw in raw_lower or kw in norm:
                return cat_id

    # 4. Remaining defaults
    if source == "lige47" and rel_dir == "icon/05icon":
        return "11-misc"
    if source == "kelee" and rel_dir == "Other_icon/120px":
        return "11-misc"

    # Default for apps/utilities (Apple/Google/Microsoft apps, travel, maps,
    # weather, health, education, smart home, camera/photo, productivity, etc.)
    return "10-apps"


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
    """Return (local_file_path, upstream_relative_dir)."""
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
    """
    Copy src_file to dst_file, converting to true PNG if the header is not PNG.
    Returns (was_converted, sha256_hex).
    """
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
            # macOS built-in fallback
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


def build_raw_url(cat_id: str, source: str, filename: str) -> str:
    return "/".join([
        RAW_BASE,
        quote(cat_id, safe=""),
        quote(source, safe=""),
        quote(filename, safe=""),
    ])


# ---------------------------------------------------------------------------
# Main build pipeline
# ---------------------------------------------------------------------------

def dedup_entries(entries: list[dict]) -> tuple[list[dict], int, int]:
    """
    Deduplicate entries by lowercase name (respecting SOURCE_PRIORITY) and by SHA256.
    Returns (deduped_entries, name_dups, sha_dups).
    """
    prio = {s: i for i, s in enumerate(SOURCE_PRIORITY)}
    ordered = sorted(entries, key=lambda e: (prio[e["source"]], e["order"]))

    seen_names: set[str] = set()
    seen_shas: set[str] = set()
    result: list[dict] = []
    name_dups = 0
    sha_dups = 0

    for item in ordered:
        nk = item["name"].lower()
        if nk in seen_names:
            name_dups += 1
            continue
        if item["sha256"] in seen_shas:
            sha_dups += 1
            continue
        seen_names.add(nk)
        seen_shas.add(item["sha256"])
        result.append({"name": item["name"], "url": item["url"]})

    return result, name_dups, sha_dups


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
    total_files: int,
    all_count: int,
    cat_stats: dict[str, tuple[int, int]],
    source_counts: Counter,
) -> None:
    lines = [
        "# 自建聚合图标库（Self-Hosted Icon Library）",
        "",
        "聚合整理自 4 个常用代理图标库，**所有 PNG 文件均自托管在本仓库**，所有 JSON 索引均指向本仓库 GitHub Raw 地址，不依赖上游外链（避免 GitLab 429 限流或上游删库断链）。",
        "",
        f"- **收录源文件**：`{total_files}` 个（全部通过 PNG 魔数校验，保留原文件名与来源子目录以保证直链稳定）",
        f"- **去重后总索引**：`{all_count}` 个（按小写名称去重，优先级 `lige47 > KeLee > Qure > lodepuly`，并去除 SHA256 内容重复）",
        "- **分类方式**：按**实际用途**划分（不区分国内/国际），兼容 **Egern / Surge / Quantumult X** 直接导入",
        "",
        "## JSON 订阅链接（可直接导入 Egern / Surge / Quantumult X）",
        "",
        "| 分类 | 目录 | 文件数 | 去重后图标数 | JSON 订阅链接 |",
        "|---|---|---:|---:|---|",
        f"| **全部合集** | `./` | {total_files} | {all_count} | `{RAW_BASE}/icons-all.json` |",
    ]

    for cat_id, jname, cn, _en in CATEGORIES:
        f_cnt, j_cnt = cat_stats.get(cat_id, (0, 0))
        lines.append(
            f"| {cn} | `{cat_id}/` | {f_cnt} | {j_cnt} | `{RAW_BASE}/{jname}` |"
        )

    lines.extend([
        "",
        "## 目录结构",
        "",
        "每个用途目录下按上游来源分子目录（`lige47/`、`kelee/`、`qure/`、`lodepuly/`），保留所有风格版本且避免跨源文件名冲突：",
        "",
        "```text",
        "icons/",
        "├── 01-flags/           # 国家与地区旗帜",
        "├── 02-proxy/           # 代理工具与策略",
        "├── 03-airports/        # 机场与节点服务",
        "├── 04-ai/              # AI 与大模型",
        "├── 05-media/           # 影音、流媒体与音乐",
        "├── 06-social/          # 社交、通讯与社区",
        "├── 07-games/           # 游戏与电竞平台",
        "├── 08-dev-cloud/       # 开发、云服务、网盘与主机",
        "├── 09-finance-shop/    # 金融、支付、加密与购物",
        "├── 10-apps/            # 日常应用与效率工具",
        "├── 11-misc/            # 其他与装饰图标",
        "├── icons-*.json        # 全量与分用途 JSON 索引",
        "└── scripts/            # 自动同步与分类构建脚本",
        "```",
        "",
        "## 上游来源与致谢",
        "",
        "本目录仅做镜像自托管与按用途分类整理，图标版权归各原作者所有：",
        "",
        "| 来源 | 仓库 | 收录文件数 |",
        "|---|---|---:|",
        f"| lige47（离歌） | https://github.com/lige47/lige_icon | {source_counts['lige47']} |",
        f"| KeLee（可莉 / luestr） | https://github.com/luestr/IconResource | {source_counts['kelee']} |",
        f"| Qure（Koolson） | https://github.com/Koolson/Qure | {source_counts['qure']} |",
        f"| lodepuly（彩色静态旗帜） | https://gitlab.com/lodepuly/iconlibrary | {source_counts['lodepuly']} |",
        "",
        "## 同步更新",
        "",
        "- **自动/手动同步**：仓库已配置 GitHub Actions（`.github/workflows/sync-icons.yml`），每月 1 日自动拉取上游增量更新，也可在 Actions 页面手动触发 `Run workflow`。",
        "- **本地运行**：",
        "  ```bash",
        "  python3 icons/scripts/sync_icons.py",
        "  ```",
        "",
    ])

    (icons_dir / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync and build merged icon library.")
    parser.add_argument(
        "--upstream-dir",
        type=Path,
        default=None,
        help="Optional directory with already-cloned upstream repos (skips cloning if present).",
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
        # Clean previous category directories to prevent stale files after recategorization
        for cat_id, _, _, _ in CATEGORIES:
            cdir = icons_dir / cat_id
            if cdir.exists():
                shutil.rmtree(cdir)
        for old_json in icons_dir.glob("icons-*.json"):
            old_json.unlink()

        manifest_sources = [
            ("lige47", upstream_dir / "lige_icon/ligeicon.json"),
            ("kelee", upstream_dir / "IconResource/KeLee_icon.json"),
            ("qure", upstream_dir / "Qure/Other/QureColor.json"),
            ("lodepuly", upstream_dir / "lodepuly_iconlibrary/Flag_icon/ColorfulStaticFlag.json"),
        ]

        all_entries: list[dict] = []
        by_cat: dict[str, list[dict]] = defaultdict(list)
        cat_files: dict[str, set[Path]] = defaultdict(set)
        source_files: dict[str, set[Path]] = defaultdict(set)
        converted_files: list[str] = []
        missing_files: list[str] = []
        order = 0

        for source, json_path in manifest_sources:
            data = json.loads(json_path.read_text(encoding="utf-8"))
            for item in data.get("icons", []):
                order += 1
                raw_name = item["name"].strip()
                clean_name = raw_name[:-4] if (source == "qure" and raw_name.lower().endswith(".png")) else raw_name

                src_file, rel_dir = resolve_local_file(upstream_dir, source, item["url"])
                if not src_file.exists():
                    missing_files.append(f"{source}:{raw_name} ({src_file})")
                    continue

                cat_id = classify_icon(source, rel_dir, clean_name)
                dst_file = icons_dir / cat_id / source / src_file.name
                was_converted, sha256 = copy_as_valid_png(src_file, dst_file)
                if was_converted:
                    converted_files.append(f"{cat_id}/{source}/{src_file.name}")

                entry = {
                    "name": clean_name,
                    "url": build_raw_url(cat_id, source, src_file.name),
                    "source": source,
                    "category": cat_id,
                    "sha256": sha256,
                    "order": order,
                }
                all_entries.append(entry)
                by_cat[cat_id].append(entry)
                cat_files[cat_id].add(dst_file)
                source_files[source].add(dst_file)

        if missing_files:
            print(f"[WARN] Missing {len(missing_files)} files:")
            for m in missing_files[:20]:
                print("  -", m)

        # Write category JSONs
        cat_stats: dict[str, tuple[int, int]] = {}
        for cat_id, jname, cn, en in CATEGORIES:
            cat_items = by_cat.get(cat_id, [])
            deduped, _, _ = dedup_entries(cat_items)
            write_json(
                icons_dir / jname,
                name=f"自建图标库 - {cn}",
                description=f"{cn} ({en}) | 自托管于 {REPO_OWNER}/{REPO_NAME}",
                icons=deduped,
            )
            cat_stats[cat_id] = (len(cat_files[cat_id]), len(deduped))

        # Write icons-all.json
        all_deduped, name_dups, sha_dups = dedup_entries(all_entries)
        write_json(
            icons_dir / "icons-all.json",
            name="自建聚合图标库（全量）",
            description=f"聚合 lige47 / KeLee / Qure / lodepuly，按用途分类自托管于 {REPO_OWNER}/{REPO_NAME}",
            icons=all_deduped,
        )

        source_counts = Counter({s: len(fs) for s, fs in source_files.items()})
        total_unique_files = sum(len(fs) for fs in cat_files.values())

        # Write README.md
        generate_readme(
            icons_dir=icons_dir,
            total_files=total_unique_files,
            all_count=len(all_deduped),
            cat_stats=cat_stats,
            source_counts=source_counts,
        )

        print("\n=== Build Summary ===")
        print(f"Total unique files : {total_unique_files} (from {len(all_entries)} upstream entries)")
        print(f"Converted to PNG   : {len(converted_files)} {converted_files}")
        print(f"icons-all.json     : {len(all_deduped)} (removed {name_dups} name dups + {sha_dups} sha dups)")
        for cat_id, jname, cn, _ in CATEGORIES:
            f_cnt, j_cnt = cat_stats[cat_id]
            print(f"  {cat_id:16s} | files={f_cnt:4d} | json={j_cnt:4d} | {cn}")
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


if __name__ == "__main__":
    main()

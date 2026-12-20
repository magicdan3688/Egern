# 自建聚合图标库（Self-Hosted Icon Library）

聚合整理自 4 个常用代理图标库，**所有 PNG 文件均自托管在本仓库**，所有 JSON 索引均指向本仓库 GitHub Raw 地址，不依赖上游外链（避免 GitLab 429 限流或上游删库断链）。

- **收录源文件**：`2052` 个（全部通过 PNG 魔数校验，保留原文件名与来源子目录以保证直链稳定）
- **去重后总索引**：`1920` 个（按小写名称去重，优先级 `lige47 > KeLee > Qure > lodepuly`，并去除 SHA256 内容重复）
- **分类方式**：按**实际用途**划分（不区分国内/国际），兼容 **Egern / Surge / Quantumult X** 直接导入

## JSON 订阅链接（可直接导入 Egern / Surge / Quantumult X）

| 分类 | 目录 | 文件数 | 去重后图标数 | JSON 订阅链接 |
|---|---|---:|---:|---|
| **全部合集** | `./` | 2052 | 1920 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-all.json` |
| 国家与地区旗帜 | `01-flags/` | 402 | 362 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-flags.json` |
| 代理工具与策略 | `02-proxy/` | 156 | 150 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-proxy.json` |
| 机场与节点服务 | `03-airports/` | 365 | 361 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-airports.json` |
| AI 与大模型 | `04-ai/` | 40 | 35 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-ai.json` |
| 影音、流媒体与音乐 | `05-media/` | 313 | 293 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-media.json` |
| 社交、通讯与社区 | `06-social/` | 157 | 138 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-social.json` |
| 游戏与电竞平台 | `07-games/` | 42 | 37 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-games.json` |
| 开发、云服务、网盘与主机 | `08-dev-cloud/` | 103 | 98 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-dev-cloud.json` |
| 金融、支付、加密与购物 | `09-finance-shop/` | 116 | 109 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-finance-shop.json` |
| 日常应用与效率工具 | `10-apps/` | 294 | 277 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-apps.json` |
| 其他与装饰图标 | `11-misc/` | 64 | 64 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-misc.json` |

## 目录结构

每个用途目录下按上游来源分子目录（`lige47/`、`kelee/`、`qure/`、`lodepuly/`），保留所有风格版本且避免跨源文件名冲突：

```text
icons/
├── 01-flags/           # 国家与地区旗帜
├── 02-proxy/           # 代理工具与策略
├── 03-airports/        # 机场与节点服务
├── 04-ai/              # AI 与大模型
├── 05-media/           # 影音、流媒体与音乐
├── 06-social/          # 社交、通讯与社区
├── 07-games/           # 游戏与电竞平台
├── 08-dev-cloud/       # 开发、云服务、网盘与主机
├── 09-finance-shop/    # 金融、支付、加密与购物
├── 10-apps/            # 日常应用与效率工具
├── 11-misc/            # 其他与装饰图标
├── icons-*.json        # 全量与分用途 JSON 索引
└── scripts/            # 自动同步与分类构建脚本
```

## 上游来源与致谢

本目录仅做镜像自托管与按用途分类整理，图标版权归各原作者所有：

| 来源 | 仓库 | 收录文件数 |
|---|---|---:|
| lige47（离歌） | https://github.com/lige47/lige_icon | 1055 |
| KeLee（可莉 / luestr） | https://github.com/luestr/IconResource | 388 |
| Qure（Koolson） | https://github.com/Koolson/Qure | 347 |
| lodepuly（彩色静态旗帜） | https://gitlab.com/lodepuly/iconlibrary | 262 |

## 同步更新

- **自动/手动同步**：仓库已配置 GitHub Actions（`.github/workflows/sync-icons.yml`），每月 1 日自动拉取上游增量更新，也可在 Actions 页面手动触发 `Run workflow`。
- **本地运行**：
  ```bash
  python3 icons/scripts/sync_icons.py
  ```

# 自建聚合图标库（Self-Hosted Icon Library）

聚合整理自 4 个常用代理图标库，**所有 PNG 文件均自托管在本仓库**，所有 JSON 索引均指向本仓库 GitHub Raw 地址，不依赖上游外链。

- **图标总数**：`1921` 个（已去重并通过 PNG 魔数校验，文件与 JSON 一一对应）
- **分类方式**：顶层分为 **国家 / 国外应用 / 国内应用 / 其他** 四大类，不再按原作者分目录；应用与其他目录内部再按用途（`ai` / `media` / `social` / `games` / `dev-cloud` / `finance-shop` / `tools` 等）细分

## JSON 订阅链接（可直接导入 Egern / Surge / Quantumult X）

| 分类 | 目录 | 图标数 | JSON 订阅链接 |
|---|---|---:|---|
| **全部合集（按四大类及子类排序）** | `./` | 1921 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-all.json` |
| 国家 | `flags/` | 358 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-flags.json` |
| 国外应用 | `foreign-apps/` | 449 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-foreign-apps.json` |
| 国内应用 | `cn-apps/` | 505 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-cn-apps.json` |
| 其他 | `other/` | 609 | `https://raw.githubusercontent.com/magicdan3688/Egern/main/icons/icons-other.json` |

## 目录结构与子类统计

```text
icons/
├── flags/                  # 国家与地区旗帜 (358)
├── foreign-apps/           # 国外应用 (449)
│   ├── ai                 # AI 与大模型 (27)
│   ├── media              # 影音与阅读 (140)
│   ├── social             # 社交与社区 (79)
│   ├── games              # 游戏与电竞 (17)
│   ├── dev-cloud          # 开发、云与网盘 (56)
│   ├── finance-shop       # 金融、支付与购物 (40)
│   └── tools              # 效率与日常工具 (90)
├── cn-apps/                # 国内应用 (505)
│   ├── ai                 # AI 与大模型 (7)
│   ├── media              # 影音与阅读 (146)
│   ├── social             # 社交与社区 (59)
│   ├── games              # 游戏与电竞 (16)
│   ├── dev-cloud          # 开发、云与网盘 (35)
│   ├── finance-shop       # 金融、支付与购物 (64)
│   └── tools              # 效率与日常工具 (178)
├── other/                  # 其他 (609)
│   ├── proxy              # 代理客户端与策略 (157)
│   ├── airports           # 机场 Logo (361)
│   └── misc               # 杂项与装饰 (91)
├── icons-all.json          # 全量合集
├── icons-flags.json        # 国家
├── icons-foreign-apps.json # 国外应用
├── icons-cn-apps.json      # 国内应用
├── icons-other.json        # 其他
└── scripts/                # 自动同步脚本
```

## 上游来源与致谢

本目录仅做镜像自托管与分类整理，图标版权归各原作者所有（重名优先级：`lige47 > KeLee > Qure > lodepuly`）：

| 来源 | 仓库 | 最终收录数 |
|---|---|---:|
| lige47（离歌） | https://github.com/lige47/lige_icon | 1055 |
| KeLee（可莉 / luestr） | https://github.com/luestr/IconResource | 354 |
| Qure（Koolson） | https://github.com/Koolson/Qure | 280 |
| lodepuly（彩色静态旗帜） | https://gitlab.com/lodepuly/iconlibrary | 231 |
| 自定义补充 (`icons/custom/`) | 本仓库自维护 | 1 |

## 自动同步

- 已配置 GitHub Actions（`.github/workflows/sync-icons.yml`），每月 1 日自动拉取上游更新，也支持在 Actions 页面随时手动 `Run workflow`。
- 本地运行：`python3 icons/scripts/sync_icons.py`

# ZERO Sievert Better Translation

<p align="center">
  <img src="https://cdn.cloudflare.steamstatic.com/steam/apps/1782120/capsule_616x353.jpg">
</p>

[English](../../README.md) ·
[日本語](README.ja.md) ·
[한국어](README.ko.md) ·
[简体中文](README.zh-CN.md) ·
[繁體中文](README.zh-TW.md)

BetterTrans 为游戏 ZERO Sievert 的翻译改善 MOD。

此 MOD 补全了游戏内缺漏的翻译，改正了若干错误与生硬之处。

## 安装

### Steam 创意工坊

在 Steam 创意工坊订阅，等待下载完成：

[![在 Steam 创意工坊订阅](https://img.shields.io/badge/Steam-Workshop-1B2838?style=for-the-badge&logo=steam&logoColor=white)](https://steamcommunity.com/sharedfiles/filedetails/?id=3852382163)

1. 启动游戏，在模组设置中启用 **BetterTrans**。
2. 在语言设置中选择或重新选择 **中文（简体）**，以重新加载文本。

### 手动安装

从 GitHub Releases 下载 `better-trans.zip`：

[![从 GitHub 下载](https://img.shields.io/badge/GitHub-Download-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/dec32/zero-sievert-better-translation/releases/tag/nightly)

按以下步骤安装模组：

1. 关闭 ZERO Sievert，解压 `better-trans.zip`。
2. 打开游戏安装目录。在 Steam 中可通过 **管理 → 浏览本地文件** 找到。
3. 将解压后的 `mods` 文件夹复制到游戏目录，与 `ZERO Sievert.exe` 放在同一层。
   如果已有 `mods` 文件夹，合并文件夹内容即可。
4. 启动游戏，在模组设置中启用 **BetterTrans** 翻译模组。
5. 在语言设置中选择或重新选择 **中文（简体）**。

## 参与翻译
 
若对翻译质量有意见，提 [Issue](https://github.com/dec32/zero-sievert-better-translation/issues) 即可。

若希望直接参与翻译工作，请参考下面的指南。

前置要求：
- Python 3.9+
- [just](https://github.com/casey/just)
- ZERO Sievert 游戏本体

在 `.env` 中填写环境变量：
- `TARGET_LANG`：填写 `chinese_simplified`
- `GAME_DIR`：游戏目录

### LLM 工作流

该项目已经内置 [translate](../../.agents/skills/translate/SKILL.md) 技能。
令任意 LLM Agent 使用即可。

该技能介绍了本项目提供的工具链的使用方法，人类用户无需关心其内部细节。

使用命令 `just install` 可把翻译成果临时安装到本机的游戏上。

### 人类工作流

基本的命令是：

```sh
just sync       # 从游戏本体导入原始翻译文本
just build      # 构建发布包 dist/better-trans/ 和 dist/better-trans.zip
just install    # 构建发布包并安装到本机的游戏中
```

游戏原始翻译保存在 `vanilla/languages/{TARGET_LANG}` 下，不做修改。

翻译工作区为 `patch/{TARGET_LANG}`，斧正的翻译记录在 `fix.csv`，补充的翻译记录在 `fill.csv`。

格式均如下，当中的 `Descriptor` 字段：

```csv
Descriptor,Text
item.consumable.cooked_pasta,意面
item.consumable.pasta,干意面
```

使用命令 `just build `构建发布包时，`fix.csv` 和 `fill.csv` 的内容会被自动覆盖、合并到原始版本中，并生成可直接安装的 MOD 发布包。








# ZERO Sievert Better Translation

<p align="center">
  <img src="../../asset/icon.svg" alt="Better Trans icon" width="256" height="256">
</p>

<div align="center">

  [English](../../README.md) | 
  [日本語](README.ja.md) | 
  [한국어](README.ko.md) | 
  简体中文 | 
  [繁體中文](README.zh-TW.md)

</div>

BetterTrans 为游戏 ZERO Sievert 的翻译改善 MOD。

此 MOD 补全了游戏内缺漏的翻译，改正了若干错误与生硬之处。

## 安装

以下两种安装方式**任选其一**，无需同时安装。

### Steam 创意工坊

在 Steam 创意工坊订阅，等待下载完成：

[![在 Steam 创意工坊订阅](../../asset/steam-workshop-subscribe.svg)](https://steamcommunity.com/sharedfiles/filedetails/?id=3852382163)

1. 启动游戏，在模组设置中启用 **BetterTrans**。
2. 在语言设置中选择或重新选择 **中文（简体）**，以重新加载文本。

### 手动安装

从 GitHub Releases 下载 `better-trans.zip`：

[![从 GitHub 下载](../../asset/github-release-download.svg)](https://github.com/dec32/zero-sievert-better-translation/releases/tag/nightly)

按以下步骤安装模组：

1. 关闭 ZERO Sievert，解压 `better-trans.zip`。
2. 打开游戏安装目录。在 Steam 中可通过 **管理 → 浏览本地文件** 找到。
3. 将解压后的 `mods` 文件夹复制到游戏目录，与 `ZERO Sievert.exe` 放在同一层。
   如果已有 `mods` 文件夹，合并文件夹内容即可。
4. 启动游戏，在模组设置中启用 **BetterTrans** 翻译模组。
5. 在语言设置中选择或重新选择 **中文（简体）**。

## 另请参阅

- [Better Fonts](https://github.com/dec32/zero-sievert-better-fonts) — 将 ZERO Sievert 默认的像素字体替换为清晰的无衬线字体，让游戏文字更易阅读。

## 参与翻译
 
若对翻译质量有意见，提 [Issue](https://github.com/dec32/zero-sievert-better-translation/issues) 即可。

若希望直接参与翻译工作，请参考下面的指南。

### 环境准备

开始工作前请先准备：

- ZERO Sievert 游戏本体
- Python 3.11 以上
- [just](https://github.com/casey/just)

并在 `.env` 中填写：

- `TARGET_LANG`：`chinese_simplified`
- `GAME_DIR`：游戏目录

### LLM 工作流

项目内置 [translate](../../.agents/skills/translate/SKILL.md) 技能，LLM Agent 可按此技能完成翻译工作。

### 工具链使用

工具链入口写在 `justfile` 中。常用命令如下：

```sh
just sync       # 从游戏本体导入原始翻译文本
just build      # 构建发布包 dist/better-trans/ 和 dist/better-trans.zip
just install    # 构建发布包并安装到本机的游戏中
```

游戏原始翻译保存在 `vanilla/languages/{TARGET_LANG}` 下，请勿修改。

翻译工作区为 `patch/{TARGET_LANG}`：修正已有翻译记录在 `fix.csv`，补充缺失翻译记录在 `fill.csv`。

CSV 文件使用 `Descriptor,Text` 两列，其中 `Descriptor` 标识原文条目，`Text` 填写对应译文：

```csv
Descriptor,Text
item.consumable.cooked_pasta,意面
item.consumable.pasta,干意面
```

运行 `just build` 时，工具会按 `Descriptor` 将两份 CSV 中的修正和补充合并到游戏原始翻译中，生成可直接安装的 MOD 发布包。








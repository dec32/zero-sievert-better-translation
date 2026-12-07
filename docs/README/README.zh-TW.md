# ZERO Sievert Better Translation

<p align="center">
  <img src="https://cdn.cloudflare.steamstatic.com/steam/apps/1782120/capsule_616x353.jpg">
</p>

[English](../../README.md) ·
[日本語](README.ja.md) ·
[한국어](README.ko.md) ·
[简体中文](README.zh-CN.md) ·
[繁體中文](README.zh-TW.md)

BetterTrans 是改善 ZERO Sievert 官方翻譯的社群製作模組。

本模組補上遊戲中缺少的文字，並修正錯誤或不自然的翻譯。

## 安裝

### Steam 工作坊

在 Steam 工作坊訂閱，等待下載完成：

[![在 Steam 工作坊訂閱](https://img.shields.io/badge/Steam-Workshop-1B2838?style=for-the-badge&logo=steam&logoColor=white)](https://steamcommunity.com/sharedfiles/filedetails/?id=3852382163)

1. 啟動遊戲，在模組設定中啟用 **BetterTrans**。
2. 在語言設定中選取或重新選取 **中文（繁體）**，以重新載入文字。

### 手動安裝

從 GitHub Releases 下載 `better-trans.zip`：

[![從 GitHub 下載](https://img.shields.io/badge/GitHub-Download-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/dec32/zero-sievert-better-translation/releases/tag/nightly)

請依照以下步驟安裝模組：

1. 關閉 ZERO Sievert，解壓縮 `better-trans.zip`。
2. 開啟遊戲安裝資料夾。在 Steam 中可透過 **管理 → 瀏覽本機檔案** 找到。
3. 將解壓縮後的 `mods` 資料夾複製到遊戲資料夾，與 `ZERO Sievert.exe` 放在同一層。
   如果已有 `mods` 資料夾，請合併兩個資料夾的內容。
4. 啟動遊戲，在模組設定中啟用 **BetterTrans** 翻譯模組。
5. 在語言設定中選取或重新選取 **中文（繁體）**。

## 參與翻譯

如果發現翻譯錯誤、缺漏或不自然的表達，請在
[Issue](https://github.com/dec32/zero-sievert-better-translation/issues) 回報，並附上相關文字和出現位置。

如果想直接參與翻譯，請參閱本專案提供的
[翻譯工作流程](../../.agents/skills/translate/SKILL.md)。這套流程支援使用 LLM Agent 協助翻譯。

如果要手動使用工具鏈，需要準備：

- Python 3.9 以上
- [just](https://github.com/casey/just)
- ZERO Sievert 遊戲本體

在 `.env` 中設定以下環境變數：

- `TARGET_LANG`：`chinese_traditional`
- `GAME_DIR`：遊戲安裝資料夾

常用指令如下：

```sh
just sync       # 從遊戲本體同步官方翻譯
just build      # 建置發布套件 dist/better-trans/ 和 dist/better-trans.zip
just install    # 建置套件並安裝到本機遊戲
```

官方翻譯檔案位於 `vanilla/languages/{TARGET_LANG}`，請勿修改。
翻譯工作檔案位於 `patch/{TARGET_LANG}`；修正既有翻譯記錄在 `fix.csv`，補充缺少的翻譯記錄在 `fill.csv`。

# ZERO Sievert Better Translation

<p align="center">
  <img src="https://cdn.cloudflare.steamstatic.com/steam/apps/1782120/capsule_616x353.jpg">
</p>

Better Translation 是改善 ZERO Sievert 官方翻譯的社群製作模組。

本模組補上遊戲中缺少的文字，並修正錯誤或不自然的翻譯。

## 安裝

從[最新版本](https://github.com/dec32/zero-sievert-better-translation/releases/latest)下載
`better-trans.zip`，然後依照以下步驟安裝：

1. 關閉 ZERO Sievert，解壓縮 `better-trans.zip`。
2. 將解壓縮後的 `mods` 資料夾複製到遊戲資料夾，與 `ZERO Sievert.exe` 放在同一層。
3. 啟動遊戲，在模組設定中啟用 **Better Trans**。
4. 在語言設定中重新選取目前使用的官方語言，讓遊戲重新載入文字。

若遊戲資料夾中已經有 `mods` 資料夾，請將兩個資料夾的內容合併。
Better Trans 會取代原有語言的文字，不會在語言選單中新增語言選項。

更新時，使用新版本的 `mods/BetterTrans/` 取代舊版本；解除安裝時刪除該資料夾即可。
啟用、停用或更新模組後，請重新選取官方語言。

完整的安裝、更新與解除安裝說明請參閱 [INSTALL.md](../../INSTALL.md)。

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

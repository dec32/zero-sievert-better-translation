# ZERO Sievert Better Translation

<p align="center">
  <img src="https://cdn.cloudflare.steamstatic.com/steam/apps/1782120/capsule_616x353.jpg">
</p>

Better Translation 為遊戲 ZERO Sievert 的翻譯改進模組。

此模組補全遊戲中缺漏的翻譯，並修正部分錯誤或生硬的用語。

## 安裝

[!TODO]

解壓縮 `better-trans.zip`，將 `mods` 資料夾移至遊戲目錄即可完成安裝。

若遊戲已有 `mods` 資料夾，直接合併內容即可，通常不會與現有檔案衝突。

## 參與翻譯
 
若對翻譯品質有意見，提交 [Issue](https://github.com/dec32/zero-sievert-better-translation/issues) 即可。

若希望直接參與翻譯工作，請參考下面的指南。

前置需求：
- Python 3.9+
- [just](https://github.com/casey/just)
- ZERO Sievert 遊戲本體

在 `.env` 中填寫環境變數：
- `TARGET_LANG`：`chinese_simplified`
- `GAME_DIR`：遊戲目錄

### LLM 工作流程

本專案已內建 [translate](../../.agents/skills/translate/SKILL.md) 技能。
讓任何 LLM Agent 使用即可。

該技能介紹本專案提供的工具鏈使用方式，人類使用者無需了解其內部細節。

使用 `just install` 指令，即可將翻譯成果暫時安裝到本機的遊戲中。

### 人工作業流程

基本指令如下：

```sh
just sync       # 從遊戲本體匯入原始翻譯文字
just build      # 建置發布套件 dist/better-trans/ 和 dist/better-trans.zip
just install    # 建置發布套件並安裝到本機的遊戲中
```

遊戲原始翻譯保存在 `vanilla/languages/{TARGET_LANG}` 下，不做修改。

翻譯工作區為 `patch/{TARGET_LANG}`，修正的翻譯記錄在 `fix.csv`，補充的翻譯記錄在 `fill.csv`。

格式如下，其中 `Descriptor` 欄位：

```csv
Descriptor,Text
item.consumable.cooked_pasta,義大利麵
item.consumable.pasta,乾義大利麵
```

使用 `just build` 指令建置發布套件時，`fix.csv` 和 `fill.csv` 的內容會自動覆蓋並合併到原始版本中，最後產生可直接安裝的模組發布套件。








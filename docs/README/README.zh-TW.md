# ZERO Sievert Better Translation

<p align="center">
  <img src="../../asset/icon.svg" alt="Better Trans icon" width="256" height="256">
</p>

<div align="center">

  [English](../../README.md) | 
  [日本語](README.ja.md) | 
  [한국어](README.ko.md) | 
  [简体中文](README.zh-CN.md) | 
  繁體中文

</div>

BetterTrans 是改善 ZERO Sievert 官方翻譯的社群製作模組。

本模組補上遊戲中缺少的文字，並修正錯誤或不自然的翻譯。

## 安裝

以下兩種安裝方式**擇一即可**，無須同時安裝。

### Steam 工作坊

在 Steam 工作坊訂閱，等待下載完成：

[![在 Steam 工作坊訂閱](../../asset/steam-workshop-subscribe.svg)](https://steamcommunity.com/sharedfiles/filedetails/?id=3852382163)

1. 啟動遊戲，在模組設定中啟用 **BetterTrans**。
2. 在語言設定中選取或重新選取 **中文（繁體）**，以重新載入文字。

### 手動安裝

從 GitHub Releases 下載 `better-trans.zip`：

[![從 GitHub 下載](../../asset/github-release-download.svg)](https://github.com/dec32/zero-sievert-better-translation/releases/tag/nightly)

請依照以下步驟安裝模組：

1. 關閉 ZERO Sievert，解壓縮 `better-trans.zip`。
2. 開啟遊戲安裝資料夾。在 Steam 中可透過 **管理 → 瀏覽本機檔案** 找到。
3. 將解壓縮後的 `mods` 資料夾複製到遊戲資料夾，與 `ZERO Sievert.exe` 放在同一層。
   如果已有 `mods` 資料夾，請合併兩個資料夾的內容。
4. 啟動遊戲，在模組設定中啟用 **BetterTrans** 翻譯模組。
5. 在語言設定中選取或重新選取 **中文（繁體）**。

## 另請參閱

- [Better Fonts](https://github.com/dec32/zero-sievert-better-fonts) — 將 ZERO Sievert 預設的像素字型替換為清晰的無襯線字型，讓遊戲文字更易閱讀。

## 參與翻譯

如果發現翻譯錯誤、缺漏或不自然的表達，請在
[Issue](https://github.com/dec32/zero-sievert-better-translation/issues) 回報，並附上相關文字和出現位置。

如果想直接參與翻譯，請參閱本專案提供的
[翻譯工作流程](../../.agents/skills/translate/SKILL.md)。這套流程支援使用 LLM Agent 協助翻譯。

### 環境準備

開始工作前，請先準備：

- ZERO Sievert 遊戲本體
- Python 3.11 以上
- [just](https://github.com/casey/just)

在 `.env` 中設定以下環境變數：

- `TARGET_LANG`：`chinese_traditional`
- `GAME_DIR`：遊戲安裝資料夾

### LLM 工作流程

專案內建 [translate](../../.agents/skills/translate/SKILL.md) 技能，LLM Agent 可依照這套技能完成翻譯工作。

### 工具鏈使用

工具鏈的入口定義在 `justfile` 中，常用指令如下：

```sh
just sync       # 匯入官方資料
just work       # 產生或繼續編輯完整工作表
just check      # 檢查工作表
just patch      # 確認工作表並儲存翻譯差異
just build      # 從官方資料與已儲存的補丁建置發布套件
just install    # 安裝至 mods 與 vm/mods
just uninstall  # 移除兩處本機安裝
```

在 `work/{TARGET_LANG}/work.csv` 的 `patched` 欄編輯譯文，在 `note` 欄填寫意見。工作表不納入 Git；`just patch` 會將翻譯差異及其意見儲存至 `patch/{TARGET_LANG}/fix.csv` 與 `fill.csv`。詳細說明請見[翻譯技能](../../.agents/skills/translate/SKILL.md)。

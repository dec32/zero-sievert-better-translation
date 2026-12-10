# ZERO Sievert Better Translation

<p align="center">
  <img src="../../asset/icon.svg" alt="Better Trans icon" width="256" height="256">
</p>

<div align="center">

  [English](../../README.md) | 
  日本語 | 
  [한국어](README.ko.md) | 
  [简体中文](README.zh-CN.md) | 
  [繁體中文](README.zh-TW.md)

</div>

ZERO Sievert の公式翻訳を改善するコミュニティ製 MOD です。

ゲーム内で不足しているテキストを補完し、誤訳や不自然な表現を修正します。

## インストール

以下の**どちらか一方**の方法でインストールしてください。両方行う必要はありません。

### Steam ワークショップ

Steam ワークショップでサブスクライブして、ダウンロードの完了を待ちます。

[![Steam ワークショップでサブスクライブ](../../asset/steam-workshop-subscribe.svg)](https://steamcommunity.com/sharedfiles/filedetails/?id=3852382163)

1. ゲームを起動し、MOD 設定で **BetterTrans** を有効にします。
2. 言語設定で **日本語** を選択し直し、テキストを再読み込みします。

### 手動インストール

GitHub Releases から `better-trans.zip` をダウンロードしてください。

[![GitHub からダウンロード](../../asset/github-release-download.svg)](https://github.com/dec32/zero-sievert-better-translation/releases/tag/nightly)

次の手順で MOD をインストールしてください。

1. ZERO Sievert を終了し、`better-trans.zip` を展開します。
2. ゲームのインストールフォルダーを開きます。Steam では **管理 → ローカルファイルを閲覧** から開けます。
3. 展開した `mods` フォルダーを、`ZERO Sievert.exe` と同じフォルダーにコピーします。
   `mods` フォルダーが既にある場合は、フォルダーの内容を統合してください。
4. ゲームを起動し、MOD 設定で **BetterTrans** を有効にします。
5. 言語設定で **日本語** を選択するか、もう一度選択します。

## 関連項目

- [Better Fonts](https://github.com/dec32/zero-sievert-better-fonts) — ZERO Sievert 標準のピクセルフォントをすっきりとしたサンセリフ体に置き換え、文字を読みやすくする MOD。

## 翻訳への参加

翻訳の誤り、不足、不自然な表現を見つけた場合は、関連する文章と場所を添えて
[Issue](https://github.com/dec32/zero-sievert-better-translation/issues) で報告してください。

翻訳に直接参加する場合は、本プロジェクトの
[翻訳ワークフロー](../../.agents/skills/translate/SKILL.md)を参照してください。
LLM Agent を使った翻訳にも対応しています。

### 環境の準備

作業を始める前に、次のものを準備してください。

- ZERO Sievert 本体
- Python 3.11 以降
- [just](https://github.com/casey/just)

`.env` に次の環境変数を設定します。

- `TARGET_LANG`: `japanese`
- `GAME_DIR`: ゲームのインストールフォルダー

### LLM エージェントで翻訳する

プロジェクトには [translate](../../.agents/skills/translate/SKILL.md) スキルが組み込まれています。LLM エージェントを使う場合は、このスキルに従って翻訳作業を進めてください。

### ツールチェーンの使い方

ツールチェーンの入口は `justfile` に定義されています。主なコマンドは次のとおりです。

```sh
just sync       # ゲーム本体から公式翻訳を同期する
just build      # リリースパッケージをビルドする
just install    # ビルドしてローカルのゲームにインストールする
```

公式翻訳ファイルは `vanilla/languages/{TARGET_LANG}` に保存されます。変更しないでください。

翻訳作業用のファイルは `patch/{TARGET_LANG}` にあります。既存の翻訳の修正は `fix.csv`、不足している翻訳の追加は `fill.csv` に記録します。

CSV ファイルは `Descriptor,Text` の 2 列で構成されます。`Descriptor` はテキスト項目を識別し、`Text` に対応する訳文を記入します。

```csv
Descriptor,Text
item.consumable.cooked_pasta,パスタ
item.consumable.pasta,乾燥パスタ
```

`just build` を実行すると、ツールは `Descriptor` に基づいて 2 つの CSV に記録された修正と追加をゲームの公式翻訳に統合し、そのままインストールできる MOD リリースパッケージを生成します。

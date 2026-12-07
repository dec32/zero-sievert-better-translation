# ZERO Sievert Better Translation

<p align="center">
  <img src="https://cdn.cloudflare.steamstatic.com/steam/apps/1782120/capsule_616x353.jpg">
</p>

[English](../../README.md) ·
[日本語](README.ja.md) ·
[한국어](README.ko.md) ·
[简体中文](README.zh-CN.md) ·
[繁體中文](README.zh-TW.md)

ZERO Sievert の公式翻訳を改善するコミュニティ製 MOD です。

ゲーム内で不足しているテキストを補完し、誤訳や不自然な表現を修正します。

## インストール

### Steam ワークショップ

Steam ワークショップでサブスクライブして、ダウンロードの完了を待ちます。

[![Steam ワークショップでサブスクライブ](https://img.shields.io/badge/Steam-Workshop-1B2838?style=for-the-badge&logo=steam&logoColor=white)](https://steamcommunity.com/sharedfiles/filedetails/?id=3852382163)

1. ゲームを起動し、MOD 設定で **BetterTrans** を有効にします。
2. 言語設定で **日本語** を選択し直し、テキストを再読み込みします。

### 手動インストール

GitHub Releases から `better-trans.zip` をダウンロードしてください。

[![GitHub からダウンロード](https://img.shields.io/badge/GitHub-Download-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/dec32/zero-sievert-better-translation/releases/tag/nightly)

次の手順で MOD をインストールしてください。

1. ZERO Sievert を終了し、`better-trans.zip` を展開します。
2. ゲームのインストールフォルダーを開きます。Steam では **管理 → ローカルファイルを閲覧** から開けます。
3. 展開した `mods` フォルダーを、`ZERO Sievert.exe` と同じフォルダーにコピーします。
   `mods` フォルダーが既にある場合は、フォルダーの内容を統合してください。
4. ゲームを起動し、MOD 設定で **BetterTrans** を有効にします。
5. 言語設定で **日本語** を選択するか、もう一度選択します。

## 翻訳への参加

翻訳の誤り、不足、不自然な表現を見つけた場合は、関連する文章と場所を添えて
[Issue](https://github.com/dec32/zero-sievert-better-translation/issues) で報告してください。

翻訳に直接参加する場合は、本プロジェクトの
[翻訳ワークフロー](../../.agents/skills/translate/SKILL.md)を参照してください。
LLM Agent を使った翻訳にも対応しています。

手動でツールチェーンを使う場合は、次のものが必要です。

- Python 3.9 以降
- [just](https://github.com/casey/just)
- ZERO Sievert 本体

`.env` に次の環境変数を設定します。

- `TARGET_LANG`: `japanese`
- `GAME_DIR`: ゲームのインストールフォルダー

主なコマンドは次のとおりです。

```sh
just sync       # ゲーム本体から公式翻訳を同期する
just build      # リリースパッケージをビルドする
just install    # ビルドしてローカルのゲームにインストールする
```

公式翻訳ファイルは `vanilla/languages/{TARGET_LANG}` に保存されます。変更しないでください。
翻訳作業用のファイルは `patch/{TARGET_LANG}` にあります。
既存の翻訳の修正は `fix.csv`、不足している翻訳の追加は `fill.csv` に記録します。

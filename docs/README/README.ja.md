# ZERO Sievert Better Translation

<p align="center">
  <img src="https://cdn.cloudflare.steamstatic.com/steam/apps/1782120/capsule_616x353.jpg">
</p>

ZERO Sievert の公式翻訳を改善するコミュニティ製 MOD です。

不足しているゲーム内テキストを補完し、誤訳や不自然な表現を修正します。

## インストール

[最新リリース](https://github.com/dec32/zero-sievert-better-translation/releases/latest) から
`better-trans.zip` をダウンロードしてください。

1. ZERO Sievert を終了し、`better-trans.zip` を展開します。
2. 展開した `mods` フォルダーを、`ZERO Sievert.exe` と同じゲームフォルダーにコピーします。
3. ゲームを起動し、MOD 設定で **Better Trans** を有効にします。
4. 言語設定で現在使用している公式言語をもう一度選択し、テキストを再読み込みします。

既に `mods` フォルダーがある場合は、その中身を統合してください。
有効化、無効化、更新の後は、公式言語をもう一度選択してください。

## 翻訳への参加

翻訳の誤りや不足、不自然な表現を見つけた場合は、
[Issue](https://github.com/dec32/zero-sievert-better-translation/issues) で報告してください。

翻訳に直接参加する場合は、プロジェクトに内蔵された
[翻訳ワークフロー](../../.agents/skills/translate/SKILL.md) を参照してください。
LLM Agent を使った翻訳にも対応しています。

手動でツールチェーンを使う場合は、以下が必要です。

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

公式翻訳は `vanilla/languages/{TARGET_LANG}` に保存され、変更しません。
翻訳作業用のファイルは `patch/{TARGET_LANG}` にあります。
既存の翻訳の修正は `fix.csv`、不足している翻訳の追加は `fill.csv` に記録します。

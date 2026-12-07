# ZERO Sievert Better Translation

<p align="center">
  <img src="https://cdn.cloudflare.steamstatic.com/steam/apps/1782120/capsule_616x353.jpg">
</p>

ZERO Sievert の公式翻訳を改善するコミュニティ製 MOD です。

ゲーム内で不足しているテキストを補完し、誤訳や不自然な表現を修正します。

## インストール

[最新リリース](https://github.com/dec32/zero-sievert-better-translation/releases/latest) から
`better-trans.zip` をダウンロードし、次の手順でインストールしてください。

1. ZERO Sievert を終了し、`better-trans.zip` を展開します。
2. 展開した `mods` フォルダーを、`ZERO Sievert.exe` と同じゲームフォルダーにコピーします。
3. ゲームを起動し、MOD 設定で **Better Trans** を有効にします。
4. 言語設定で現在使用している公式言語をもう一度選択し、テキストを再読み込みします。

ゲームフォルダーに `mods` フォルダーが既にある場合は、フォルダーの内容を統合してください。
Better Trans は既存の言語エントリを置き換えるため、言語設定に新しい言語を追加しません。

更新する場合は、新しい `mods/BetterTrans/` で古いフォルダーを置き換えてください。
アンインストールする場合は、そのフォルダーを削除してください。
MOD を有効化、無効化、または更新した後は、公式言語をもう一度選択してください。

詳しいインストール、更新、アンインストール方法は [INSTALL.md](../../INSTALL.md) を参照してください。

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

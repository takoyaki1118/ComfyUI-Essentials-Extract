# ComfyUI-Essentials-Extract

3つのComfyUIカスタムノードパックから、実際に使う機能だけを抽出して1つにまとめた最小パックです。

| 機能 | 出典 | ライセンス |
| --- | --- | --- |
| Google Translate ノード（2種） | [AlekPet/ComfyUI_Custom_Nodes_AlekPet](https://github.com/AlekPet/ComfyUI_Custom_Nodes_AlekPet) | MIT |
| Image Feed / Show Text | [pythongosssss/ComfyUI-Custom-Scripts](https://github.com/pythongosssss/ComfyUI-Custom-Scripts) | MIT |
| Load Video UI（＋単一フレームモード追加） | [WhatDreamsCost/WhatDreamsCost-ComfyUI](https://github.com/WhatDreamsCost/WhatDreamsCost-ComfyUI) | GPL-3.0 |

> **ライセンス注意**: Load Video UI のコードが GPL-3.0 のため、**このパック全体が GPL-3.0** で配布されます（全文は `LICENSE`）。MIT部分の表示は `THIRD_PARTY_NOTICES.md` にあります。再配布する場合は GPL-3.0 に従い、対応するソースコードの提供が必要です。

## 含まれるもの

### ノード（ID・表示名は元パックと同一＝既存ワークフロー互換）

- `GoogleTranslateTextNode`（Google Translate Text Node）— テキストを翻訳して STRING 出力
- `GoogleTranslateCLIPTextEncodeNode`（Google Translate CLIP Text Encode Node）— 翻訳して CONDITIONING + STRING 出力
  - `manual_translate` を ON にすると「Manual Trasnlate」ボタンで手動翻訳（`/alekpet/translate_manual` ルート経由）、OFF なら実行時に自動翻訳
- `ShowText|pysssss`（Show Text 🐍）— 入力テキストをノード上に表示
- `LoadVideoUI`（Load Video UI）— 動画プレビュー付きローダー。出力は `images / audio / duration / frame_count / filename`

### フロントエンド拡張

- **Image Feed**（`pysssss.ImageFeed`）— 生成画像を画面端のフィードに表示。設定ID・localStorageキーも元のまま（`pysssss.ImageFeed.*`）なので、元の設定が引き継がれます。ライトボックス表示込み
- Show Text / Google Translate / Load Video UI の各UI連携JS

### 含まれていないもの

元パックの他ノード・他拡張（Painter、Pose、Argos/DeepTranslator、LTX系、autocomplete等）は一切含みません。元の自動インストーラ（起動時pipインストール、JSシンボリックリンク作成）も含みません。

## インストール

1. このフォルダ（`ComfyUI-Essentials-Extract`）を ComfyUI の `custom_nodes/` に置く
2. 依存をインストールする（ComfyUIのPython環境で）:

   ```
   pip install -r custom_nodes/ComfyUI-Essentials-Extract/requirements.txt
   ```

   - `googletrans-py` … Google Translate用（`googletrans` モジュールを提供）
   - `requests` … APIキー使用時の翻訳リクエスト用
   - `av`（PyAV）… Load Video UI の動画デコード用
   - `opencv-python` … リサイズ（custom width/height指定時）のみ使用。多くの環境では導入済み
   - torch / numpy / aiohttp は ComfyUI 本体が提供します
3. ComfyUIを再起動する

依存が欠けている機能は、コンソールに `[ComfyUI-Essentials-Extract] ... not loaded: ...` と出してその機能だけ無効化され、他は読み込まれます。

### ⚠️ 元パックとの競合

ノードID・サーバールート・フロントエンド拡張名を元パックと同一にしているため、**元の3パック（ComfyUI_Custom_Nodes_AlekPet / ComfyUI-Custom-Scripts / WhatDreamsCost-ComfyUI）と同時インストールしないでください**。重複登録でエラーや二重表示になります。移行時は元パックを外してからこのパックを入れてください（ワークフロー側の変更は不要です）。

## 単一フレームモード（Load Video UI への追加機能）

読み込んだ動画の中の1フレームだけを選んで出力するモードです。

### 使い方

- ノード下部のトリムエリアにある **「Single frame」チェックボックス**をONにし、スライダー／数値入力／◀▶ボタンでフレームを選ぶ。プレビューがそのフレームにシークして一時停止します
- ノードの通常ウィジェット `single_frame_mode`（ON/OFF）と `single_frame_index`（フレーム番号）からも直接設定できます（こちらが正の値で、DOM側UIと双方向同期します）

### 仕様

- `single_frame_index` は **0始まり**、動画先頭から `frame_rate` fps で数えたフレーム番号です（フレーム `i` = 時刻 `i / frame_rate` 秒）。その時刻以降で最初にデコードされるフレームを出力します
- 有効時はトリム範囲（start/end）は無視され、`images` は1枚だけのバッチ、`frame_count` は 1、`duration` は `1 / frame_rate` 秒を出力します
- **音声は空**（無音1秒相当のデフォルト値）を出力します
- 範囲外のインデックスはエラーにせず、**最終フレームにクランプ**します（負値は0）
- クロップ／リサイズ等の他設定は通常モードと同じく適用されます
- 新規入力は既存ウィジェットの**末尾に追加**しているため、旧ワークフローを読み込んでもウィジェット順・値はずれません（単一フレームモードはOFFで読み込まれます）

## Google Translate のネットワークについて

- APIキーなし: `googletrans-py` が Google Translate の無料Webエンドポイントへテキストを送信します（非公式経路のため、仕様変更で使えなくなる可能性があります）
- 環境変数 `GOOGLE_TRANSLATION_API_KEY` を設定すると、公式 Cloud Translation API（`translation.googleapis.com`）を使います。課金対象になり得るので注意してください
- いずれの場合も、翻訳対象テキストが Google のサーバーへ送信されます

## セキュリティ上の注意（Load Video UI ルート）

元実装のプレビュー用ルート `/video_ui_custom_view` は絶対パス指定で動画を配信します。この抽出では動画拡張子（mp4/webm/mkv/avi/mov/m4v/flv/wmv）のみ配信するよう制限し、アップロード側もファイル名のディレクトリ成分を除去するよう堅牢化していますが、それでも**ComfyUIを外部ネットワークへ公開している環境では注意**してください（ComfyUI自体に認証はありません）。

## 検証済み / 未検証

検証済み（ComfyUIモジュールをスタブした環境、テスト18件）:

- パックの読み込みとノード4件・ルート3件・`WEB_DIRECTORY` の登録、Load Video UI の入力順序互換
- 単一フレーム抽出ロジック単体（クランプ・時刻範囲・フレーム選択）
- ffmpeg生成の実動画（2秒/24fps、音声付き）をPyAVで実際にデコードし、通常モード／単一フレーム（30番・0番・範囲外クランプ）が全フレーム抽出の該当フレームと一致すること、単一フレーム時の音声が空であること
- Show Text の通知・ワークフローへの書き戻し
- Google Translate の経路（モック）と、実ネットワークでの短文翻訳1回（`hello` → `こんにちは`、無料エンドポイント）
- 全JSファイルの構文チェック（`node --check`）

未検証:

- **ComfyUI実機での動作**（この検証環境にComfyUI/torchがないため）。特にフロントエンドUI（Image Feed表示、単一フレームのDOMコントロールとプレビュー連動、Vueノードモード等）は実機確認が必要です
- APIキー使用時の公式API翻訳
- 長尺・高解像度動画、各種コーデックでの単一フレーム抽出

## 出典・ライセンス詳細

抽出元コミット、変更点、MIT全文、GPL-3.0の扱いは `THIRD_PARTY_NOTICES.md` を参照してください。

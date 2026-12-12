# ComfyUI-Essentials-Extract

3つのComfyUIカスタムノードパックから、実際に使う機能だけを抽出して1つにまとめた最小パックです。

| 機能 | 出典 | ライセンス |
| --- | --- | --- |
| Google Translate ノード（2種） | [AlekPet/ComfyUI_Custom_Nodes_AlekPet](https://github.com/AlekPet/ComfyUI_Custom_Nodes_AlekPet) | MIT |
| Image Feed / Show Text | [pythongosssss/ComfyUI-Custom-Scripts](https://github.com/pythongosssss/ComfyUI-Custom-Scripts) | MIT |
| Load Video UI（＋単一フレームモード／単一フレーム出力4つ追加） | [WhatDreamsCost/WhatDreamsCost-ComfyUI](https://github.com/WhatDreamsCost/WhatDreamsCost-ComfyUI) | GPL-3.0 |

> **ライセンス注意**: Load Video UI のコードが GPL-3.0 のため、**このパック全体が GPL-3.0** で配布されます（全文は `LICENSE`）。MIT部分の表示は `THIRD_PARTY_NOTICES.md` にあります。再配布する場合は GPL-3.0 に従い、対応するソースコードの提供が必要です。

## 含まれるもの

### ノード（ID・表示名は元パックと同一＝既存ワークフロー互換）

- `GoogleTranslateTextNode`（Google Translate Text Node）— テキストを翻訳して STRING 出力
- `GoogleTranslateCLIPTextEncodeNode`（Google Translate CLIP Text Encode Node）— 翻訳して CONDITIONING + STRING 出力
  - `manual_translate` を ON にすると「Manual Trasnlate」ボタンで手動翻訳（`/alekpet/translate_manual` ルート経由）、OFF なら実行時に自動翻訳
- `ShowText|pysssss`（Show Text 🐍）— 入力テキストをノード上に表示
- `LoadVideoUI`（Load Video UI）— 動画プレビュー付きローダー。出力は `images / audio / duration / frame_count / filename / single_image_1 / single_image_2 / single_image_3 / single_image_4 / keyframe_audio`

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
   - `requests` … APIキー使用時の翻訳リクエストと、翻訳フォールバック経路用
   - `av`（PyAV）… Load Video UI の動画デコード用
   - `opencv-python` … リサイズ（custom width/height指定時）のみ使用。多くの環境では導入済み
   - torch / numpy / aiohttp は ComfyUI 本体が提供します
3. ComfyUIを再起動する

依存が欠けている機能は、コンソールに `[ComfyUI-Essentials-Extract] ... not loaded: ...` と出してその機能だけ無効化され、他は読み込まれます。

### ⚠️ 元パックとの競合

ノードID・サーバールート・フロントエンド拡張名を元パックと同一にしているため、**元の3パック（ComfyUI_Custom_Nodes_AlekPet / ComfyUI-Custom-Scripts / WhatDreamsCost-ComfyUI）と同時インストールしないでください**。重複登録でエラーや二重表示になります。移行時は元パックを外してからこのパックを入れてください（ワークフロー側の変更は不要です）。

## 単一フレームモード／単一フレーム出力4つ（Load Video UI への追加機能）

読み込んだ動画の中から最大4つの単一フレームを選んで、それぞれ独立した IMAGE 出力として取り出せます。参照画像（first/last frame等）を複数枚まとめて用意する用途を想定しています。

### 出力と入力の対応

| 出力 | フレーム番号の入力 |
| --- | --- |
| `single_image_1` | `single_frame_index` |
| `single_image_2` | `single_frame_index_2` |
| `single_image_3` | `single_frame_index_3` |
| `single_image_4` | `single_frame_index_4` |

- `single_image_1`〜`4` は **「Single frame main output」トグルのON/OFFにかかわらず常に出力**されます。OFF時は通常のトリム動画 `images` と並行して参照フレームとして使えます。必要な出力だけ接続してください（「最大4つ」はこの形で満たします。有効化トグルはありません）
- トグルON時はメイン出力 `images` が `single_image_1` と同じ1フレームになります（トリム範囲は無視、`frame_count` は 1、`duration` は `1 / frame_rate` 秒、**メインの `audio` は空**）
- `keyframe_audio` は **キーフレーム1（`single_frame_index`）の時刻からキーフレーム4（`single_frame_index_4`）の時刻まで**（終端は含まない）の音声です。キーフレーム間が15秒なら15秒の音声になります。トリム範囲とトグルON/OFFにかかわらず常に出力され、範囲外はクランプ、1と4が逆順なら入れ替え、同じフレームなら空音声になります。キーフレーム4枚と合わせて、生成側の音声参照にそのまま使えます
- 新規の出力・入力は既存の**末尾に追加**しているため、旧ワークフローを読み込んでも既存リンクの位置やウィジェット順・値は変わりません（新規入力は 0 で読み込まれます）

### 使い方

- ノード下部のトリムエリアにある **Frame 1〜4** の各行（スライダー／数値入力／◀▶ボタン）でフレームを選ぶ。操作した行のフレームへプレビューがシークして一時停止します。行はトグルOFFでも操作できます
- **「Single frame main output」チェックボックス**をONにすると、メイン出力 `images` が Frame 1 の1フレームだけになります
- ノードの通常ウィジェット（`single_frame_mode`、`single_frame_index`、`single_frame_index_2`〜`4`）からも直接設定できます（こちらが正の値で、DOM側UIと双方向同期します）

### 仕様

- フレーム番号は **0始まり**、動画先頭から `frame_rate` fps で数えた番号です（フレーム `i` = 時刻 `i / frame_rate` 秒）。その時刻以降で最初にデコードされるフレームを出力します
- **トリム範囲（start/end）は無視**され、動画全体から選べます
- 範囲外のインデックスはエラーにせず、**最終フレームにクランプ**します（負値は0）
- クロップ／リサイズ等の他設定はメイン出力と同じく適用されます
- 同じフレーム番号を指定した出力同士はデコードを共有します（デフォルトの全て0なら抽出は1回だけ）。ただし接続していない出力分も含め、最大4フレーム分の抽出が毎回走る点は留意してください

## Google Translate のネットワークについて

- APIキーなし: `googletrans-py` が Google Translate の無料Webエンドポイントへテキストを送信します（非公式経路のため、仕様変更で使えなくなる可能性があります）
- **フォールバック（v1.2.1）**: 無料エンドポイントはIP単位でレート制限/ブロック（HTTP 429等）されることがあり、Colab等の共有IPでは特に起きやすいです。その場合 `googletrans-py` は応答形式の想定外れで `TypeError: the JSON object must be str, bytes or bytearray, not NoneType` を投げます。本パックではこの失敗を捕捉し、`translate.googleapis.com/translate_a/single` を `client=dict-chrome-ex` → `client=gtx` の順（制限が独立している経路）で直接叩いて翻訳を継続します（長文は1500文字程度に分割）。全経路が失敗した場合は、原文を黙って返さず、原因と対処を含むエラーを表示して止まります。手動翻訳ボタン経由の場合は原文を保持したままエラーをトースト表示します
- 環境変数 `GOOGLE_TRANSLATION_API_KEY` を設定すると、公式 Cloud Translation API（`translation.googleapis.com`）を使います（この場合はフォールバックせず公式APIのみ）。課金対象になり得るので注意してください
- いずれの場合も、翻訳対象テキストが Google のサーバーへ送信されます

## セキュリティ上の注意（Load Video UI ルート）

元実装のプレビュー用ルート `/video_ui_custom_view` は絶対パス指定で動画を配信します。この抽出では動画拡張子（mp4/webm/mkv/avi/mov/m4v/flv/wmv）のみ配信するよう制限し、アップロード側もファイル名のディレクトリ成分を除去するよう堅牢化していますが、それでも**ComfyUIを外部ネットワークへ公開している環境では注意**してください（ComfyUI自体に認証はありません）。

## 検証済み / 未検証

検証済み:

- **ComfyUI実機**（マスター確認、v1.0.0時点）: 全ノードの正常動作と、実動画での単一フレーム出力
- スタブ環境テスト34件: パックの読み込みとノード4件・ルート3件・`WEB_DIRECTORY` の登録、Load Video UI の入力順序・出力順序（10出力）互換
- v1.2.1: Google Translate のフォールバック（googletransが上記TypeErrorを投げるモック→`dict-chrome-ex`で成功、`dict-chrome-ex`が429→`gtx`で成功、全滅→分かりやすいRuntimeError、長文分割、言語コード変換、手動翻訳ルートのエラー応答）をモックで確認。実ネットワークでもフォールバック経路の実翻訳を確認（`猫が好きです` → `i like cats`。このVMではgoogletrans経路自体が失敗し、フォールバックで救済されることも実地確認）
- 単一フレーム抽出ロジック単体（クランプ・時刻範囲・フレーム選択）
- ffmpeg生成の実動画（2秒/24fps、音声付き）をPyAVで実際にデコードし、通常モード／単一フレーム（30番・0番・範囲外クランプ）、4つの単一フレーム出力（モードOFFでも出力、重複インデックス、範囲外クランプ、モードONで `images` = `single_image_1`、トリム無視、クロップ適用）が該当フレームと一致すること、単一フレームモード時の音声が空であること
- v1.1.1: メイン抽出のサンプリングで浮動小数点の累積誤差により1フレーム落ちていた問題（48フレーム動画で47フレーム、途中で1フレーム重複し最終フレーム欠落）を修正。通常モードでちょうど48フレーム・重複なし、`images[i]` と単一フレーム出力のインデックス `i` が最終フレームまで一致することを実動画テストで確認（12fps化で24フレーム、0.5〜1.5秒トリムで24フレーム、framesモードでも確認）
- Show Text の通知・ワークフローへの書き戻し
- Google Translate の経路（モック）と、実ネットワークでの短文翻訳1回（`hello` → `こんにちは`、無料エンドポイント）
- 全JSファイルの構文チェック（`node --check`）
- 公式フロントエンド（`comfyui-frontend-package` 1.61.18）＋モックサーバーでのUI描画: 拡張JS読み込み、4ノード描画、単一フレームUI4行の表示と操作のウィジェット反映、Image Feed設定登録、ワークフローJSON往復

未検証:

- **v1.2.1（翻訳フォールバック追加）のComfyUI実機での動作**（実機確認待ち。Colabで429が出ていた環境での再確認が本命）
- v1.2.0: `keyframe_audio` がキーフレーム1〜4範囲（実動画テストでフレーム6→30＝1.0秒、トリム無視、単一フレームモードでも出力、逆順入れ替え、同フレームで空）になることをPyAV実デコードで確認
- Vueノードモードでの表示
- APIキー使用時の公式API翻訳
- 長尺・高解像度動画、各種コーデックでの単一フレーム抽出

## 出典・ライセンス詳細

抽出元コミット、変更点、MIT全文、GPL-3.0の扱いは `THIRD_PARTY_NOTICES.md` を参照してください。

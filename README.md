# Painted When? — 名画の「いつ描かれた？」クイズ

YouTube チャンネル [@painted-when](https://www.youtube.com/@painted-when) の動画を作る。
美術館のオープンデータから、パブリックドメインの絵画を1日1点選び、「When was this painted?」の3択クイズの縦型動画にする。

## 自動投稿(GitHub Actions)

`.github/workflows/post.yml` が1日2本、@painted-when に投稿する。
cron-job.org から `workflow_dispatch`(`scheduled=true`)で起動する。時刻は毎日 **0:59・12:59**(日本時間)(cron 式 `59 0,12 * * *`、タイムゾーン Asia/Tokyo。予備の起動はなし)。4チャンネルの割り振りと経緯は下の「投稿時刻」の表を参照。GitHub の API が一時的にエラー(502 など)を返すとその回は起動されない(予備の起動はないので、その回は抜ける。daily-check の見張りは最後の投稿から30時間で知らせるので、1回だけ抜けても気づかない。2回続けて抜けると Issue が立つ)。前の投稿から1.5時間たっていなければ何もしないので、二重投稿にはならない。
2026-11-10〜11 は1日4本にしていたが、11/12 の投稿から再生がほぼ0になった(配信が絞られた可能性)ため、2本に戻した。GitHub 自身の定期実行(schedule)は、数時間遅れるのが常で時刻が読めない
(2026-11-06 は 09:17 の予定が 15:52 に動いた)ので使わない。

1. **check**: cron-job.org からの起動は、リポジトリ変数 `AUTO_POST` が `true` のときだけ動き、今日(日本時間)
   すでに2本投稿済みか、最後の投稿から1.5時間たっていなければ止まる(`posted_today.py`)。
   手動の Run workflow はいつでも動き、このチェックもしない
2. **generate**: `art_shorts.py --source auto --history upload_history.json --tts google` で動画と `out/meta.json`
   (タイトル・説明文・タグ)を作る。美術館は Met とシカゴ美術館を1日ごとに交互にし、投稿済みの作品は選ばない
3. **upload**: `youtube_upload.py` でアップロード(カテゴリは Education、言語は英語)し、`upload_history.json` に記録してコミットする
4. 失敗したら Issue を立てる(トークン失効は `token-invalid`、それ以外は `post-failure` ラベル)

タイトルは「[連番] 」のあとに、12の型(`art_shorts.py` の `TITLES`)を番号順に回し、毎回ちがう題名にする(`video_title()`)。
2026-11-15 は3つの型(artist・guess・classic)、#28 から12の型。例:「When did Vincent van Gogh paint this? 🎨 Art Quiz」、
「Art quiz: when was “The Harvesters” painted? 🎨」、「Guess when this Monet masterpiece was painted 🎨」、
「How old is this painting? Guess the year 🎨」。画家の名前は artists.py の有名な画家のときだけ、作品名は40字以内で年(数字)を含まないときだけ使う。
埋められない型、過去と同じ題名、前の回と同じ型は飛ばす。#27 までは「When was this painted? 🎨 Daily Art Quiz」(classic)。
**2026-11-17 から、偶数番の回は元の型(classic)に戻す**(`CLASSIC_EVERY = 2`。2本に1本)。新しい型はどれも 0〜427回で、
元の型の平均 656回を下回っていたため。奇数番の回は、ほかの11の型を順に回す。
型は `upload_history.json` の `title_style` に残り、`stats.md` で型ごとの再生数を比べられる。答えはタイトルに書かず、説明文の下の方に、
作品名・作者・美術館のページへのリンク・出典(CC0)と一緒に書く。

### 使っている Google Cloud プロジェクト

**Painted When? 専用の Google アカウント**の、プロジェクト **`painted-when`** にまとめてある
(Can You Say This? など、ほかのチャンネルとは別のアカウント・別のプロジェクト)。

| 中身 | 用途 | GitHub Secrets |
|---|---|---|
| API キー `painted-when`(Cloud Text-to-Speech API だけに制限) | 読み上げ | `GOOGLE_TTS_API_KEY` |
| OAuth クライアント(デスクトップアプリ)・OAuth 同意画面「Painted When? Uploader」(本番環境) | YouTube への投稿 | `YT_CLIENT_ID` など |
| YouTube Data API v3・Cloud Text-to-Speech API の有効化 | | |

**このプロジェクトを削除すると、読み上げと投稿の両方が止まる。** 別のアカウントのプロジェクトを整理するときに間違えないこと。

### セットアップ

0. **ホームページとプライバシーポリシー**: `docs/` を GitHub Pages で公開する
   (Settings → Pages → Source「Deploy from a branch」→ Branch `main`、フォルダ `/docs`)。
   公開先は https://2000re.github.io/painted-when/ (ホーム)、`privacy.html`(プライバシーポリシー)、`terms.html`(利用規約)
1. **Google Cloud**(Text-to-Speech の API キーを作ったプロジェクト `painted-when` で):
   1. 「API とサービス」→「ライブラリ」で **YouTube Data API v3** を有効にする
   2. 「OAuth 同意画面」(Google Auth Platform)を作る
      - アプリ名 `Painted When? Uploader`、ユーザーサポートメール・デベロッパーの連絡先は自分のメール
      - 対象(User type)は「外部」
      - アプリのホームページ `https://2000re.github.io/painted-when/`、
        プライバシーポリシー `https://2000re.github.io/painted-when/privacy.html`、
        利用規約 `https://2000re.github.io/painted-when/terms.html`
      - 承認済みドメイン `2000re.github.io`
      - スコープ(データアクセス)に `.../auth/youtube.upload` と `.../auth/youtube.readonly` を追加
      - ロゴは設定しない(設定すると Google の確認が必要になる)
   3. 公開ステータスを「本番環境」にする(「テスト」のままだとリフレッシュトークンが7日で切れる)。
      確認(verification)は申請しなくてよい。自分しか使わないので、ログイン時の「確認されていません」の警告を進めばよい
   4. 「認証情報」→「OAuth クライアント ID を作成」→ 種類「デスクトップアプリ」。JSON をダウンロードする
2. **リフレッシュトークン**(ローカル PC で一度だけ):
   ```sh
   pip install google-auth-oauthlib
   python3 get_youtube_refresh_token.py client_secret_xxx.json
   ```
   ブラウザのアカウント選択で **Painted When?(@painted-when)のチャンネルを選ぶ**。表示されたチャンネル名を必ず確認する
3. **GitHub**: Settings → Secrets and variables → Actions に登録する

   | 種類 | 名前 | 値 |
   |---|---|---|
   | Secret | `YT_CLIENT_ID` | 手順2の出力 |
   | Secret | `YT_CLIENT_SECRET` | 手順2の出力 |
   | Secret | `YT_REFRESH_TOKEN` | 手順2の出力 |
   | Secret | `YT_CHANNEL_ID` | 手順2の出力。別チャンネルへの誤投稿を防ぐ |
   | Secret | `GOOGLE_TTS_API_KEY` | Text-to-Speech の API キー |
   | Variable | `AUTO_POST` | `true` で定期投稿を有効にする。手順4のテスト投稿が成功してから設定する |

4. **動作確認**: Actions → post → Run workflow で、まず `dry_run` にチェックを入れて実行し、artifact の動画を確認する。
   次に `privacy: private` で1本投稿してみる。問題なければ変数 `AUTO_POST` を `true` にする

5. **cron-job.org**(毎日の本命の起動)
   1. GitHub で fine-grained personal access token を作る(Settings → Developer settings → Personal access tokens →
      Fine-grained tokens)。Repository access は `2000Re/painted-when` だけ、Permissions は **Actions: Read and write** だけ。
      有効期限が切れたら作り直して、cron-job.org のヘッダーを差し替える
   2. cron-job.org でジョブを作る

      | 項目 | 値 |
      |---|---|
      | URL | `https://api.github.com/repos/2000Re/painted-when/actions/workflows/post.yml/dispatches` |
      | 実行スケジュール | 毎日 0:59・12:59(`59 0,12 * * *`)、タイムゾーン Asia/Tokyo(下の「投稿時刻」の表) |
      | Request method | `POST` |
      | Headers | `Accept: application/vnd.github+json`<br>`Authorization: Bearer <トークン>`<br>`X-GitHub-Api-Version: 2022-11-28`<br>`Content-Type: application/json` |
      | Request body | `{"ref":"main","inputs":{"scheduled":"true"}}` |

      成功すると HTTP 204 が返る。`X-GitHub-Api-Version: 2022-11-28` は **2028-03-10 に提供終了**なので、それまでに書き換えること

### 注意

- **新しい API プロジェクトからアップロードした動画は、YouTube の監査(audit)を通るまで非公開に固定される。**
  公開で投稿するには「YouTube API Services - Audit and Quota Extension Form」で監査を申請する
  (審査ではホームページ・プライバシーポリシー・利用規約と、アプリの使い方を聞かれる)。
  `public` を指定したのに非公開になったら、`youtube_upload.py` が警告を出し、履歴の `privacy` にも実際の公開設定が残る
- YouTube Data API の割り当て(1日あたり)はプロジェクト単位。Painted When? 専用のプロジェクトなので、ほかのチャンネルとは共有しない
- 定期実行は cron-job.org だけなので、`post.yml` を変更しても GitHub の画面でコミットし直す必要はない

## 冒頭の版の比較(2026-11-08〜11-17、終了)

冒頭を2つの版で作り、8本周期(hook, hook, base, base, base, base, hook, hook)で投稿して反応を比べた(`--variant auto`)。

| 版 | 冒頭 |
|---|---|
| `base`(今の版) | 拡大した絵と問いから始まり、選択肢は3秒あたりから順に出る。声は0.15秒から「When was this painted?」 |
| `hook`(フック版) | 最初のコマから3択と残り時間のバーを出す(読み上げに合わせて選択肢が弾む)。0秒に効果音、声は「Quick, guess the year!」 |

結果(2026-11-17 の `stats.md`、投稿から3日目の再生数): base 5本の平均 494・中央値 427、hook 7本の平均 273・中央値 185。
base の方が良かったので、2026-11-17 から `post.yml` は `--variant base` で base だけを出す。`--variant hook`・`--variant auto`
は残してあるので、手元で試すことはできる。どの動画がどちらの版かは `python tools/variants.py` で一覧にできる。

## サイト(`docs/`、GitHub Pages)

https://2000re.github.io/painted-when/ に、クイズの一覧と作品ごとのページを載せている(`site_gen.py`)。

| URL | 中身 |
|---|---|
| `/painted-when/` | チャンネルの紹介と、最新12問(`<!-- LATEST:START -->` 〜 `END` の間を自動で書き換える) |
| `/painted-when/quiz/` | 全問の一覧(新しい順) |
| `/painted-when/quiz/<番号>-<作品名>/` | 作品ごと: 埋め込んだ Shorts(youtube-nocookie)、3択(押すと正解と作品の情報が出る)、作品の画像・作品名・画家・制作年・技法・美術館へのリンク、前後の問題 |
| `/painted-when/sitemap.xml` | 検索エンジン向けのページ一覧(Search Console に登録する) |

- データは `docs/data/quizzes.json`。投稿のたびに `youtube_upload.py` が1件足してページを作り直し、upload ジョブが `docs/` もコミットする
- 画像はリポジトリに保存せず、美術館の画像配信(Met の `primaryImageSmall`、シカゴ美術館の IIIF 843px 幅)から表示する
- シカゴ美術館の画像配信は自動操作のブラウザ(HeadlessChrome)を弾くので、Playwright のスクリーンショットでは AIC の画像が空欄になる(ふつうのブラウザでは表示される)
- サイトのデータが始まる前の投稿(#1〜#17)は `python tools/backfill_site.py` で美術館の API から取り直した。選択肢は作品ごとに同じものが作られるので、動画と同じ3択になる(投稿の記録の正解とも照合)

## チャンネルの素材(`branding/`)

| ファイル | 内容 |
|---|---|
| `icon.png` | アイコン 800x800(ゴッホ「Wheat Field with Cypresses」の空に「?」) |
| `banner.png` | バナー 2560x1440(文字は中央 1546x423 に収めている) |
| `description.txt` | チャンネルの説明(英語) |

`python tools/make_branding.py` で作り直せる(美術館の API から絵を取得するので通信が必要)。

## 必要なもの

- Python 3.10以上、`pip install -r requirements.txt`(Pillow・numpy)
- ffmpeg(ffprobe も使う)
- フォントは `fonts/` に同梱(Liberation Serif / Sans、SIL OFL 1.1)

## 使い方

```sh
python art_shorts.py --demo                      # 仮画像でレイアウト確認(通信なし)。--demo-index 0〜3 で縦長・横長などを切り替え
python art_shorts.py                             # Met から今日の1点(縦型 1080x1920、3択クイズ)
python art_shorts.py --style classic             # 縦型で、クイズなしの作品紹介
python art_shorts.py --source aic --format wide  # シカゴ美術館から、横型 1920x1080
python art_shorts.py --audio narration.mp3       # 動画の長さ = 音声 + 1秒(末尾は無音)
python art_shorts.py --id 436535                 # 作品を指定(used.json に記録しない)
python art_shorts.py --still                     # 動画を作らず、サムネだけ(見栄え確認用)
```

出力(`out/`):

| ファイル | 内容 |
|---|---|
| `{日付}_{source}_{id}_quiz.mp4` | クイズの動画(縦型の既定)。読み上げありで17〜19秒、なしで13秒 |
| `..._quiz_voice.wav` | クイズの読み上げと効果音 |
| `{日付}_{source}_{id}.mp4` | 作品紹介の動画(`--style classic`。横型は `_wide.mp4`)。15秒 |
| `{日付}_{source}_{id}.jpg` | 作品画像(長辺2400pxまで) |
| `{日付}_{source}_{id}.json` | 作品情報(題名・作者・年・技法・URL・出典、クイズの選択肢と正解) |
| `{日付}_{source}_{id}.txt` | 台本(英語)。クイズで読み上げたときは、読み上げた文 |
| `..._thumb.png` | サムネ(クイズは選択肢が出て答えはまだの状態、作品紹介は全部の文字が出た状態) |
| `used.json` | 使用済みの作品。同じ作品は二度選ばない |

## 作品の選び方

- **有名な画家だけ**(`artists.py` の約90人)。毎回、画家をランダムに選び(直近10本の画家は後回し)、その画家の
  本人の作品から未使用のものを選ぶ。「工房」「追随者」「〜風」「〜の模写」などは使わない(Met の `artistPrefix`、
  作者名の書き方で判定)。2026-11 の集計では、クイズに使える作品は64人で約740点(1日2本で約1年分)
- **Met**: `v1.1/search?q=画家名&artistOrCulture=true&hasImages=true&limit=500` で候補を取り、ランダムな順に
  `v1/objects/{id}` を見て、`isPublicDomain` が true・`primaryImage` あり・分類が絵画のものを選ぶ(1人あたり最大30件)。
  旧 `v1/search` は廃止済み(410)
- **AIC**: `artworks/search?q=画家名&limit=100`(最大3ページ)から、`is_public_domain` が true・`image_id` あり・
  `artwork_type_title` が Painting のものを選ぶ。画像は `{config.iiif_url}/{image_id}/full/1686,/0/default.jpg`
- **顔のない絵を優先する**(2026-11-17〜)。2026-11-11 からは人物の絵を優先していたが、3日目の再生数の平均が
  顔あり 277(8本)・顔なし 541(4本)で逆の結果になったため(`stats.md` の `has_face`)。候補を最大8点(1人の画家から2点まで)、
  小さい画像(Met は `primaryImageSmall`、AIC は 843px 幅)で顔の検出にかけ、顔のない作品(風景・静物など)を選ぶ。
  8点とも顔があれば(または調べられなければ)最初の候補を使う(人物画も出る)。顔の有無は `upload_history.json` の `has_face` に残る
- `--any-artist` を付けると、以前の選び方(Met はハイライト、AIC は検索結果のランダムなページ)に戻る
- 日付(日本時間)+ source をシードにする。投稿済みの作品(`upload_history.json`)は選ばない
- パブリックドメイン(CC0)以外の画像は使わない。AIC の `description`(CC-BY)は取得しない
- レート制限: Met は1秒5回まで、AIC は1.1秒に1回まで。429・5xx(Met は一時的な 403 も)は待って再試行する
- `User-Agent` / `AIC-User-Agent` は環境変数 `ART_SHORTS_USER_AGENT` で変えられる(連絡先を入れておくとよい)

## クイズ(縦型の既定、`quiz.py`)

「When was this painted?」の3択。全部データから自動で作るので、解説文はいらない。

| 秒 | 画面 |
|---|---|
| 0〜0.5 | 絵の一部を画面いっぱいに映す(最初のコマから問いを表示)。顔があれば顔、なければ目立つところを自動で選ぶ |
| 0.5〜3.2 | 引いていき、額縁に収まった全体を見せる |
| 3.0〜 | 3択が順に出る。4.0〜8.0 は残り時間のバーが減る |
| 8.2 | 正解が金色に光る |
| 8.8〜13 | 題名・作者・美術館の年の表記・技法 |

- 制作年の幅(Met `objectBeginDate`〜`objectEndDate`、AIC `date_start`〜`date_end`)が10年以内の作品だけ使う。
  「14世紀前半」のような作品は選ばない(`--style classic` なら使える)
- 正解は開始の年。外れは正解から45〜220年(1500年より前はもっと広く)離し、外れ同士も離す。
  未来の年や0年にはしない。紀元前が混ざるときは紀元後に `AD` を付ける
- 選択肢は作品ごとに固定(同じ作品なら何度作っても同じ)
- 冒頭の拡大のため、画像は長辺4000pxまで残す。AIC は 1686px 幅を取り、だめなら 843px 幅にする
- 最初と最後はフェードしない(Shorts はループ再生される)
- 冒頭で拡大する場所: OpenCV の顔検出(YuNet、`models/`、MIT ライセンス)で顔を探し、いちばん目立つ顔
  (大きさ・確からしさ・中央寄り)を、顔が範囲の幅の約4割・上寄りになるように映す。確からしさ0.7未満や、
  小さすぎる顔(群衆の中の顔など)は使わない。顔がなければ、周りと違うところ(spectral residual)・色の鮮やかさ・
  模様の細かさを合わせた「目立つ部分」がいちばん多く入る範囲を映す

## 読み上げ(`narration.py`)

クイズは英語で読み上げる。台本は作品データだけから作り、声の長さに合わせて画面の場面の時刻を決める
(選択肢は読み上げに合わせて1つずつ出て、「It's 1889!」と同時に正解が光る)。長さは17〜19秒ほど
(2026-11-05、`en-US-Chirp3-HD-Charon`・1.1倍速で確認)。60文字を超える題名は読まず、作者だけ読む(題名は画面に出る)。

```
When was this painted?
Was it 1949? / 1889? / Or 1685?
Lock in your answer!            ← ここから残り時間のバー(コチコチ音)
It's 1889!                      ← 正解が光る(チャイム)
Wheat Field with Cypresses, by Vincent van Gogh.
How did you do? Tell me in the comments.   ← 上の問いが「How did you do?」に変わる
```

```sh
GOOGLE_TTS_API_KEY=... python art_shorts.py     # Google Cloud Text-to-Speech で読み上げ(キーがあれば既定)
python art_shorts.py --tts dummy               # 通信なしの仮の音で、タイミングだけ確認
python art_shorts.py --tts none                # 読み上げなし(13秒・無音)
```

- 声は `ART_SHORTS_TTS_VOICE`(既定 `en-US-Chirp3-HD-Charon`。9種類を聞き比べて選んだ)、速さは `ART_SHORTS_TTS_RATE`(既定 1.1)で変えられる。
  `en-US-Neural2-J/D/F`、`en-US-Studio-Q/O`、`en-US-Chirp3-HD-Charon/Aoede`、`en-GB-Neural2-B/C` は使えることを確認済み
- キーは `X-Goog-Api-Key` ヘッダーで送る(URL に載せない)。Claude Code のクラウド環境では、環境変数ではなく
  「Network secrets」に登録する(許可ウェブサイト `texttospeech.googleapis.com`、ヘッダー名 `X-Goog-Api-Key`、
  プレフィックスは空欄)。この場合は `--tts google` を明示して実行する。キーは Google Cloud のコンソールで作り、
  使える API を Cloud Text-to-Speech API だけに制限しておく。GitHub Actions では Secret に入れる
- 合成した音声は `..._quiz_voice.wav`、台本と各行の開始時刻は作品情報 json の `quiz.narration` に残る
- 効果音(選択肢のポン、残り時間のコチコチ、正解のチャイム)は numpy で合成している

## 作品紹介(`--style classic`、横型の既定)

- ぼかした作品を背景にし、額縁風の枠に作品を置いて、15秒かけて7%ほどゆっくりズームする
- 題名(斜体)→ 作者 → 年・技法 の順に、1秒ずつずらしてフェードイン。出典は最初から表示
- 題名は3行に収まる最大の字の大きさにし、収まらなければ … で切る。技法は2行まで
- Shorts は画面下部の約430pxと右端の約150pxにYouTubeの表示が重なるので、文字はその外に置く

## APIの確認状況

このコードは、美術館のAPIに通信できない環境で書き、あとから実際のAPIで確かめた。

2026-11-05 に実際のAPIで確認済み:
- Met `v1.1/search` は v1 と同じ `{"total", "objectIDs": [...]}` の形。`limit=500` で500件返る(ハイライトの絵画は全864件)
- AIC のフィールド名 `artist_display` / `artist_title` / `date_display` / `medium_display` / `artwork_type_title` は存在する。
  `artist_display` は `Georges Seurat (French, 1859–1891)` の1行形式なので、作者名は `artist_title` を使う
- 作品選び・画像のダウンロード(`images.metmuseum.org`、`www.artic.edu/iiif`)・動画の書き出しは Met・AIC とも通る
- 同じ日に再実行すると、`used.json` の記録から同じ作品を選び直す
- 年のフィールド Met `objectBeginDate` / `objectEndDate`、AIC `date_start` / `date_end` は数値で入っている
  (例: 「ca. 50–40 BCE」は -50 / -40)。AIC の画像は 1686px 幅も取れる(`max` は 403)
- 実物の作品(掛軸のような縦長、フレスコ、点描の横長、長い題名)で、縦型・横型とも文字がはみ出さないことを確認した

気づいた点:
- Met のハイライトには、絵画以外の分類でも `objectName` が Wall painting のフレスコや、作者不明(`Unidentified artist`)の作品が入る
- Met の画像には、撮影時の黒い余白が入っているものがある(例: ゴッホ「Wheat Field with Cypresses」)
- Shorts で横長の作品は小さくなる。額縁の右端は、YouTube の右側のボタンと少し重なることがある

## 毎日の確認(`.github/workflows/daily-check.yml`)

毎日 03:07 JST ごろ(GitHub の schedule なので遅れることがある)に動く。手動では Actions → daily-check → Run workflow。

- **投稿が止まっていないか**(`watchdog.py`): 最後の投稿から30時間以上たっていたら Issue(ラベル `post-stalled`)を立てる。
  cron-job.org のトークン切れなどで post が起動されなかったときは post.yml 自身では何も残らないので、その見張り。
  投稿が再開すると次の確認で自動で閉じる。変数 `AUTO_POST` が `true` でないときは調べない
- **再生数の記録**(`stats.py`): 全動画の再生数・高評価・コメント数を YouTube Data API で取り、`stats.json` に残す。
  比べやすいよう、投稿から1日・3日・7日の時点の値を固定して残す(この仕組みより前の動画は最新の値だけ)。
  `stats.md` に、`upload_history.json` の項目(題名の型・版・カテゴリ・形式・美術館など、あるもの)と投稿の時間帯ごとの
  3日目の再生数の平均・中央値をまとめる。使う Secrets は投稿と同じ(`YT_CLIENT_ID`・`YT_CLIENT_SECRET`・`YT_REFRESH_TOKEN`)
- **共通ファイルのずれ**(`sync_check.py`): 4つのリポジトリの main を読み比べ、同じであるべきファイル
  (`stats.py`・`watchdog.py`・`sync_check.py`・`daily-check.yml`)が違えば sync ジョブを失敗にする。
  似ているファイル(`youtube_upload.py`・`posted_today.py` など)は、違う行数を Summary に並べる。
  1つで不具合を直したら、ほかの3つにも同じ直しが要るかを見る。中身は `python sync_check.py --diff youtube_upload.py`
- `stats.py`・`watchdog.py`・`sync_check.py` は4チャンネル(Painted When?、Guess From Space、Wait, That Big?、Too Close to Tell)で同じファイル

## 題名と説明の翻訳・説明欄のリンク(2026-11-21〜)

上級者向け機能(多言語の機能・説明欄のリンク)が使えるようになったので、次を入れた。

- `locales.py`: 題名の12の型と、説明の1行目を5言語(日本語・スペイン語・フランス語・ドイツ語・ポルトガル語)に訳す。
  画家の名前と作品名は英語のまま入れる。Wait, That Big? の `locales.py` と同じ仕組み(AI は使わない)。
  `youtube_upload.py` が `part=snippet,status,localizations` で一緒に送り、400/403 で断られたら翻訳なしで投稿する
- 説明欄の終わりに、姉妹チャンネル(Wait, That Big?・Guess From Space・Too Close to Tell)へのリンク(`art_shorts.SISTERS`。
  2026-11-21 から Too Close to Tell も入れた)

## YouTube Analytics の数字(2026-11-21〜、`stats.py`)

`stats.md` に、動画ごとの平均視聴割合・登録者の増加と、日別の流入元(ショート フィードからの再生の割合)も出すようにした
(YouTube Analytics API。数字は2〜3日遅れ)。使うには、次の作業が1回だけ要る。それまでは、この部分だけ飛ばして今までどおり動く。

1. Google Cloud Console(このチャンネルのプロジェクト)で、「API とサービス」→「ライブラリ」→ **YouTube Analytics API** を有効にする
2. OAuth 同意画面の「データアクセス」に、スコープ `https://www.googleapis.com/auth/yt-analytics.readonly` を追加する
3. ローカル PC で `python3 get_youtube_refresh_token.py client_secret_xxx.json` を実行し直す(スコープに yt-analytics.readonly が加わった)
4. 表示された `YT_REFRESH_TOKEN` で、GitHub の Secrets を更新する(ほかの値は変わらない)

## 最後の終わり方(2026-11-21〜)

Shorts は最後まで見られると頭からくり返される。くり返し再生につなげやすいよう、最後の読み上げのあとの間を短くした
(Painted When?・Guess From Space は、最後に冒頭と同じ拡大した場面へ戻る)。どちらの終わり方かは
`upload_history.json` の `ending` に残り、`stats.md` で比べられる。

## 短くした・答えに出来事との比較を足した(2026-11-21〜)

平均視聴割合(YouTube Analytics)が、Wait, That Big? の 90% 台に対して、このチャンネルは 50〜70% 台だった。
答えのあと(作品名・作者・何歳ごろの読み上げ)で離れる人が多いとみて、次のように短くした(18〜24秒 → 約13〜14秒)。

- 作品名・作者・年と技法は読み上げず、画面に出すだけ(答えを言い始めたら出そろう。読める時間を `narration.READ_SEC`(2.2秒)以上とる)
- 冒頭の引き・選択肢・答えまでの待ち時間を詰めた(待ち時間 2.0 → 1.5 秒)
- 投稿記録の `ending` は `loop_short`(それまでの `loop` と、`stats.md` で比べられる)

あわせて、答えの年を、だれでも知っている出来事と比べる一文を画面(金色)と説明欄に出す(`timeline_facts.py`。
例: 「Painted about 4 years before the telephone was patented」)。出来事は教科書にのる確かなもの14個(コロンブスの到達・
アメリカ独立宣言・電話の特許・タイタニック号の沈没・月面着陸など)。制作年に幅があるときは「about」を付ける。

## 服装から当てる回(2026-11-21〜、`fashion.py`)

番号が5の倍数の回(`fashion.FASHION_EVERY`)は、人物の服・襟・帽子を手がかりに、描かれた世紀を3択
(例: 1500s / 1600s / 1700s)で当てる回にする。長さはふつうの回と同じ約15秒。

- 作品はシカゴ美術館のパブリックドメインの14点(`fashion.ITEMS`、1500〜1800年代)。世紀の境目から10年以内の作品、
  白黒の画像しかない作品は入れていない。出し終えたら、ふつうの回だけに戻る
- 冒頭は顔を入れず、服だけを映す(切り取り位置 `crop` は作品ごとに決めた)。引いていくと全体が見える
- 見出しは「FASHION CLUE QUIZ / Which century? Check the clothes!」。最後の呼びかけは「What clue gave it away?」など
- 答えのあと、出来事との比較の代わりに、服装の手がかりの一文(`clue`)を画面と説明欄に出す(読み上げない)。
  服飾史で定説になっていて、その絵に実際に描かれているものだけを書く
- 題名は `art_shorts.FASHION_TITLES` の3種類(翻訳つき)。投稿記録の `format` は `fashion`(ふつうの回は `year`)で、
  `stats.md` で比べられる
- 試すとき: `python art_shorts.py --fashion 105945 --tts dummy`(ID を省くと未使用の1点)

## 再生リスト(2026-11-22〜、`playlists.py`・`playlist_rules.py`)

投稿するたびに、合う再生リストへ自動で入れる(なければ公開で作る)。どの再生リストに入れるかは `playlist_rules.py`。
`python playlists.py --show` で、これまでの回がどこに入るかを確かめられる(通信なし)。

- 再生リストの操作には、リフレッシュトークンに `youtube` スコープが要る(`get_youtube_refresh_token.py` に追加済み)。
  権限のないトークンのままでも投稿は止まらず、ログに警告が出るだけ
- 取り直し: Google Cloud Console の OAuth 同意画面(データアクセス)に `.../auth/youtube` を足してから、
  `python get_youtube_refresh_token.py client_secret.json` を実行し、Secrets の `YT_REFRESH_TOKEN` を新しい値にする
- これまでの動画は、Actions の「playlists」を手動で1回動かすとまとめて入る(入っている動画は入れ直さない)
- `playlists.py` と `.github/workflows/playlists.yml` は4チャンネルで同じファイル(`sync_check.py` で確かめる)

## 通常動画「Art History Timeline Challenge」(2026-11-23〜、`longform.py`)

横長(1920x1080)、10問・約3分、週1本(前々日の土曜 13:29 JST ごろに作り、月曜 1:29 JST に予約公開。`LONGFORM_AUTO` が `true` のときだけ)。
右に額縁に入った作品、左の帯に問題・3択(年)・5秒のカウントダウン。作品の一部から引いて全体を見せ、答えのあとに
題名・作者・年と技法・出来事との比較(`timeline_facts.py`)。最後に10点を制作年の順に年表に並べる。

- 作品は有名な画家(`artists.py`)の本人の作品。1人の画家は1点、1つの世紀は3点まで。Met とシカゴ美術館を交互に
- Shorts と過去の通常動画で使った作品は使わない。Shorts も通常動画で使った作品を選ばない
- チャプターは「Painting 1」などにして、答えは書かない。答えは説明欄の下の方にまとめる
- サムネイル a(投稿のときに設定)・b・c(Artifacts から「テストと比較」用)。再生リスト
  「Art History Timeline Challenge: Full Quizzes」に入り、Shorts の説明欄にいちばん新しい公開の回のリンクが出る
- 試す: `python longform.py --tts dummy --rounds 3 --source aic --history /nonexistent --out out_long`

## 投稿時刻(2026-12-06〜)

視聴者の半分以上がアメリカなので、8本ともアメリカ東部の 10時〜23時(日本時間 0時〜13時)に出す(タイムゾーン Asia/Tokyo。予備の起動はなし):

| チャンネル | 投稿(日本時間) | アメリカ東部 | cron 式 |
|---|---|---|---|
| Painted When? | 0:59・6:59 | 10:59・16:59 | `59 0,6 * * *` |
| Too Close to Tell | 3:44・9:44 | 13:44・19:44 | `44 3,9 * * *` |
| Guess From Space | 6:29・12:29 | 16:29・22:29 | `29 6,12 * * *` |
| Wait, That Big? | 3:14・9:14 | 13:14・19:14 | `14 3,9 * * *` |

(2026-12-06 に変更。12/5 の時点で、Painted When? は 0:59 の回が 12:59 の回の約2.5倍、Wait, That Big? は 9:14 の回が 21:14 の回の約1.4倍
見られていた。夜の回はアメリカの深夜・早朝に当たっていた。2026-11-30〜12-05 は Painted When? 0:59・12:59、Too Close to Tell 3:44・15:44、
Guess From Space 6:29・18:29、Wait, That Big? 9:14・21:14。それより前は Painted When? 0:17・12:17、Too Close to Tell 3:08・15:08、
Guess From Space 6:04・18:04、Wait, That Big? 9:23・21:23 の3時間おき)

cron-job.org からの起動が失敗するとその回は抜ける(daily-check の見張りは最後の投稿から30時間で知らせるので、1回だけ抜けても気づかない。
毎日の報告で抜けた回を確かめている)。
## 通常動画の予告編の Short(2026-11-24〜、`art_shorts.teaser_plan`)

通常動画(Art History Timeline Challenge)を投稿してから3日以内の最初の Shorts の回を、その通常動画の予告編にする(週1本。本数は増やさない)。
Wait, That Big? と同じ仕組み。

- 通常動画の問題から1問(最初の2問と、Shorts に出したものは避ける)を、いつもの Shorts と同じ形で答えまで見せる
- 最後の約2秒、上に「Painting 3 of 10 · Timeline Challenge #1 / Play all 10 paintings!」の帯を重ね、最後の一言は「That was painting N. Want M more? Tap the link to play the full challenge!」
- 説明欄の1行目に通常動画のリンク。投稿記録の `teaser` に通常動画の番号が入る(同じ回の予告編は1本だけ)
- **YouTube Studio で、その Short の「関連動画」に通常動画を設定する**(API ではできない。画面にタップできるリンクが出る)

## 通常動画の予約投稿(2026-11-24〜、`longform.scheduled_publish`)

通常動画は、前々日の土曜 13:29 JST ごろに GitHub の定期実行で作って非公開で上げ、月曜 1:29 JST に YouTube が公開する(YouTube Data API の `publishAt`)。
GitHub の定期実行は数時間遅れることがあるので、公開の36時間前に作っている(経緯: 2026-11-24 に予約投稿を始め、11-26 に作るのを前日に早め、11-28 に公開を 19:13 から朝 8:13 に、11-30 に今の曜日と時刻に変更し、作るのを前々日にした)。

- 定期実行が遅れて、公開の時刻の10分前を過ぎていたら、すぐ公開する。日付をまたいで遅れたときも、来週にはせずすぐ公開する
- 投稿記録(`longform_history.json`)の `publish_at` に公開の時刻が入る。Shorts の説明欄のリンクと予告編の Short は、
  公開の時刻を過ぎてから(公開前の動画を案内しない)
- 手動実行は今までどおり、選んだ公開設定ですぐ上げる(予約しない)

## 人物画を冒頭は顔以外で出して比べる(2026-11-26〜)

冒頭に顔のアップが出る回は弱かった(3日目の平均 276、顔のない絵は 478)。一方、人物画でも冒頭は服だけの服装の回
(#40)は 642 と一番見られた。そこで:

- 冒頭のアップは、どの回も顔を避ける(`quiz.pick_detail(avoid_faces=True)`。顔の枠に重なる範囲を大きく減点し、
  服・手・装飾など目立つ部分を選ぶ)。引いていくと全体(顔も)が見える
- ふつうの回の偶数番は人物画(顔のある絵)を、奇数番は顔のない絵を優先して選ぶ(`choose_famous(want_face=...)`)
- 投稿記録の `variant` は、人物画なら `portrait`、顔のない絵なら `base`。`stats.md` の variant の表で比べる


浮世絵の回(2026-11-28〜): 6本に1本(番号が6の倍数の回。服装の回と重なったら次の回)、シカゴ美術館のパブリックドメインの浮世絵(北斎・広重・歌麿など)から作られた年を当てる。ukiyoe.py。再生リスト「Ukiyo-e Quiz: Guess the Year of Japanese Woodblock Prints」に入る。

サイトの作品画像は、週1回 site_images.py(.github/workflows/site-images.yml)が開けるかを確かめ、美術館が画像を差し替えて開けなくなったものは URL を取り直す。開けない間は「Image not available」と出る(site_gen.on_error)。

冒頭の帯の比較(2026-11-28〜): 番号を4で割った余りが1・2の回は、上の暗い帯に問いと3つの年を最初のコマから出す(quiz.Quiz の header)。投稿記録の category が header / plain。stats.md の category で比べる。

裸体の作品は出さない(2026-11-28〜。art_shorts.is_nude)。美術館の主題のタグ(Met の tags、シカゴ美術館の term_titles・subject_titles)に nude などがある作品と、題名に Nude・Bathers・Venus などがある作品を、Shorts・浮世絵の回・通常動画の作品選びで除く。

予告編の Short は 2026-11-28 にやめた(art_shorts.TEASER_ENABLED = False)。

「どっちが先に描かれた？」の回(2026-11-29〜。pair.py): 7本に1本(番号を7で割った余りが4の回。予告編・服装・浮世絵の回が先)。有名な画家の絵を2枚(別の画家・制作年の差 25〜250年)上下に並べ、先に描かれた方を当てる。投稿記録の format が pair、2枚目は key2。再生リスト「Which Came First? Painting Pairs Art Quiz」に入る。

## 2026-12-05 のまとめで決めたこと

- **冒頭の帯の比較をやめた**: 帯ありの回の3日目が平均 557(3本)、帯なしが 920(4本)。同じ時間帯どうしでも帯なしが上で、
  平均視聴割合も帯あり 85%・帯なし 134%。全部の回を帯なしにする。`--opening header` で作ることはできる
- **通常動画の定期投稿をやめた**: 2本の再生が 8・3 回だった。`longform.yml` の定期実行(schedule)を外した(手動では動かせる)。予告編はもともと止めている
- **次の実験: 人気の画家を少し多めに**(`art_shorts.popular_artists`): 2本以上出た画家のうち、3日目の再生数(なければ投稿72時間後の
  再生数)の平均が全回の中央値の1.5倍以上の画家を「人気の画家」とし、選ばれやすさを1.5倍にする。12/5 の時点ではモディリアーニ
  (1,027・904)とゴーギャン(1,276・837)。数字は毎回 stats.json から計算し直すので、人気の画家は増えたり減ったりする。
  直近に出た画家を後回しにする決まりはそのまま。しばらくほかの変更は入れない

### 同じ日の追記: 通常動画を「〇〇を描いた順に」にして再開(`artist_long.py`)

ユーザーの依頼で、通常動画をクイズから「〇〇を描いた順に」に変えて、定期投稿を再開した(土曜 4:29 UTC に作り、月曜 1:29 JST に公開)。
1人の画家の作品を描いた順に6点(`artist_long.ORDER` の順、そのあと artists.FAMOUS の残り)。約90秒。11/30 のサンプル(モネ)が好評だった形。

- 作品・制作年・生没年はシカゴ美術館のデータだけ(パブリックドメインの絵画、本人の作品、裸体は除く)。年代が散らばるように6点
- 生没年が読めれば「age about 〇」と一生の帯を出す。読めなければ出さない
- 6点そろわない画家は次の画家にする(1回に6人まで)。投稿記録の `artist` に画家
- 試す: `python longform.py --history longform_history.json --tts dummy --out out_long`(`--quiz` で前のクイズ)

## 画家のリクエスト(12/5 の議題9、`artist_requests.py`、今はオフ)

WTB の国のリクエストと同じ作り。`scan_requests.py`(毎日 `.github/workflows/requests.yml`)が最近30本のコメントから有名な画家
(artists.FAMOUS。フルネームと名字。「Van Gogh」「monet」など)を拾い、`requests_candidates.md` に一覧を作る。その回の画家は数えない。
コメントを読むには Secret `YT_API_KEY`(YouTube Data API v3 だけに制限した API キー)が要る。なければ何もしない。

出したい画家を `requests.json` に書き足す(例: `[{"id": 1, "artist": "Claude Monet", "note": "#60 のコメント", "added": "2026-12-20"}]`)。
`artist_requests.ENABLED` が True のとき、「何年に描かれた？」の回で、まだ出していないリクエストの画家の作品を先に出す(`priority: true` を先に)。
題名の頭に「Viewer request:」、説明欄の最初に「Requested in the comments」。投稿すると `done` と `video_id` が入る。
人気の画家の実験(12/5〜)が終わってから True にする。

## 2026-12-05: 「1チャンネル1つずつ」の決まりをやめ、12/5 に作った仕組みをすべてオンにした

ユーザーの依頼。結果は 12/19 の確認で、オンにした日(12/5)の前後で比べる(どれが効いたかは切り分けにくい前提)。
Shorts のサムネイル(`youtube_upload.SHORTS_THUMBNAIL = True`)もオン。

## アスキーアートで画家当て(2026-12-06〜、`ascii_quiz.py`)。浮世絵の回はやめた

浮世絵の回(`ukiyoe.ENABLED = False`)は再生が中央値並みかそれ以下だったのでやめ、同じ枠(6本に1本。服装の回と重なったら次の番号)を
アスキーアートの回にした。有名な画家のパブリックドメインの絵を文字だけで描き、「Who painted this?」を3択で当てる。

- 流れ: 粗い緑の文字を1行ずつ打ち出す → 「Let's add more detail.」で細かい文字 → 色付きの細かい文字 → 3・2・1 → 本物の絵と、題名・画家・年
- 作品は art_shorts.choose_famous(シカゴ美術館、顔のない絵を優先、直近の画家は後回し)。外れの選択肢はほかの有名な画家から2人
- 題名・画家・年は美術館のデータだけ。文字は LiberationMono(SIL OFL、`fonts/`)
- 投稿記録の format が `ascii`。再生リスト「ASCII Art Quiz: Guess the Painter From Text」
- 試す: `python art_shorts.py --source auto --variant base --history upload_history.json --tts dummy --ascii --out /tmp/x`

## 閲覧注意の作品を出さない(2026-12-07〜、`art_shorts.is_disturbing`)

アスキーアートの回 #72 にジェリコーの「Head of a Guillotined Man」(ギロチンにかけられた男の首)が出たので、閲覧注意の作品を除く。
美術館のタグ(blood・death・corpse・execution・torture・massacre・skull など)か、題名(guillotine・executed・beheading・severed・dead・
death・massacre・martyrdom・Judith・John the Baptist・Salome・skull・crucifixion・entombment・lamentation・pietà など)で判定する。
宗教画の「磔刑」「哀悼(ピエタ)」なども、死や傷を描くので念のため除く。裸体の除外(is_nude)と同じ所で効くので、Shorts のすべての形式と
通常動画(描いた順に)で除かれる。

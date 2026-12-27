# にゃんわん通信ポータル YouTube自動スライドショー設定ガイド

## 1. リポジトリにファイルを配置（これだけで動画自動生成は動きます）
このZIPの中身（`.github/` と `scripts/`）をそのまま `officenomu/nyanwan-portal` リポジトリの直下にアップロード（コミット）してください。

- この時点で GitHub の **Actions** タブ → **「里親募集スライドショー自動生成＆YouTube投稿」** → **「Run workflow」** を押すと、ポータルに今出ている掲載（`snapshot.json`）からスライドショー動画が自動生成され、ダウンロードできます。**YouTubeの設定が済んでいる場合は、手動実行でもYouTubeに公開で投稿されます。**
- BGMは、使ってよい音源（mp3 / m4a / wav）を `scripts/bgm/` に置くと、ファイル名の順に週替わりで使われます。何曲でも置けます。`05-曲名.mp3` のように、続きの番号を付けてください。前後の無音と音量差は自動で整えます。

## 2. YouTube自動アップロードを有効にする（初回のみ約5〜10分）
1. [Google Cloud Console](https://console.cloud.google.com/) でプロジェクトを作成し、**YouTube Data API v3** を有効にします。
2. 「OAuth 同意画面」を外部（テスト）で作成し、テストユーザーにご自身のGoogleアカウントを追加します。
3. 「認証情報」→「OAuth クライアント ID」→「デスクトップ アプリ」を作成し、`client_secret.json` をダウンロードします。
4. 手元のPCで `scripts/get_youtube_token.py` を1回実行し、表示された3つの値を GitHubリポジトリの **Settings → Secrets and variables → Actions** に登録します。
   - `YOUTUBE_CLIENT_ID`
   - `YOUTUBE_CLIENT_SECRET`
   - `YOUTUBE_REFRESH_TOKEN`

## 3. 運用イメージ
- 毎週日曜 朝10時（または手動実行時）に、募集中の子だけの最新動画が YouTube へ自動アップロードされます（初期設定は「非公開」）。
- スマホの YouTube Studio アプリで内容を確認し、問題なければ「公開」に切り替えるだけで完了です。

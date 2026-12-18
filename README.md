# にゃんわん通信ポータル

高知の保護犬・保護猫の里親募集、迷子情報、譲渡会などのイベントを、団体ごとのページとあわせてまとめるサイトです。GitHub Pagesで公開しています。

## ファイル

- `index.html` … サイト本体（検索・団体ページ・詳細表示）
- `data.json` … 掲載データ（里親募集・迷子・イベント）
- `orgs.json` … 団体の一覧（名前・紹介文・SNSリンク）。`id` が団体ページのURL（`#g-<id>`）になる
- `img/` … 写真
- `scripts/import_muse.py` … Museの回答を `data.json` に取り込むスクリプト

## 更新のしかた

1. Museに依頼文を送り、直近1週間の投稿を「--- 区切り・項目: 値」の形式でまとめてもらう
2. その回答をClaudeに渡す
3. Claudeが `scripts/import_muse.py` で取り込み、重複と終了済みイベントを除いて反映する

`data.json` の1件の項目:

| 項目 | 意味 |
| --- | --- |
| t | 種別（adopt=里親募集 / lost=迷子 / events=イベント） |
| st | 状態（保護中・譲渡決定・探しています など） |
| name, sp, sex, age | 名前・種類（猫/犬）・性別・年齢 |
| area, place, date | 市町村・場所・日付（YYYY-MM-DD） |
| org | 団体名（`orgs.json` の name と同じ） |
| txt, url, img | 説明・元の投稿URL・写真ファイル名（`img/` の中、拡張子なし） |
| added | 取り込んだ日（7日以内は「新着」表示） |

団体A〜E（仮）は、旧Wixサイトの写真の登録元ごとに仮で分けたものです。実際の団体名がわかったら `orgs.json` と `data.json` の `org` を書き換えます。

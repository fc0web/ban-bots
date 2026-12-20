# data/sougou/ — 全般・統合サイトの書き出し先

このフォルダは、Claude のスケジュール済みタスク (別の Claude session が動かす) が、各アーティファクトの中身を読んで書き出す場所です。rei-aios.pages.dev/tools/sougou/ 以下のページはここを `raw.githubusercontent.com` から読んで表示します。

- 書き込み元: Claude の集約タスク (別 session)
- 読み取り元: rei-aios 側 /tools/sougou/ の共通 viewer
- 更新頻度: daily / weekly の二通り (項目ごとに `registry.json` で指定)

## 形

- **`registry.json`** ― どの項目を載せるかの一覧。英小文字ハイフンの `id`、日本語名 `name_ja`、種類 `kind` (盤 / 検査票 / 探索 / 台帳 / 候補帳 / placeholder)、元のアーティファクト URL `source_artifact`、公開範囲 `scope` (full / summary / exclude / placeholder)、更新頻度 `update_frequency`、ページパス `page_path`、注記 `note`。各欄の意味は `registry.json` の `_schema.field_notes` にも書いてあります。
- **`<id>.json`** ― 各項目の中身。下記の形。
- **`README.md`** ― この説明。

### `<id>.json` の必須欄

```json
{
  "id": "waza-ban-sougou-kakutougi",
  "name_ja": "技の盤 ― 総合格闘技",
  "kind": "盤",
  "scope": "full",
  "source_artifact": "https://claude.ai/artifact/SF4zFcnchqe94TGFwHsExK",
  "exported_at": "2026-12-21T06:00:00+09:00",
  "summary": {
    "verdict": "良好",
    "count": 128,
    "last_updated": "2026-12-20",
    "note": "最新の書き出しは 2026-12-20 分 (128 技)。前回から 3 件追加。"
  },
  "data": {
    "RECORDS": [
      { "name": "...", "fact": "...", "src": [ "..." ] }
    ]
  }
}
```

- `id` ― `registry.json` の該当 id と同じ値。
- `name_ja` ― `registry.json` の `name_ja` と同じ値。表示側は自分の値を優先。
- `kind` ― `registry.json` と同じ (盤 / 検査票 / 探索 / 台帳 / 候補帳 / placeholder)。
- `scope` ― `registry.json` と同じ (full / summary / exclude / placeholder)。
- `source_artifact` ― 元のアーティファクト URL (または null)。
- `exported_at` ― 書き出し時刻。ISO 8601 (`YYYY-MM-DDTHH:MM:SS+09:00`)。これが未来の日付や形違いだと書式検査で落ちる。
- `summary` ― 一覧に出す要点。
    - `verdict` ― 「良好」「要注意」「準備中」等の一言判定 (null 可)。
    - `count` ― 件数 (整数、null 可)。
    - `last_updated` ― データの元の最終更新日 (`YYYY-MM-DD` 文字列、null 可)。
    - `note` ― 一言メモ (null 可)。「まだ書き出されていません」等。
- `data` ― 実際の中身。
    - `scope == "full"` のときだけ入れる。
    - **中の形は項目ごとに違ってよい**。例: 技の盤は `data.RECORDS[]`、学習盤は `data.W[]`、資格盤は `data.ITEMS[]` + `data.runs[]` 等。書式検査はこの中までは踏み込まない。
    - `scope == "summary"` または `scope == "placeholder"` のときは `data` を入れない (空オブジェクト `{}` でもなく、欄自体がない状態)。

## 書き出しが追いついていない項目

まだ `<id>.json` が無い項目は、集約タスクが最初に走ったときに作る。そのときは `summary.note` に `"まだ書き出されていません"` を入れた最初の 1 枚だけを置く。`data` は入れない。

## 例

- 全部 (full) の例: 「技の盤 ― 総合格闘技」
    - `scope = "full"`
    - `data.RECORDS[]` に技 (名前・内容・出典 URL) を並べる。
- 要約 (summary) の例: 「光遺伝学 派生機器 検査票」
    - `scope = "summary"`
    - `data` 欄なし。`summary.verdict`, `summary.count`, `summary.last_updated`, `summary.note` だけで十分。
- 候補 (未承認) の例: 「データ用語の物差し 照合候補」
    - `scope = "full"` だが `summary.note` に 「候補 (未承認)」 と 必ず 入れる。viewer 側も `note` に「候補 (未承認)」の文字列があれば ラベルを上に出す。
- placeholder の例: 「未解決盤 毎日の差分候補」
    - `scope = "placeholder"`
    - `data` 欄なし。`summary.note = "準備中"`。

## 守ること

- `claude.ai/artifact/...` の内容をそのまま他所に転記する前に、内容は秘密扱いのものが混ざっていないか一度見る。
- holdout テストのような検査票では、中身・ハッシュは `data` に入れない (viewer も見えない)。
- `data.summary.note` に書く日付は、内容の元の最終更新日を使う。file の `exported_at` は書き出しのタイミング。
- INTAKE_TOKEN や PC パス、API キー、個人の連絡先は入れない。
- ban-bots の `registry/bans.csv` は盤ボットタブ (ban-bots-0c) だけが触るファイル。この集約タスクは **読まない** (別の盤の目録 `ban-no-mokuroku` の書き出しで別途集約される)。

## 書式検査

`.github/workflows/sougou-check.yml` が `data/sougou/**` の push と PR に対して走り、下記を検査する。

- 必須の欄が全部あるか (id / name_ja / kind / scope / source_artifact / exported_at / summary)
- `exported_at` が ISO 8601 形式か (`YYYY-MM-DDTHH:MM:SS` + offset)
- `scope == "summary"` または `scope == "placeholder"` なのに `data` が入っていないか
- `scope == "full"` なのに `data` 欄がない (まだ書き出されていない placeholder の場合は OK、`summary.note` に 「まだ書き出されていません」 が入っているか で区別)
- `id` が `registry.json` に 存在する項目か
- `kind` と `scope` と `source_kind` が 決められた値か

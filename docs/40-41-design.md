# 機器 40・41 設計メモ

草案、2026-11-25（作成）／2026-11-26（決定の反映、履歴の埋め戻しと低データ除外の追記）。

- 機器 40（予測器）：毎日の summarize 直後に翌日の予測を記録し、翌日の結果が出たら点数を付ける。**決定済み、実装着手中。**
- 機器 41（増幅器）：毎日のニュース盤の候補を「確かめる価値の高い順」に並べ替える。**決定済み、実装はラベルが集まってから。**

## 共通の決まり

- 既存の `daily.yml` の中で動かす。新しい cron は足さない。
- 有料 API は使わない。ローカル LLM は後の段階で検討する（当面は規則だけ）。
- 較正が済むまで「未較正」と明示する。
- どちらも既存の考え方の組み合わせ。新規手法とは名乗らない。
- 予測と並べ替えの結果は、本体の `data/<ban>/*.json` を書き換えずに別ファイルに置く。
- **採点の前に、予測ファイルが前日の commit から変わっていないこと（git 上のファイルの指紋）を確かめ、変わっていたら採点せずに記録する。**

---

## 機器 40：予測器（決定版）

### 入出力

- 入力（当日の summarize の時点で揃うもの）
  - 各盤の過去 30 日分の `after_filter`, `records_delta`, `status`
  - 現在の `streaks.zero_filter`, `streaks.zero_new`
  - 稼働日カレンダー（`runner/summarize.py:is_jst_workday`）
- 出力（翌日 1 日分の予測）
  - `after_filter` の範囲 `[low, high]`（**80% 経験分位区間**）
  - `records_delta` の範囲 `[low, high]`（**80% 経験分位区間**）
  - 状態分布 `{ok: p1, warn: p2, ng: p3, stale: p4}`（和 = 1、Laplace スムージング）

### 台帳とファイル置き場

```
predictions/
  <YYYY-MM-DD>.json         ← target_date の予測（D-1 の summarize 直後に書く）
  <YYYY-MM-DD>-score.json   ← target_date の summarize 後に書く
status/history.jsonl        ← 盤・日ごとの status 時系列（1 盤 1 行/日、append）
```

- D-1 の daily commit に `<D>.json` を含める。**ファイルを後から書き換えない**（固定）。
- **`predictions/` は削除せず、ずっと残す**（`DATA_RETENTION_DAYS` の対象外、`prune_old_data` は `data/` しか見ない）。
- `<D>-score.json` は翌日 D の summarize の中で 1 回だけ生成。再実行しても同じ内容に。
- `status/history.jsonl` は 1 行 1 盤 1 日分、同じ日付の再実行は差し替えで idempotent。

### 指紋チェック（fingerprint check）

採点の前に `predictions/<today>.json` が前日の commit から変わっていないことを確認する：

- `git log --format=%H -- predictions/<today>.json` の行数が **1 でない** → 書き換え検出
- `git diff --quiet HEAD -- predictions/<today>.json` が **非ゼロ** → 作業ツリーで変更あり
- どちらか失敗したら採点せず `fingerprint_check.ok = false` と理由を score ファイルに書き、`per_ban` は空にする。

### 基準との比較

| 基準            | 中身                                              |
|-----------------|---------------------------------------------------|
| baseline-last   | 前日と同じ値を出す（範囲は ±0、状態は確率 1 で前日のもの） |
| baseline-med7   | 直近 7 日の中央値、範囲は min〜max、状態は最頻値 |

点数は盤ごと・基準ごとに **14 稼働日** の移動窓で記録。較正状態とは独立に基準比を朝の報告に出す。

### 点数の付け方

- 状態分布：Brier score  `Σ(p_i - 1_{i=actual})²`（3〜4 クラス合計を 1 日 1 盤で記録）
- 範囲：
  - `coverage_hit = 1 if low <= actual <= high else 0`
  - `miss = 0 if hit else min(|actual-low|, |actual-high|)`
  - **範囲に入った割合（hit_rate）と、それが 80% にどれだけ近いか（`proximity_to_80pct = 1 − |hit_rate − 0.8|`）** を記録
- 起動の遅れ：当面見送り（GitHub Actions の遅延はこれまで 4〜8 時間の幅が大きく、朝の報告には影響小、別タスクで扱う）

### 較正の目安（確定）

- **14 稼働日固定**。それ未満は `uncalibrated`。
- **基準に負け続けても止めない**。事実（勝ち／負け／引き分け）を出し続ける。
- 朝の報告には **1 行**：`較正日数 N / vs baseline-last=... / vs baseline-med7=... / hit_rate=...（proximity=...）/ status=calibrated|uncalibrated`

### 低データの日は hit_rate / proximity から除外（2026-11-26 追記）

- 予測のもとになった過去日数のうち **status が分かる日数 (`status_known_days`)** が **7 未満** の予測は、採点は普通に行うが、**較正の `hit_rate_ranges` と `proximity_to_80pct` の計算には数えない**（履歴 1 行では区間が 1 点に潰れるため、本来の 80% 区間として扱えない）。
- `vs_last` と `vs_med7` を支える Brier 平均には含める（これらは範囲ではなく一点の確率予測の比較なので低データでも意味がある）。
- `summary.json` の `per_ban` に `excluded_lowdata_days`（除外した日数）を出す。

#### 2026-11-29 ルール変更：低データ判定を `history_days` から `status_known_days` へ

**なぜ変えたか。** 2026-11-26 の埋め戻し（`scripts/backfill_history.py`）で 11/17〜11/25 の 9 日分を `status: null` で足したあと、各盤の `history_days` は 11 まで届いていた。当初のゲートは `history_days >= 7` だったので、`history_days = 11` の予測は「low-data ではない」と見なされ、較正の `hit_rate_ranges` が計算されていた。しかし実際に status が分かるのは **その日の 1 行だけ**（埋め戻しの行はすべて `status=null` で `_laplace_probs` は中立に落とす仕様）で、`status_probs` が意味を持つ分母は 1。11/27・11/28 の score ファイルを見返すと `history_days = 10〜11` でも `status_known_days = 0〜1` で、較正が「ほぼ 1 日分のデータで当たり率を出す」形になっていた。当初の意図（`history_days` と `status_known_days` が一致する前提で設計していた）に戻すために、2026-11-29 の変更で低データ判定のキーを `history_days` → `status_known_days` に切り替えた。しきい値は 7 のまま。

**変更の範囲。**

- `forecast.calibration_for_ban` の low-data 分岐は `status_known_days` を参照する（`runner/forecast.py`）。
- `forecast.score_one` は予測から `status_known_days` も score 行に転記する。
- ルール変更前（〜2026-11-28）に書かれた既存の score 行 (`predictions/2026-11-27-score.json`, `predictions/2026-11-28-score.json`) には `status_known_days` フィールドが無い。読み出し側は `r.get("status_known_days", 0)` で 0 と見なし、**low-data として自動的に除外**する。これらの日はもともと埋め戻しで status が偏っていたので、除外になるのは望ましい挙動。過去の score ファイルは **書き換えない**（指紋チェックの前提が崩れるため）。
- 動きの変化：11/29 以降の `summary.json.forecast.per_ban[*].excluded_lowdata_days` は当面 `days_scored` と同じ値になり、`hit_rate_ranges` と `proximity_to_80pct` は `null` に戻る。各盤で実運用の status が 7 日ぶん貯まった時点で、ここが再び数字に戻る見込み。

### 仕組みが壊れた日は採点から外す（2026-11-28 追記、案のみ、未実装）

2026-11-27 の daily は、取得そのものは 9 盤とも成功していたのに、summarize
が `status/history.jsonl` を shard のファイルと取り違えて読み、全盤を
`ng / source_ok=false (no detail)` と記録してしまった。この日の実測は盤の
挙動ではなく仕組みの故障なので、較正と予測の勝ち負けの集計からは外したい。
以下は案のみで、今回は実装しない。

- **印**：summary.json の `ran_today > 0 かつ ng == ran_today` を満たす日を
  「仕組みが壊れた日 (`broken_run`)」とみなし、`status/history.jsonl` の
  その日の行に `"broken_run": true` を付ける。既存の `backfilled` と同じく
  実 run の行とは別建ての印。
- **採点を飛ばす**：`forecast.run_forecast` の入口でその日が `broken_run` と
  判定された場合、`score_one` を呼ばずに `predictions/<D>-score.json` には
  `{"skipped": "broken_run", "fingerprint_check": {"ok": …}}` だけ書く。
  指紋チェックは普段どおり走らせる（予測ファイルが書き換えられていないか
  は壊れた日でも確かめたい）。
- **較正の分母から外す**：`calibration_for_ban` が score ファイルを読むとき、
  `skipped == "broken_run"` の日は `days_scored`・`hit_rate_ranges`・
  `proximity_to_80pct`・`vs_last / vs_med7` の Brier 平均のいずれからも
  数えない。低データ日除外 (`MIN_HISTORY_FOR_CALIBRATION`) と直交する扱い。
- **朝の報告**：壊れた日は盤ごとの 1 行に `broken_run` と出す。較正日数 N は
  据え置き（`broken_run` で足踏みする）。

#### 11/27 の既に書かれた記録の扱い

いま `status/history.jsonl` には、11/27 の 9 行が `status: "ng"` で入って
おり、`predictions/2026-11-27-score.json` には actual が af=0, records_delta=0,
status=ng で記録されている。どちらも後から書き換えると指紋チェック
（`git log --format=%H -- predictions/<today>.json` が 1 行であること）の
前提が崩れるので、**消したり書き換えたりはしない**。代わりに、次の実装時
に history.jsonl の 11/27 の 9 行へ `"broken_run": true` を足し、
`predictions/2026-11-27-score.json` の横に `predictions/2026-11-27-skip.json`
を作って「あの日の採点は較正から外す」という注記だけを置く。較正の計算は
score ファイルと skip ファイルの両方を見て、`skip` があればその日を分母から
外す、という形にする。score ファイルそのものは `fingerprint_check.ok=true`
の記録として残す。

### 履歴の埋め戻し（2026-11-26 一回限り）

`status/history.jsonl` は 11/26 から書き始めたため、初日の予測は履歴 1 行で動いた。あと付けで 11/17〜11/25 の分を補う：

- `scripts/backfill_history.py` を一度だけ走らせて、`data/<ban>/<日付>.json` の `fetch_stats.after_filter` と `fetch_stats.new_today` から `af`, `new` を埋める。
- `status` は信頼できる当時の記録が無い場合 `null` にし、`forecast.py` の `status_probs` と `baselines` は **`null` の行を数えない**。
- 埋め戻した行には `"backfilled": true` を付ける。
- スクリプトは「今日の分を data から再計算 → `history.jsonl` の今日の行と一致を確認 → 一致したときだけ過去を書く」の順で走る。不一致なら停止して報告する。
- 既に作られた `predictions/<D>.json` は後から書き換えない（指紋チェックのため）。そのため、`history_days=1` で作られた予測は翌日の採点では低データ扱いになる。

### 表示先

朝の報告の各盤の行の末尾に 1 行だけ追加。盤目録 (`mokuroku.json`) の `alert_count` 計算は触らない。

### 既存手法との関係

- 持続性ベースライン（前日と同じ）は気象予報の null model。
- Brier score は 1950 年の多クラス確率予測の定番。
- 経験分位で区間を作る方法は conformal prediction の最単純形。
- 移動窓評価は時系列予測の基本。

これらの組み合わせで、新規性は無い。

### 動く場所

- `.github/workflows/daily.yml` の summarize ジョブの中で、`runner/forecast.py` を 1 回呼ぶ。新規 cron なし。
- 出力ファイルは既存の `git add status data` と同じ step で commit に含める（`predictions/` は明示追加）。

---

## 機器 41：増幅器（決定版、設計のみ）

### 入出力

- 入力：当日の `data/news-ban/<日付>.json` の `records`（24 件前後、重複除去済み、時系列降順）
- 出力：
  - 件ごとに `rank_score`（整数、高いほど確かめる価値が高いと見積もる）と `rank_reasons`（効いた規則名の配列）
  - 並べ替え後の順序（rank_score 降順、同点時は元の順序）
- 本体 `records` は触らない。別ファイルに書く。

### 台帳とファイル置き場

```
data/news-ban/
  <YYYY-MM-DD>.json         ← 本体。触らない
  <YYYY-MM-DD>-amp.json     ← 並べ替え後 [{id, url, rank_score, rank_reasons}]
labels/
  <YYYY-MM-DD>.jsonl        ← 本人のラベル（週末まとめて付ける）
labels/sampled/
  <YYYY-MM-DD>.jsonl        ← ラベルを付ける候補、各日 10 件、無作為抽出
```

### ラベル付けの運用（確定）

- ラベルは**本人のみ**、**週末にまとめて**付ける。
- 粒度：**2 値**（価値高 = 1 / 普通 = 0）。
- 1 日あたり **10 件を無作為抽出**して `labels/sampled/<日付>.jsonl` に書き出す。増幅器の順位・点数は見せない形で並べる（上位だけにラベルを付けると recall が測れないため）。
- 本人は `labels/sampled/<日付>.jsonl` を見てラベルを `labels/<日付>.jsonl` に書く。

### 始めの規則（無料・ローカル判定のみ）

| 名前              | 当たるとき                                              | 点 |
|-------------------|---------------------------------------------------------|----|
| R1 numbers        | タイトルに数字を含む（年号・日付以外。件数・金額・割合など） | +1 |
| R2 claim-shape    | 「と発表」「と公表」「ことが分かった」「明らかにした」等 | +1 |
| R3 measurement    | 件・円・人・％・倍・名・kg・km など測定語                | +1 |
| R4 identifier     | 条文番号・命令番号・事件番号・識別子                     | +1 |
| ~~R5 source-tier~~ | （**今は作らない**。将来必要になったら別途）           | — |

### 較正の方法（確定）

1. 本人が `labels/<日付>.jsonl` に「確かめる価値高 = 1 / 普通 = 0」を書く。
2. **develop は始めた月、holdout はその翌月**（例：11 月に始めたら 12 月を holdout にする）。
3. 規則を書くときに holdout の期間は見ない。
4. 評価の指標：holdout のラベル 1 がある日の **top-5 リコール**（`recall@k`, **k = 5**）を、date 降順の baseline と並べて比較する。
5. 較正済み後も「holdout の recall@5 が baseline を上回っている」状態を保てる間だけ、朝の報告で並べ替え結果を出す。
6. **規則を書き換えたら、holdout を新しく取り直す**（以前の holdout は使わない）。

### 既存手法との関係

- 手作り特徴の加算スコア（BM25 以前からある古典的 IR 手法）
- holdout による評価（機械学習の標準）
- 一次出典・数字・主張の形 — 事実確認（IFCN など）で広く共有されているヒューリスティック

新規性は無い。

### 動く場所

- `runner/amplify.py` を summarize の前（または後）に 1 回呼ぶ。新規 cron なし。
- ラベル付けは本人の週末作業、CI 側は候補の抽出のみを自動で行う。
- 出力ファイルは既存の `git add status data` に含める（`data/news-ban/*-amp.json`、`labels/sampled/*.jsonl`）。

---

## 開始条件

| 機器 | 始めるのに必要なもの                     | 較正の目安                              |
|------|------------------------------------------|-----------------------------------------|
| 40   | 既存の 30 日分の履歴（概ね揃っている）   | 盤ごとに 14 稼働日の点数（勝ち負けは別勘定で出し続ける） |
| 41   | 本人のラベル 30 件以上 / 14 稼働日分以上 | develop（始めた月）・holdout（翌月）の分割完了 + recall@5 で baseline 超え |

機器 40 は履歴がすでに揃うので、2026-11-26 に実装着手。
機器 41 は設計メモの更新のみ、実装はラベル付けの運用が実際に回り始めてから。

---

## 残っている判断待ち

### 機器 40

- [ ] `predictions/` は Git LFS を使うか否か（JSON のサイズは小さいので当面不要の見込み）
- [ ] 起動の遅れの予測を後から足すか（現状は見送り）

### 機器 41

- [ ] 1 日 10 件という抽出の件数は固定か、ニュース盤の候補数で変えるか
- [ ] `labels/sampled/` の生成は summarize 後の仕事として自動で作るか、本人が週末だけ作るか

---

草案終わり。機器 40 の実装は本ファイルと同時に進める。

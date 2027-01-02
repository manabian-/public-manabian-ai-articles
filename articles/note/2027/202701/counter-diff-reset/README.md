# Databricks SQL の counter_diff はリセット行と欠測直後に何を返すか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、累積カウンターを増分に変換する Databricks SQL のウィンドウ関数 `counter_diff` を検証します。

[Databricks 公式ドキュメント｜counter_diff](https://docs.databricks.com/aws/en/sql/language-manual/functions/counter_diff)

## この記事の全体像

累積件数が 15 から 2 に下がった行で、`counter_diff` は `NULL` を返しました。その後に欠測を挟んで 7 を観測すると、最後に観測した 2 との差 5 を返しました。値が増え続けていても、カウンターの開始時刻が進んだ行では、開始時刻を渡すと結果が `NULL` に変わりました。

![累積件数が 15 から 2 に下がった行で、counter_diff は NULL を返しました。その後に欠測を挟んで 7 を観測すると、最後に観測した 2 との差 5 を返しました。値が増え続けていても、カウンターの開始時刻が進んだ行では、開始時刻を渡すと結果が NULL に変わりました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/counter-diff-reset/images/01-overview.png)

## リセット直後の 2 件は増分に入るか

[Databricks Community の返信（2026年9月24日）](https://community.databricks.com/t5/data-engineering/new-databricks-sql-window-fuction-counter-diff/td-p/169619) では、カウンターが下がるとその行の値を返すと説明されています。15 から 2 に下がった行の予想値は、返信の説明なら 2、公式仕様なら `NULL` です。`NULL` を後からゼロ埋めすると 0 になります。欠測行の次にどの値を引くかも調べました。

2027年1月2日、AWS の Databricks SQL ウェアハウスで `SELECT current_version().dbsql_version` が `2026.49` の環境を使いました。実行には[ウェアハウスの利用権限](https://docs.databricks.com/aws/en/security/auth/access-control/#sql-warehouse-acls)（CAN USE など）が必要です。2026年12月29日更新の公式リファレンスが示す対象は Databricks SQL と Databricks Runtime 19 以上です。今回の実測は SQL のみです。

## 直前の行を引く方法と、欠測を飛ばして引く方法

結果表では UTC の時刻だけを示します。1台の機器の累積件数を1分ごとに並べ、10時03分だけ欠測としました。[lag の仕様](https://docs.databricks.com/aws/en/sql/language-manual/functions/lag) によると、既定では直前の行を取り、`IGNORE NULLS` を付けると値のある行までさかのぼります。

```sql
SELECT t, value,
    value - lag(value) OVER (ORDER BY t) AS simple_diff,
    value - lag(value) IGNORE NULLS OVER (ORDER BY t) AS skip_diff,
    counter_diff(value) OVER (ORDER BY t) AS delta
FROM VALUES
    (TIMESTAMP '2026-01-01 10:00:00', 10),
    (TIMESTAMP '2026-01-01 10:01:00', 15),
    (TIMESTAMP '2026-01-01 10:02:00', 2),
    (TIMESTAMP '2026-01-01 10:03:00', NULL),
    (TIMESTAMP '2026-01-01 10:04:00', 7)
AS samples(t, value)
ORDER BY t;
```

![比較結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/counter-diff-reset/images/02-table.png)

10時02分は、どちらの引き算も 2 − 15 で −13 です。`counter_diff` は公式仕様どおり `NULL` になりました。10時04分の結果からは、リセット行の 2 が次の差分の基準になることも分かります。

**10時04分の 5 は、2分離れた観測値の差です。** 欠測中にリセットがなければ、この2分間の増分と読めます。 10時03分からの1分間に何件増えたかは、このデータからは決まりません。

## 件数が増えていても再起動を検出できるか

10時00分30秒にカウンターがゼロに戻り、次の観測までに 15 件に達したとします。第2引数の `start_time` には、最後にゼロに戻った時刻を渡します。

```sql
SELECT t, value, start_time,
    counter_diff(value) OVER (ORDER BY t) AS by_value,
    counter_diff(value, start_time) OVER (ORDER BY t) AS by_start
FROM VALUES
    (TIMESTAMP '2026-01-01 10:00:00', 10, TIMESTAMP '2026-01-01 09:00:00'),
    (TIMESTAMP '2026-01-01 10:01:00', 15, TIMESTAMP '2026-01-01 10:00:30'),
    (TIMESTAMP '2026-01-01 10:02:00', 17, TIMESTAMP '2026-01-01 10:00:30')
AS samples(t, value, start_time)
ORDER BY t;
```

![比較結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/counter-diff-reset/images/03-table.png)

10時01分の値だけを見ると 5 件増です。開始時刻の更新を伝えるとリセットを検出し、次の行から 17 − 15 で計算を再開しました。

## 負の値と開始時刻の逆行はエラー

以下の2文は個別に実行します。`t` は観測順を表す連番です。まず開始時刻を固定し、累積件数が負になる場合を確認します。

```sql
SELECT counter_diff(value, start_time) OVER (ORDER BY t)
FROM VALUES
    (1, 10, TIMESTAMP '2026-01-01 09:00:00'),
    (2, -1, TIMESTAMP '2026-01-01 09:00:00')
AS samples(t, value, start_time);
```

`COUNTER_DIFF_NEGATIVE_COUNTER_VALUE`（SQLSTATE `22003`）になりました。

次は累積件数を増やし、開始時刻だけを1時間戻します。

```sql
SELECT counter_diff(value, start_time) OVER (ORDER BY t)
FROM VALUES
    (1, 10, TIMESTAMP '2026-01-01 09:00:00'),
    (2, 15, TIMESTAMP '2026-01-01 08:00:00')
AS samples(t, value, start_time);
```

`COUNTER_DIFF_START_TIME_DECREASED`（SQLSTATE `22023`）になりました。どちらも公式仕様と一致します。

## 1分ごとの件数として扱う前に

欠測をまたぐ増分を使う場合は、前回の有効な観測時刻も残しておくと、何分ぶんの差かを確かめられます。再起動後の最初の値も件数に加えたい場合は、リセットを識別できる情報を別に持たせます。先頭、欠測、リセットのいずれでも `NULL` が返るため、出力だけでは区別できません。

複数の機器がある場合は機器ごとに `PARTITION BY` で分け、`ORDER BY` で観測順を一意にしてください。今回は同時刻のデータ、開始時刻が `NULL` の場合、欠測中の再起動は検証していません。

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/counter-diff-reset/README.md)

#Databricks #DatabricksSQL #SQL #ウィンドウ関数 #時系列データ

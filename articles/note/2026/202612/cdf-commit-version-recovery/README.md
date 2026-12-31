# Delta Lake の変更データフィードでコミットバージョンを使った差分取得は安全か

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks の Delta Lake で変更データフィード（CDF）を読み取り、コミットバージョンを使って処理を再開する方法を検証します。

[Databricks 公式ドキュメント　Change data feed](https://docs.databricks.com/aws/en/tables/features/change-data-feed)

[Databricks 公式リファレンス　table_changes](https://docs.databricks.com/aws/en/sql/language-manual/functions/table_changes)

## この記事の全体像

取り込み先に残った最大の `_commit_version` を見れば、次に読む位置が分かるでしょうか。**最大値だけでは安全に再開できません。** そのバージョンまでの全件が反映済みかを確認する必要があります。最初の3件をすべて反映したときは、続きの5件を加えると全8件がそろいました。1件だけ反映した状態をリストで模擬すると、最大値は同じでも2件を取りこぼしました。

![最初の3件を全部反映すれば合計8件、1件だけなら6件。開始点を含めれば9件、重複除去後は8件](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/e48c27bd330932fb79f57bec5de3c9cec4f16018/articles/note/2026/202612/cdf-commit-version-recovery/images/01-overview.png)

最大値からは、そのバージョンの反映が途中かどうかを読み取れません。

## 3回の書き込みで8件の変更が生じる

2026年12月31日（日本時間）、生成AIが AWS の Databricks Serverless Jobs でコードを実行し、結果を照合しました。`current_version()` の DBR 表示は 19.19.x、Spark は 4.2.0 です。自分で作成した Unity Catalog の管理対象 Delta テーブルで、行追跡を有効、従来の CDF を無効にし、両方のプロパティを確認しました。

公式資料によると、Databricks Runtime 19 以降では、この条件で Automatic CDF が行追跡の情報から読み取り時に差分を求めます。下流の部分反映の実験には、この Automatic CDF を使いました。

以下は検証コードを短く整理した例です。掲載用に整えた形での再実行はしていません。自分だけが使う検証用カタログとスキーマに名前を置き換え、同名のテーブルがあれば中止してください。CREATE が失敗した場合は、DROP を含む後続の操作を実行しないでください。

親の `USE CATALOG` と `USE SCHEMA` に加え、作成には `CREATE TABLE` が必要です。差分は今回はテーブル所有者として読みました。所有者以外が読む場合の代表的な権限は `SELECT` です。

```sql
CREATE TABLE demo_cdf_restart.cdf_demo.events (id INT, amount INT)
USING DELTA TBLPROPERTIES (
    'delta.enableRowTracking' = 'true',
    'delta.enableChangeDataFeed' = 'false'
);

INSERT INTO demo_cdf_restart.cdf_demo.events VALUES (1, 100), (2, 200), (3, 300);
UPDATE demo_cdf_restart.cdf_demo.events SET amount = amount + 10 WHERE id IN (1, 2);
DELETE FROM demo_cdf_restart.cdf_demo.events WHERE id = 3;

DESCRIBE HISTORY demo_cdf_restart.cdf_demo.events;
```

書き込みを順に V1、V2、V3 と呼びます。実際には各文の直後に最新の履歴を読み、操作名とバージョンを確認しました。初回の検証で `WRITE` は1、`UPDATE` は2、`DELETE` は**4**でした。バージョン3で何が起きたかは調べていません。再現時は履歴の操作名を確認し、別の書き込みがあれば自分の操作を特定してから番号を置き換えてください。

```sql
SELECT _commit_version, id, _change_type, amount
FROM table_changes('demo_cdf_restart.cdf_demo.events', 1, 4)
ORDER BY _commit_version, id, _change_type;
```

INSERT が3件、UPDATE の変更前と変更後が各2件、DELETE が1件。予想どおり計8件でした。元テーブルに残ったのは id が1と2の2行で、金額は110と210、合計320です。変更履歴の件数と、現在のテーブルの行数は異なります。

仕様上、`table_changes` は開始と終了の両方を含みます。実測でも V2 から V2 は更新前後の4件、V2 から V3 は削除を含めた5件でした。

## 同じ最大値から再開して、2件を失う

取り込み先を Python のリストで表し、先ほどの8件から条件に合う変更を選びました。部分反映を手で作った実験です。実際のストリームや書き込み処理を途中で止めたわけではありません。

```python
v1, v3 = 1, 4  # 履歴から取得した実際の番号に置き換える
events = [
    list(row)
    for row in spark.sql(f"""
        SELECT _commit_version, id, _change_type, amount
        FROM table_changes('demo_cdf_restart.cdf_demo.events', {v1}, {v3})
        ORDER BY _commit_version, id, _change_type
    """).collect()
]
first = [r for r in events if r[0] == v1]
partial = [r for r in first if r[1] == 1]

for applied in [first, partial]:
    last = max(r[0] for r in applied)
    later = [r for r in events if r[0] > last]
    got = applied + later
    print(last, len(got), [r for r in events if r not in got])
```

全8件の行がそれぞれ異なるため、今回は行の有無で欠落を判定しました。同一行が複数回現れる場合は、行ごとの出現回数も比べる必要があります。

どちらも最大値は1です。V1 の3件がそろっていれば後続の5件を足して8件になります。id が1の行しかない場合は合計6件で、id が2と3の INSERT が抜けました。その後の UPDATE や DELETE を受け取っても、元の INSERT は戻りません。

## 開始点を含めると1件が重複する

そこで、部分反映のあとに V1 も含めて読み直す場合を試しました。

```python
replay = partial + [r for r in events if r[0] >= last]
dedup = {tuple(r[:3]): r for r in replay}
print(len(replay), len(dedup), sorted(dedup.values()))
```

すでに受け取った id が1の INSERT が重なり、計9件になりました。この入力では `(_commit_version, id, _change_type)` の3列で重複を除くと、金額を含む8件が元の履歴と一致しました。

この3列を一般的な一意キーとみなすのは危険です。例えば、同じコミットに同じ id の INSERT が2件あれば、辞書は片方を上書きします。また、更新の前後を別々に保持するため、ここで照合したのはイベント履歴です。最新の2行を復元する処理は別途必要です。

例のテーブルを作成した場合は、比較が済んだら同じスキーマで削除します。

```sql
DROP TABLE demo_cdf_restart.cdf_demo.events;
```

## 同じコミットが複数のバッチに入るか

公式ドキュメントでは、初期スナップショットを除き、レート制限はコミット単位で適用されると説明しています。そこで別のテーブルに6行を1回で追記し、開始版を省略して `AvailableNow` で初期スナップショットを読み切りました。さらに6行を1回で追記し、同じチェックポイントで再開しました。どちらの追記も6ファイルでした。

```python
stream = (
    spark.readStream.format("delta")
    .option("readChangeFeed", "true")
    .option("maxFilesPerTrigger", 1)
    .table(table)
    .selectExpr(
        "streaming_batch_id() AS batch_id",
        "_commit_version AS ver",
        "id",
        "_change_type AS kind",
    )
)
q = (
    stream.writeStream.format("delta")
    .outputMode("append")
    .option("checkpointLocation", checkpoint)
    .trigger(availableNow=True)
    .toTable(sink)
)
q.awaitTermination()
```

ここで `table` は入力テーブル、`sink` は出力用の Delta テーブル、`checkpoint` は専用の管理ボリューム内の保存先です。検証用のカタログ、スキーマ、テーブル、ボリュームを新規に作成できる環境を使いました。出力先への書き込み（例えば `MODIFY`）や、チェックポイントの読み書き（`READ VOLUME`、`WRITE VOLUME`）も必要です。

出力に保存したバッチ番号とコミットバージョンで集計し、出力があったバッチを調べました。

Automatic CDF では新しいテーブルでの再実行を含めて2回とも、開始時のバージョン1はバッチ0〜5に1行ずつ入りました。予想外だったのは、後から追記したバージョン2もバッチ6〜11に1行ずつ入ったことです。12行に欠落も重複もありませんでした。

![初期のバージョン1がバッチ0から5、後続のバージョン2がバッチ6から11](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/e48c27bd330932fb79f57bec5de3c9cec4f16018/articles/note/2026/202612/cdf-commit-version-recovery/images/02-stream.png)

追加の対照試験では、別の検証用テーブルで Legacy CDF を有効にしました。`delta.enableChangeDataFeed` と `delta.enableRowTracking` はともに `true` でした。同じ手順で追記すると、やはり初期と後続が各6バッチに分かれました。

後続の結果は、公式のレート制限の説明から予想した1バッチと一致しません。確認したのは AvailableNow が終了してから追記し、同じチェックポイントで再開した場合だけです。常時稼働中に追記した場合や、同じ UPDATE の変更前と変更後が別々のバッチに入るかは未確認です。原因は特定できていません。先ほどの部分反映は下流の書き込みを模擬した別の実験です。

## 再開位置をいつ進めるか

最大バージョンより大きい分だけを読むには、そこまでの対象イベントが途中に抜けなく反映されている必要があります。複数の出力先があれば、どの出力先まで書き込みが終わったかも問題になります。

開始点を含めて読み直す場合も、それ以前の版に欠落があれば回収できません。例えば V1 が部分反映のまま V2 が反映されたと仮定すると、V2 から読み直しても V1 の残りは戻りません。欠落の範囲が分からなければ、最後に全件反映を確認できた位置まで戻って再適用する設計が必要です。

実装時には、出力と処理済み位置をまとめて確定するか、位置の更新前に失敗しても同じ変更を安全に適用し直せるようにします。CDF を再取得できるのは必要な履歴が残っている間です。保持期間を過ぎた場合の復旧や、実際の下流システムでの障害復旧は今回の検証に含めていません。

## 参考資料

[Unity Catalog の権限](https://docs.databricks.com/aws/en/data-governance/unity-catalog/manage-privileges/privileges)

[SQL 関数 streaming_batch_id](https://docs.databricks.com/aws/en/sql/language-manual/functions/streaming_batch_id)

[Databricks Runtime 19 リリースノート　2026年9月1日の Automatic CDF 一般提供](https://docs.databricks.com/aws/en/release-notes/runtime/19)

[Databricks Community　コミットとマイクロバッチに関する質問](https://community.databricks.com/t5/data-engineering/when-the-commit-version-will-cross-different-micro-batches/td-p/180717)

Community の質問は実験の着想に使いました。投稿日は未確認です。

#Databricks #DeltaLake #変更データフィード #データエンジニアリング #障害復旧

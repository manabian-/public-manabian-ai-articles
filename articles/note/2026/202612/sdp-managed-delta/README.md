# Databricks SDP からマネージド Delta テーブルへの書き込みを検証。追記、置換、CDC はどこまで使える？

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Databricks の Lakeflow Spark Declarative Pipelines（SDP）から、Unity Catalog のマネージド Delta テーブルにデータを書き込めるのでしょうか。さらに、同じ ID のデータが後から届いたら、古い行を置き換えられるのでしょうか。

**今回の環境では、マネージド Delta テーブルへの追記と、`REPLACE USING` によるキー単位の置換に成功しました。** 一方、同じ種類のテーブルへの `REPLACE WHERE` と `AUTO CDC` は拒否されました。

![マネージド Delta では追記、初回のみの追記、キー指定の置換が成功。条件指定の置換と CDC は拒否。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1f7342a58c25782b4bca729773d34b18b05c779c/articles/note/2026/202612/sdp-managed-delta/images/01-flows.png)

図1　マネージド Delta テーブルへの書き込み結果

同じ置換でも、入力のキーを指定する方法と、条件で範囲を指定する方法で結果が分かれました。

検証したのは、SDP の SQL で出力先を新規に定義し、パイプラインの更新でデータを書き込む方法です。パイプラインの外で作成済みの任意のテーブルを出力先にできるかは調べていません。

2026年12月29日、Databricks on AWS の Unity Catalog と Serverless SDP を使って検証しました。追記と置換を比較したときのイベントログでは、チャンネルは `CURRENT`、ランタイムは `19.x` でした。

Codex が Databricks 上で SQL パイプラインを実行し、更新ごとに出力を確認しました。記事と検証結果のレビューには Claude Code の Opus も使いました。

## まず2行を書き込み、保存先がマネージド Delta か確認する

入力用の Delta テーブル `flow_input` に、キーを表す `id`、値を表す `val`、新旧の判定に使う `seq` の3列を用意しました。

![id 1 は A、seq 10。id 2 は B、seq 20。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1f7342a58c25782b4bca729773d34b18b05c779c/articles/note/2026/202612/sdp-managed-delta/images/02-input.png)

図2　初回更新に使った入力データ

まずは ID ごとに1行ずつ、A と B がそのまま書き込まれるかを確かめます。

SDP のパイプラインに、次の SQL を登録して更新しました。`STREAM(flow_input)` で入力をストリームとして読み込み、`FLOW INSERT BY NAME` で列名を対応させて追記します。

```sql
CREATE TABLE append_inline USING DELTA
FLOW INSERT BY NAME
    SELECT * FROM STREAM(flow_input);
```

更新は `COMPLETED` になりました。出力先の `append_inline` を全件読み直すと、入力と同じ2行が保存されていました。

さらに、Unity Catalog の `information_schema.tables` で出力先を確認すると、`table_type` は `MANAGED`、`data_source_format` は `DELTA` でした。これで、書き込まれた値と保存先の種類を両方確認できました。

## 追記以外の書き込みはできるのか

公式の「CREATE TABLE ... FLOW (pipelines)」には、マネージドテーブルでは `REPLACE WHERE` を使えず、サポートするのは `FLOW INSERT BY NAME` のみと書かれています。

一方、条件に合う範囲を置き換える `REPLACE WHERE` とは別に、入力に含まれるキーを指定して置き換える `REPLACE USING` があります。こちらはマネージド Delta テーブルでどう動くのか、通常の追記と比較しました。

## 同じ入力を2つのテーブルに書き込む

次の SQL を同じパイプラインで実行しました。`append_control` が通常の追記先、`replace_keys` が置換先です。

```sql
CREATE TABLE append_control USING DELTA FLOW INSERT BY NAME
    SELECT * FROM STREAM(flow_input);

CREATE TABLE replace_keys USING DELTA FLOW INSERT BY NAME
    SELECT * FROM STREAM(flow_input) WHERE id < 0;

CREATE FLOW load_keys AS INSERT INTO replace_keys BY NAME
    REPLACE USING (id) SEQUENCE BY seq
    SELECT * FROM STREAM(flow_input);
```

置換先に `WHERE id < 0` があるのには理由があります。今回の環境では、`CREATE TABLE … USING DELTA;` だけで出力先を宣言すると、後続のフローを評価する前にその宣言が拒否されました。

そこで、テーブル定義に追記フローを付け、今回の入力では必ず0行になる条件を指定しました。実際に `replace_keys` に書き込むのは、名前付きフローの `load_keys` だけです。

### 4回の更新で、追記先は5行、置換先は2行に

![更新後の行数は追記が2、3、5、5行。置換は4回とも2行。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1f7342a58c25782b4bca729773d34b18b05c779c/articles/note/2026/202612/sdp-managed-delta/images/03-updates.png)

図3　横軸の下段は各更新で追加した値。縦軸は出力先の全行数です。

初回は両方とも A と B の2行でした。差が出たのは、同じ ID に新しい値が届いた2回目です。

**2回目**　ID 1 に C（seq 30）を追加すると、追記先には A、B、C が残り、置換先では A が C に変わりました。

**3回目**　ID 1 に古い OLD（seq 5）、ID 2 に新しい D（seq 40）を追加しました。追記先は全5行。置換先では ID 1 の C（seq 30）が残り、ID 2 の B だけが D に変わりました。到着が遅くても、順序の値が小さければ上書きしませんでした。

**4回目**　入力を変えずに通常更新。追記先は5行、置換先は2行のままでした。同じ行を入力に再投入する試験は行っていません。

両テーブルとも、4回の更新を通じて `MANAGED`、`DELTA` と表示されました。

## 置換だけなら、テーブル定義に直接書けた

インライン形式を試した際、名前付きフローと同じ語順で `FLOW INSERT BY NAME REPLACE USING` と書くと、`REPLACE` の位置で構文エラーになりました。

公式の `REPLACE USING` の解説では、`CREATE STREAMING TABLE` に続けて `FLOW REPLACE USING` と書き、`BY NAME` を後ろに置いています。その語順をマネージド Delta テーブルの定義に適用すると、次の SQL で書き込めました。

```sql
CREATE TABLE managed_inline USING DELTA
FLOW REPLACE USING (id) SEQUENCE BY seq BY NAME
    SELECT * FROM STREAM(flow_input);
```

この形式では、0行の追記フローを併設する必要がありませんでした。別の実験で、古い `seq` の行が遅れて届いても、新しい行が残ることも確認しました。

### 同じ ID、同じ seq の行を後から追加すると、2行残った

入力を最初の2行に戻した別の実験で、次の更新時に ID 1 と ID 2 へそれぞれ1行を追加しました。

![ID 1 は同じ seq 10 で A と A2 が残り、ID 2 は seq 40 の D だけが残った。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1f7342a58c25782b4bca729773d34b18b05c779c/articles/note/2026/202612/sdp-managed-delta/images/04-ties.png)

図4　初回と次の更新で同じ ID に書き込んだ結果

**同じ ID でも順序が同じなら、今回の試験では2行とも残りました。** 同じ更新内に同順位の行がまとめて届く場合は未確認です。更新日時を `SEQUENCE BY` に使い、ID ごとに必ず1行にしたいなら、同じ時刻の行をどう扱うかも決めておく必要があります。

## CDC と条件指定の置換は、書き込み先を変えて比較した

マネージド Delta テーブルで失敗した処理を Streaming Table でも実行し、書き込み先による違いを調べました。

![CDC 2種類と REPLACE WHERE は Streaming Table で成功。INSERT ONCE INTO は両方で初回の5行を維持。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1f7342a58c25782b4bca729773d34b18b05c779c/articles/note/2026/202612/sdp-managed-delta/images/05-targets.png)

図5　書き込み先ごとの実測結果。INSERT ONCE INTO は別の5行で開始しました。

マネージド Delta テーブルで拒否された3種類の処理は、Streaming Table ではすべて成功しました。

**AUTO CDC と AUTO CDC FROM SNAPSHOT** は、追記フローと同じ出力先を指定すると混在を理由に拒否されることがあります。マネージドテーブルにそれぞれ単独で書き込んだところ、どちらも `MANAGED_TABLE_DOES_NOT_SUPPORT_CDC` になりました。

**REPLACE WHERE** は、マネージドテーブルで `UNSUPPORTED_FEATURE.REPLACE_WHERE_ON_MANAGED_TABLE` になりました。Streaming Table では初回更新で `id = 1` に合う行だけが入りました。この試験では既存行の置換は未確認です。

**INSERT ONCE INTO** による一度限りの追記は、両方で成功しました。マネージド側は0行の追記フローを併設した構成です。入力を5行から6行に増やして通常更新しても、出力は初回の5行のままでした。フルリフレッシュは試していません。

## CREATE STREAMING TABLE と書いても MANAGED と表示された

最後に、同じパイプラインで3つのテーブルを作り、`information_schema.tables` と `DESCRIBE TABLE EXTENDED` で種別を照合しました。

![インラインの REPLACE USING では両方の宣言で MANAGED。通常の追記を行う Streaming Table は STREAMING_TABLE。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1f7342a58c25782b4bca729773d34b18b05c779c/articles/note/2026/202612/sdp-managed-delta/images/06-types.png)

図6　同じパイプラインで作成した3表の種別。上の2表はインライン形式です。

インラインで `REPLACE USING` を指定した2表は、どちらの確認方法でも `MANAGED` でした。通常の追記を行う Streaming Table だけが `STREAMING_TABLE` と表示されました。

この差が意図された仕様かどうかは未確認です。宣言だけで出力先の種別を判断すると、今回の違いは見落としてしまいます。

## 実務で使う前に確認したいこと

キー単位で届くデータを差し替えたい場合、今回の環境ではマネージド Delta テーブルでも `REPLACE USING` が動きました。一方、条件に合う範囲を再計算する `REPLACE WHERE` や CDC を使う場合は、公式資料でも案内されている Streaming Table が選択肢になります。

`CREATE TABLE … FLOW` は検証時点でベータ版です。マネージドテーブルでの `REPLACE USING` については、公式資料の制限事項と実測に差があります。採用前には、利用環境でのサポート範囲に加え、作成後のテーブル種別と、同じキー・同じ順序の行を投入したときの結果を確認しておきたいところです。

## 参考資料

[CREATE TABLE ... FLOW (pipelines)](https://docs.databricks.com/aws/en/ldp/developer/ldp-sql-ref-create-table-flow)

[CREATE FLOW (pipelines)](https://docs.databricks.com/aws/en/ldp/developer/ldp-sql-ref-create-flow)

[Partial snapshot replacement with REPLACE USING flows](https://docs.databricks.com/aws/en/ldp/flows-replace-using)

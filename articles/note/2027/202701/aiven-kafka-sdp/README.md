# Aiven Kafka と Databricks を接続する方法　サーバーレス SDP でメッセージを読み取る

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Databricks から Aiven for Apache Kafka に接続し、メッセージを書き込んで読み取る方法を共有します。

[Aiven でクライアント証明書を取得する手順（Java 向けガイド）](https://aiven.io/docs/products/kafka/howto/connect-with-java)

[Databricks から Apache Kafka に接続する方法](https://docs.databricks.com/aws/en/connect/streaming/kafka)

## この記事の全体像

Databricks のサーバーレス環境から Aiven for Apache Kafka の無料プランに接続し、ノートブックで送った1件を Spark Declarative Pipelines（SDP）で読み取りました。証明書と秘密鍵を Databricks Secrets から PEM 形式で渡す設定と、受信した値が送信内容と一致したことを確かめる方法を紹介します。

![ノートブックから Kafka に1件を送り、SDP で1件を取り込んで値の一致を確認した構成](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/206eecd6f9c0a02acbc9cffc9c8a56420cc68b92/articles/note/2027/202701/aiven-kafka-sdp/images/01-overview.png)

送信側と受信側の両方が、Databricks Secrets から同じ3種類の認証情報を読み込みます。

## 1. Aiven でトピックと証明書を準備する

今回は AWS 上の Databricks と、シンガポールで稼働する Aiven for Apache Kafka の Free プランを使いました。Databricks 側ではサーバーレスの実行料金が発生する場合があります。

Aiven Console で Kafka サービスを開き、空のトピック `sdp-demo` を作成します。検証時の設定はパーティション数が1、レプリケーション係数が2です。利用する Kafka ユーザーに、このトピックの読み書きを許可します。

接続情報で `Client certificate` を選び、接続先のホスト名とポート番号を控えます。CA 証明書、サービス証明書、アクセスキーをダウンロードします。以下では、手元のファイル名を順に `ca.pem`、`service.cert`、`service.key` とします。

相互 TLS（mTLS）では、Databricks 側は CA 証明書で Kafka の接続先を検証します。Kafka 側は、クライアント証明書とそれに対応する秘密鍵を使った通信から接続元を認証します。

## 2. 証明書と秘密鍵を Databricks Secrets に登録する

実機検証では API で登録しました。ここでは、同じ3つのキーを Databricks CLI で登録する例を示します。この CLI 例は実機では未実行です。接続先のワークスペースで認証を済ませ、証明書を保存したディレクトリで実行します。

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077
scope=aiven-demo
databricks secrets create-scope "$scope"
databricks secrets put-secret "$scope" ca < ca.pem
databricks secrets put-secret "$scope" cert < service.cert
openssl pkcs8 -topk8 -nocrypt -in service.key |
  databricks secrets put-secret "$scope" key
databricks secrets list-secrets "$scope"
```

最後の一覧に `ca`、`cert`、`key` があれば登録完了です。秘密鍵は OpenSSL で PKCS#8 形式に変換し、標準入力から直接渡します。変換後の暗号化されていない秘密鍵をファイルに保存せずに済みます。

送信ジョブとパイプラインの実行ユーザーに、スコープ `aiven-demo` の読み取り権限が必要です。認証情報を含む設定値をノートブックに表示しないようにします。

## 3. 送信側と受信側に共通の接続設定を入れる

送信用と SDP 用の Python ノートブックを1つずつ作り、次のコードを両方の先頭に入れます。`broker` は手順1で控えた `ホスト名:ポート番号` に変更します。添付の Python ファイルには、この共通部分も含めています。

```python
scope = "aiven-demo"
topic = "sdp-demo"
broker = "kafka.example.com:12345"

opts = {
    "kafka.bootstrap.servers": broker,
    "kafka.security.protocol": "SSL",
    "kafka.ssl.truststore.type": "PEM",
    "kafka.ssl.truststore.certificates": dbutils.secrets.get(scope, "ca"),
    "kafka.ssl.keystore.type": "PEM",
    "kafka.ssl.keystore.certificate.chain": dbutils.secrets.get(scope, "cert"),
    "kafka.ssl.keystore.key": dbutils.secrets.get(scope, "key"),
}
```

ポイントは、信頼する CA を指定する `truststore` と、クライアント自身の証明書と秘密鍵を指定する `keystore` の両方を `PEM` にすることです。今回の構成では JKS ファイルの作成も、DBFS やボリュームへの証明書の配置も不要でした。

## 4. サーバーレスのノートブックから1件送信する

送信用ノートブックの共通設定に続けて、次のコードを一度だけ実行します。Kafka に書き込む文字列を `value` 列に入れます。実機ではトピック名と同じ文字列を送りました。掲載例では、トピック名と送信内容を見分けやすくするため、メッセージを `hello-kafka` としています。

```python
(
    spark.createDataFrame([("hello-kafka",)], ["value"])
    .write.format("kafka")
    .options(**opts)
    .option("topic", topic)
    .option("kafka.max.block.ms", "30000")
    .save()
)
```

実機では送信ジョブが `SUCCESS` で終了し、Aiven API で確認したパーティションの `latest_offset` は 0 から 1 に進みました。ここまでで確認できるのは、Kafka への書き込みです。

## 5. サーバーレス SDP で読み取る

SDP 用ノートブックの共通設定に続けて、次の関数を定義します。Kafka の `value` はバイナリ型なので、文字列に変換した結果に `payload` という列名を付けます。

```python
from pyspark import pipelines as dp

@dp.table(name="probe_result")
@dp.expect_or_fail("matches_probe", "payload = 'hello-kafka'")
def probe_result():
    return (
        spark.readStream.format("kafka")
        .options(**opts)
        .option("subscribe", topic)
        .option("startingOffsets", "earliest")
        .load()
        .selectExpr("CAST(value AS STRING) AS payload", "offset")
    )
```

送信済みの1件を初回の更新で読み込むため、`startingOffsets` に `earliest` を指定します。既存のチェックポイントから再開する場合は、前回の続きから読み取ります。同じ更新をもう一度実行しても、同じ1件は通常読み直しません。

Databricks で新しい ETL パイプラインを作り、サーバーレスを有効にします。サーバーレスでは、期待値を利用できる Advanced エディションが必要です。実行モードはトリガー実行に設定します。出力先には実行ユーザーがテーブルを作成できる Unity Catalog のカタログと検証専用スキーマを指定します。

ソースに追加するのは **SDP 用ノートブックだけ** です。更新を1回開始すると、ストリーミングテーブル `probe_result` に `payload` と `offset` が書き込まれます。

## 6. 出力件数とメッセージの内容を確認する

更新が完了しても、読み取った行が0件なら値の一致は確認できません。そこで、パイプラインのイベントログで `flow_progress` の出力行数と、期待値 `matches_probe` の判定結果を併せて確認しました。

```text
num_output_rows: 1
backlog_records: 0
matches_probe.passed_records: 1
matches_probe.failed_records: 0
```

実行ログで確認した値を読みやすく整理しました。出力は1件で、その1件が送信時の文字列と一致しました。`@dp.expect_or_fail` は条件に違反する行があると更新を失敗させます。ほかのメッセージが流れる既存トピックでは、この固定値の条件をそのまま使わないでください。

掲載例を試す場合は、出力先のカタログとスキーマを選択し、次の SQL でテーブルの中身も確認できます。想定結果は `payload` が `hello-kafka` の1行です。この確認用 SQL は今回の実機検証では使っていません。

```sql
SELECT payload, `offset` FROM probe_result;
```

## 接続を確認するときは実行元をそろえる

今回、別の作業環境から同じ Kafka のポートに接続したときは、証明書を検証する前に TCP 接続を拒否されました。一方、Databricks のサーバーレス環境では送受信ともに成功しました。拒否された原因は特定していません。

接続エラーが出たときは、実際に処理を動かす環境から Kafka のホストとポートに到達できるかを先に確認します。TLS のエラーが出る場合は、接続先が証明書認証用か、CA とクライアント証明書の指定が正しいか、秘密鍵が対応しているかを確認します。

今回確認した範囲は、単発の更新で1件を取り込むところまでです。継続運転時の遅延や処理性能は測定していません。検証後は、専用のパイプライン、テーブル、スキーマ、ノートブック、シークレットスコープ、Kafka トピックを削除しました。

## 参考資料

[Aiven でクライアント証明書を取得する手順（Java 向けガイド）](https://aiven.io/docs/products/kafka/howto/connect-with-java)

[Databricks から Apache Kafka に接続する方法](https://docs.databricks.com/aws/en/connect/streaming/kafka)

[Databricks CLI の secrets コマンド](https://docs.databricks.com/aws/en/dev-tools/cli/reference/secrets-commands)

[パイプラインの期待値でデータ品質を管理する方法](https://docs.databricks.com/aws/en/ldp/expectations)

[サーバーレスパイプラインの構成とエディション](https://docs.databricks.com/aws/en/ldp/configure-pipeline)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/aiven-kafka-sdp/README.md)

#Databricks #ApacheKafka #Aiven #PySpark #データエンジニアリング

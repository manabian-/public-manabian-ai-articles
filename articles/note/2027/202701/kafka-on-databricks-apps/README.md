# Databricks Apps で Apache Kafka を起動し、アプリ内で3件のメッセージを送受信してみた

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Databricks Apps 上で Apache Kafka のブローカーを起動し、同じアプリからメッセージを送受信できるかを検証した記事です。

[Databricks Apps の起動コマンドを app.yaml で設定する](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/app-runtime)

[Apache Kafka 4.2 のクイックスタート](https://kafka.apache.org/42/getting-started/quickstart/)

## この記事の全体像

Databricks Apps の1インスタンス内で Apache Kafka 4.2.2 を起動し、英語・日本語・JSON 文字列の3件を送受信しました。3件のキーと値が一致し、オフセットが 0、1、2 と続いた場合だけ Web サーバーが起動する仕組みで、送受信の成功を確認しました。Apps では最終版の起動成功を、ローカルでは個別の受信ログと画面からの追加送信を確認しています。

![同じアプリ内で Producer から Kafka に書き込み、Consumer で3件を照合する構成](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1c79d5c7e48b156cae2ca98112aa97ac98c7b1f3/articles/note/2027/202701/kafka-on-databricks-apps/images/01-overview.png)

Kafka の接続先は 127.0.0.1:19092 です。ブラウザーからは Python の Web サーバーにアクセスします。

## Kafka を少しだけ試したいときの選択肢

前回は、Aiven の Kafka に書き込んだメッセージを Databricks の Spark Declarative Pipelines（SDP）で読み取りました。ところが、Aiven は 2027年1月16日に Kafka の無料プランを終了し、残っているサービスのデータを削除すると案内しています。

トピックに文字列を書き込み、どの位置から読み出せるのかを試したいだけなら、送信側と受信側を同じアプリに置けます。今回は外部の Kafka サービスを用意せず、ブローカーも一緒に起動しました。

## Kafka と Python を1つのアプリに収める

AWS 上の Databricks Apps で、コンピュートサイズは Medium、インスタンス数は1です。Kafka は KRaft モードで動かし、メッセージを保存するブローカーと、クラスターのメタデータを管理するコントローラーを1つの Java プロセスにまとめました。

Python から Java 21 を起動するために、Java ランタイムを含む `jdk4py` を使いました。Kafka への接続には `confluent-kafka` を使います。次の2行が `requirements.txt` の全内容です。

```text
jdk4py==21.0.13.1
confluent-kafka==2.16.2
```

Kafka 本体は別途用意します。付属の `prepare.py` は Apache の配布ファイルを取得し、SHA-512 で照合した後、ブローカー用のライブラリとライセンスを分割して保存します。Java のヒープ上限は 512 MiB に設定しました。

アプリの起動時に一時ディレクトリを作り、毎回新しいクラスター ID でストレージを初期化します。`app.py` から、Java プロセスを起動する箇所を抜粋します。

```python
java=[str(JAVA),'-Xmx512m','-XX:ActiveProcessorCount=2','-cp',str(work/'*')]
storage=java+['kafka.tools.StorageTool']
cid=subprocess.check_output(storage+['random-uuid'],text=True).strip().splitlines()[-1]
subprocess.run(storage+['format','--standalone','-t',cid,'-c',str(props)],check=True)
proc=subprocess.Popen(java+['kafka.Kafka',str(props)])
```

## Kafka のメタデータを取得してからトピックを作る

ローカルで最初に試したとき、Java プロセスの起動直後に `AdminClient` を作ると、ログに `Connection refused` が出ました。その後の送受信は成功しましたが、起動途中の接続失敗と、ブローカー自体の異常を区別しにくい状態でした。

そこで、Java プロセスが終了していないことを確認しながら、ポートが開くのを待ちます。さらに Kafka からメタデータを取得できてから、トピック `lab-events` を作成します。パーティション数とレプリケーション係数はいずれも1です。

```python
for _ in range(90):
    if proc.poll() is not None: raise RuntimeError("Broker startup failed")
    import socket
    try:
        with socket.create_connection(('127.0.0.1',19092),1): break
    except OSError: time.sleep(1)
else: raise TimeoutError("Kafka listener did not start")
admin=AdminClient(cfg)
admin.list_topics(timeout=20)
admin.create_topics([NewTopic(topic,num_partitions=1,replication_factor=1)],request_timeout=20)[topic].result()
```

## 送ったメッセージを同じ位置から読み取る

Kafka のオフセットは、パーティション内でのメッセージの位置を示します。送信するたびにランダムなキーを付け、Producer の配信完了通知から、書き込み先のパーティションとオフセットを取得しました。

次の抜粋の `record` が配信完了通知で受け取ったレコードです。Consumer の `assign()` でその位置を指定し、受信したキー、値、オフセットを照合します。

```python
consumer.assign([TopicPartition(topic,record.partition(),record.offset())])
msg=consumer.poll(12)
if msg is None or msg.error(): raise RuntimeError("Consumer failed")
if (msg.key(),msg.value(),msg.offset())!=(key.encode(),value.encode(),record.offset()):
    raise RuntimeError("Mismatch")
```

同じ文字列を何度送っても、キーが異なれば別の送信だと分かります。今回は書き込んだ位置を直接指定しているので、コンシューマーグループによるパーティションの自動割り当てや再開位置の管理は検証していません。

## Databricks Apps で送受信の成功をどう確認したか

最初の実装では、バックグラウンドで Kafka を起動しながら Web サーバーを立ち上げていました。これでは、画面を開けても Kafka の動作は分かりません。今回使った個人用アクセストークンでは CLI から Apps のログを取得できず、別途用意した結果ファイルも確認できませんでした。

最終版では、処理の順序を変えました。`boot()` の最後で次の3件を順に送信し、1件ずつ読み戻します。送信の確認が取れない場合や、受信内容が異なる場合は `probe()` が例外を送出し、起動処理が止まります。

```python
for v in ['hello-kafka','こんにちは Kafka','{"id":3}']:
    state=probe(v)
    tests.append(state)
    print('LAB_RESULT',json.dumps(state,ensure_ascii=False),flush=True)
```

さらに、3件のオフセットとブローカーの生存を確認した後で、初めて Web サーバーを起動します。

```python
if __name__=='__main__':
    boot()
    if [t["offset"] for t in tests] != [0,1,2] or proc.poll() is not None: raise RuntimeError("Startup test failed")
    ThreadingHTTPServer(('0.0.0.0',int(os.getenv('DATABRICKS_APP_PORT','8017'))),Handler).serve_forever()
```

最終版のデプロイ結果は `SUCCEEDED`、アプリの状態は `RUNNING` でした。デプロイされた `app.py` が手元の最終版と一致することも確認しました。**Apps 上での成功は、この起動条件を通過したことから判断しています。** 個々の受信ログを直接確認したのはローカル環境です。

## 画面から送った最初の1件がオフセット3になる理由

同じコードをローカルで実行し、起動テスト後にブラウザーから「Web テスト」と入力しました。返ってきた値は「Web テスト」、パーティションは 0、オフセットは 3 です。

![Kafka Lab のローカル実行画面。Web テストの受信結果に partition 0 と offset 3 が表示されている](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1c79d5c7e48b156cae2ca98112aa97ac98c7b1f3/articles/note/2027/202701/kafka-on-databricks-apps/images/02-local.png)

ローカルで撮影した実行画面です。自動テストの3件が先に書き込まれているため、画面から送った最初の1件が4件目になります。

## 付属のコードで試す手順

① Python 3.11 以降が使える端末で、サンプル一式を展開したディレクトリに移動し、次のコマンドを実行します。今回の検証では、公式サイトから先にダウンロードした同じバージョンの配布ファイルを引数で渡しました。

```bash
python prepare.py kafka_2.13-4.2.2.tgz
```

配布ファイルを手元に用意していない場合は、引数なしの `python prepare.py` で公式ミラーから取得できます。ミラーでの配布が終了した場合は、Apache Archive で同じバージョンを入手してファイル名を指定します。

② ワークスペースに専用のフォルダーを作り、`app.py`、`app.yaml`、`index.html`、`requirements.txt` と、生成された `broker-*.part` 全点、`broker.sha256` を同じ階層にアップロードします。分割ファイルはバイナリのまま配置します。

③ Databricks Apps でアプリを作成し、そのフォルダーをソースにしてデプロイします。`app.yaml` の起動コマンドは次のとおりです。

```yaml
command: ["python", "-u", "app.py"]
```

④ 起動後にアプリの URL を開き、3件の結果を確認します。任意の短い文字列を入力し、「送信して受信を確認」を押すと、受信した値とオフセットを確認できます。検証用のデータだけを使い、使い終わったら課金を抑えるためにアプリを停止します。

## 前回の Aiven 構成との違い

今回の構成は、送信したメッセージのキーや値、オフセットをその場で確かめたいときに使えます。一方、アプリを起動し直すと新しい保存先を使うため、前回のメッセージは引き継ぎません。

また、`127.0.0.1` は接続元自身を指します。別の SDP に `127.0.0.1:19092` と指定しても、このアプリの Kafka には届きません。SDP の `readStream.format("kafka")` を試す場合には、SDP の実行環境から到達できる Kafka ブローカーが必要です。

## 参考資料

[Databricks Apps の起動コマンドを app.yaml で設定する](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/app-runtime)

[Apache Kafka 4.2 のクイックスタート](https://kafka.apache.org/42/getting-started/quickstart/)

[Databricks Apps のネットワークとストレージ](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/networking)

[Aiven for Apache Kafka の無料プラン終了のお知らせ](https://aiven.io/docs/products/kafka/free-tier/kafka-free-tier)

[前回の記事　Aiven Kafka と Databricks を接続する方法](https://manabian-.github.io/public-manabian-ai-articles/articles/note/2027/202701/aiven-kafka-sdp/)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/kafka-on-databricks-apps/README.md)

#Databricks #DatabricksApps #ApacheKafka #Python #データエンジニアリング

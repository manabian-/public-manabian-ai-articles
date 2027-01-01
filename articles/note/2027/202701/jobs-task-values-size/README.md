# Lakeflow Jobs のタスク値が最大8 MBに拡張！従来の上限を超えてデータを渡してみた

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks の Lakeflow Jobs で Python ノートブック間に文字列を渡し、タスク値を取得する方法によって上限がどう変わるかを検証します。

[タスク値の仕様（2026年12月29日更新）](https://docs.databricks.com/aws/en/jobs/task-values)
[2026年12月の製品リリースノート（12月30日提供開始）](https://docs.databricks.com/aws/en/release-notes/product/2026/december)

## この記事の全体像

上限が 8 MB に広がると、タスクのパラメーターにも同じ量を渡せるのでしょうか。サーバーレス環境 6 の get では JSON で 8,000,000 バイトまで受信できました。一方、動的値参照では、受信パラメーターが1つでも ASCII の 9,999 文字で失敗しました。

![環境6の get は JSON 8,000,000 バイト、動的値参照は単独で9,998文字まで一致](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/35d32d10a46b1c099a0ddf593a49e62ccfc7f8eb/articles/note/2027/202701/jobs-task-values-size/images/01-overview.png)

8 MB への拡張は公式発表に基づきます。追加試験では環境 5 を指定しても 8,000,000 バイトを受信できました。環境 6 への切り替えが結果を変えたとは言えません。環境番号はジョブの指定値で、両環境とも内部の実行バージョンは未確認です。

## どうすれば1バイトの差を作れるか

公式仕様の 8 MB は、クラシックコンピュートでは Databricks Runtime 19 以上、サーバーレスでは[環境バージョン 6](https://docs.databricks.com/aws/en/release-notes/serverless/environment-version/six) 以上で適用されます。旧環境とクリーンルームのノートブックタスクでは 49,344 バイトです。リリースノートの当該項目には提供段階の明記がありません。

この上限の単位は、タスク値1個を JSON にしたときのバイト数です。ASCII の x だけなら、JSON 文字列の両端に引用符が付き、49,343 文字がちょうど旧上限を1バイト超えます。日本語やバックスラッシュを含む場合は、この換算を使えません。

2027年1月1日（日本時間）に AI エージェントが Databricks on AWS のサーバーレスで実行しました。再現には、ノートブックの作成・実行、ジョブの作成・実行、サーバーレスの利用ができる環境を用意します。検証後に削除するには対象を管理できる権限も必要です。

## 送信側と受信側をペアで作る

[Jobs API](https://docs.databricks.com/api/workspace/jobs/create) で一時ジョブを作り、同じペアの両タスクに同じ環境バージョンを指定しました。各サイズを独立したペアにし、再試行回数は 0 にしました。

たとえば、送信タスクの名前を pv6_49345、両タスクのパラメーター size を 49345 とします。送信側の Python ノートブックでタスク値を登録します。

```python
import json

n = int(dbutils.widgets.get("size"))
value = "x" * (n - 2)
size = len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
dbutils.jobs.taskValues.set(key="payload", value=value)
dbutils.notebook.exit(json.dumps({"chars": len(value), "bytes": size}))
```

受信タスクは送信成功後に起動します。パラメーター source に pv6_49345、method に get を設定します。同じ規則で作った文字列と受信値を照合し、本文を出力せずに比較結果を残します。

```python
import json

n = int(dbutils.widgets.get("size"))
if dbutils.widgets.get("method") == "get":
    value = dbutils.jobs.taskValues.get(taskKey=dbutils.widgets.get("source"), key="payload")
else:
    value = dbutils.widgets.get("input")
size = len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
dbutils.notebook.exit(json.dumps({"chars": len(value), "bytes": size, "match": value == "x" * (n - 2)}))
```

次は初回ジョブから 1 組分に絞った構成例です。ノートブックのパスは作成先に置き換えます。

```json
{
  "environments": [{"environment_key": "v6", "spec": {"environment_version": "6"}}],
  "tasks": [
    {
      "task_key": "pv6_49345", "environment_key": "v6", "max_retries": 0,
      "notebook_task": {"notebook_path": "/Shared/example/producer",
                        "base_parameters": {"size": "49345"}}
    },
    {
      "task_key": "gv6_49345", "environment_key": "v6", "max_retries": 0,
      "depends_on": [{"task_key": "pv6_49345"}],
      "notebook_task": {"notebook_path": "/Shared/example/consumer",
                        "base_parameters": {"size": "49345", "source": "pv6_49345", "method": "get"}}
    }
  ]
}
```

追加試験と同じ設定にする場合は、送受信の各タスクに `"disable_auto_optimization": true` も指定します。

## 8 MB は何バイトまで渡せるか

次の「一致」は送信と受信がともに成功し、受信した文字列が想定した全文と一致したことを示します。「送信失敗」は set が失敗し、後続の get は実行されなかったケースです。

| JSON バイト数 | 環境 5 指定 | 環境 6 指定 |
|---:|---|---|
| 49,343 | 一致 | 一致 |
| 49,344 | 一致 | 一致 |
| 49,345 | 一致 | 一致 |
| 65,536 | 一致 | 一致 |
| 1,048,576 | 一致 | 一致 |
| 7,999,999 | 未実施 | 一致 |
| 8,000,000 | 一致 | 一致 |
| 8,000,001 | 送信失敗 | 送信失敗 |
| 8,388,607 ～ 8,388,609 の各値 | 未実施 | 送信失敗 |

環境 6 で 7,999,998 文字を送ったときの受信結果です。

```json
{"chars": 7999998, "bytes": 8000000, "match": true}
```

環境 6 で1文字増やすと、送信時に `INVALID_PARAMETER_VALUE: The task value is too large` が返りました。今回の ASCII 文字列で確認した境界は十進の 8 MB です。環境 6 の 8 MB 前後の各サイズは1回のジョブ実行で調べました。初回は再試行回数を 0 にしても、上限超過で失敗した送信タスク4件にはそれぞれ2回の試行記録がありました。追加試験ではサーバーレスの自動最適化も無効にするため、各タスクに `disable_auto_optimization: true` を指定しました。この設定による再試行の抑止効果は比較していません。

一方、環境 5 で 49,345 バイトが渡せたのは予想外でした。そこで別のジョブを1回起動し、4サイズを追加しました。各サイズの送受信タスクに `environment_key: v5` を指定し、対応する `environment_version` を `5` にしました。この追加分はタスクごとの試行回数を記録していません。65,536、1,048,576、8,000,000 バイトは一致し、8,000,001 バイトでは送信タスクが失敗しました。後者の記録は `DatabricksServiceHttpClientException` までで、環境 6 と同じ理由で失敗したかは特定できません。

Jobs API の実行情報で環境キーとバージョンの指定を照合しましたが、実行プロセスの内部バージョンや仕様との差の原因は未確認です。環境 5 での上限緩和が保証されたとは判断できません。クラシックコンピュートでは実行していません。

## 動的値参照で 10,000 文字を渡せるか

環境 6 で1つの送信タスクに対し、get と動的値参照の受信タスクを別々に作りました。後者では method を dynamic にし、input に <code>&#123;&#123;tasks.pv6_10001.values.payload&#125;&#125;</code> を設定します。タスク名の末尾は JSON バイト数なので、これは 9,999 文字の例です。

仕様からは 10,000 文字まで動的値参照で渡せると予想しました。ところが 9,999 文字でも参照解決で失敗しました。9,997 ～ 9,998 文字に減らすと、今度はパラメーター値全体のサイズ超過を示すエラーが出ました。

たとえば 9,998 文字の試験では、input のほかに size は `10000`（5文字）、source は `pv6_10000`（9文字）、method は `dynamic`（7文字）でした。引数名や区切りをどう数えるかは未確認です。

そこで、受信側のパラメーターを input だけに絞り、別のノートブックで取り直しました。全て x であることと、出力した文字数が送信側と等しいことを照合しています。

```python
import json

value = dbutils.widgets.get("input")
n = len(value)
size = len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
dbutils.notebook.exit(json.dumps({"chars": n, "bytes": size, "all_x": value == "x" * n}))
```

比較表の get は別のジョブで取得した値です。9,997〜9,998 文字は追加試験、残りの3件は初回の値です。動的値参照の列は input だけにした3つ目のジョブの結果です。動的値参照を含む3ジョブはそれぞれ1回起動しました。

9,998 文字で試すには、送信側を `pv6_10000`、size を `10000` とし、次の受信タスクを使います。input の値は <code>&#123;&#123;tasks.pv6_10000.values.payload&#125;&#125;</code> です。

```json
{
  "task_key": "dv6_10000",
  "environment_key": "v6",
  "depends_on": [{"task_key": "pv6_10000"}],
  "max_retries": 0,
  "disable_auto_optimization": true,
  "notebook_task": {
    "notebook_path": "/Shared/example/dynamic",
    "base_parameters": {"input": "\u007b\u007btasks.pv6_10000.values.payload\u007d\u007d"}
  }
}
```

JSON の `\u007b` と `\u007d` は左右の波括弧です。API に JSON で渡す例なので、画面の入力欄には上記の波括弧を使った式を指定します。タスクの成功だけで判断せず、`all_x` が true、`chars` が 9998、`bytes` が 10000 であることを確認してください。

| 送信文字数 | JSON バイト数 | get | 動的値参照（input だけ） |
|---:|---:|---|---|
| 9,997 | 9,999 | 一致 | 一致 |
| 9,998 | 10,000 | 一致 | 一致 |
| 9,999 | 10,001 | 一致 | 参照失敗 |
| 10,000 | 10,002 | 一致 | 参照失敗 |
| 10,001 | 10,003 | 一致 | 参照失敗 |

参照失敗のメッセージには `exceeds the limit of 10000 characters` とありました。この例では引用符を含む JSON が 10,000 文字を超える位置と失敗の境界が一致しました。内部の計数方法や、マルチバイト文字でも同じ関係になるかは未確認です。

## どちらを使うか

9,998 文字でも、ほかのパラメーターがあると今回の構成では失敗しました。実際に使う引数の組み合わせで確認してください。短い識別子をパラメーターに展開するなら動的値参照で済みます。長さが変動し、1万文字に近づく値を Python で受け取るなら get を選びます。タスク値の登録に成功しても、パラメーターへの展開で止まることがあるためです。8 MB に近づくデータは、保存先を別に用意して参照先だけを渡す方法も検討できます。

#Databricks #LakeflowJobs #Python #サーバーレス #データエンジニアリング

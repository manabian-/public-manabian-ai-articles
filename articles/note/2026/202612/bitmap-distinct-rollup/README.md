# Databricks SQL のビットマップ集計で COUNT DISTINCT を正しく再集計する方法

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks SQL のビットマップ関数を使い、日別の集計結果から期間内のユニーク顧客数を求める方法を検証します。

[Databricks 公式リファレンス　bitmap_bucket_number](https://docs.databricks.com/aws/en/sql/language-manual/functions/bitmap_bucket_number)

[Databricks 公式リファレンス　bitmap_bit_position](https://docs.databricks.com/aws/en/sql/language-manual/functions/bitmap_bit_position)

[Databricks 公式リファレンス　bitmap_construct_agg](https://docs.databricks.com/aws/en/sql/language-manual/functions/bitmap_construct_agg)

[Databricks 公式リファレンス　bitmap_or_agg](https://docs.databricks.com/aws/en/sql/language-manual/functions/bitmap_or_agg)

[Databricks 公式リファレンス　bitmap_count](https://docs.databricks.com/aws/en/sql/language-manual/functions/bitmap_count)

## この記事の全体像

日別の購入者が3人、3人、2人だったとき、3日間で何人が買ったのでしょうか。今回の9件の明細では、人数を足すと8人、実際の購入者は5人でした。日ごとに顧客IDの集合をビットマップで残し、同じバケットの中で論理和（OR）を取ると、3通りの期間すべてで明細から数えた人数と一致しました。

![日別の顧客IDを同じバケット内でまとめると、4人と1人の合計5人になる](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/884c73b1d9e85fb273980dc37ce096c9f392937e/articles/note/2026/202612/bitmap-distinct-rollup/images/01-overview.png)

日をまたいで同じ人が買っても、同じビットが立つので1人として数えられます。

## 人数だけを保存すると、どこで困るか

12月1日の明細には顧客2が2回登場します。日別の `COUNT(DISTINCT id)` なら、この重複は消えます。ところが顧客2は翌日にも買い物をしています。顧客1と32769も別の日に再び購入したため、単純合算ではこの3人を二重に数えます。日別人数だけを受け取っても、前日と同じ人が何人いるのかは分かりません。

そこで、顧客ごとに対応するビットを1にしておきます。別の日にも同じビットが1なら、ORでまとめた結果も1です。最後に1の数を数えれば、複数日にわたる重複を除けます。

## 顧客1と32769を区別する鍵

公式仕様では、1個のビットマップに使える位置は0から32767までです。顧客IDを `bitmap_bucket_number` でバケットに分け、`bitmap_bit_position` でその中の位置を求めます。

実測では、顧客32768はバケット1の位置32767、次の32769はバケット2の位置0でした。顧客1も位置0ですが、こちらはバケット1です。バケットを捨ててORを取ると、この2人が同じビットに重なり、全期間で4人に減りました。

## 日別のビットマップから期間ごとに数える

生成AIが2026年12月31日（日本時間）に AWS 上の Databricks Serverless Jobs で、次のSQLを `spark.sql` から実行し、結果を照合しました。`current_version()` のランタイム表記は19.19.x、Sparkは4.2.0です。

公式資料での対象は Databricks SQL と Databricks Runtime 13.3 LTS 以上です。この方法での実行にはジョブとサーバーレスコンピュートを利用できる必要があります。最小権限は調べていません。実行アカウントの種別とリージョンは非公開です。SQL Warehouseでは実行していません。テーブルの作成や業務データの読み込みは行っていません。

日付とBIGINT型の顧客IDを用意します。`daily` が保存したい日別データの形です。掲載SQLでは保存せず、実行のたびに明細から作ります。`merged` 以降で顧客IDを参照する必要はありません。ここでは12月の3日間だけを扱うため、期間の両端を日番号で指定しました。

入力に複数の年月があると、選ぶ期間が同じ月に収まっても、別の月の同じ日番号が混ざります。明細側も同じ条件なので、この誤りは両者の比較で検出できません。複数月のデータには、期間の両端をDATE型にして日付そのもので比較する方法が考えられます（今回は未検証）。

```sql
WITH sales(d, id) AS (
    VALUES
        (DATE '2026-12-01', 1L), (DATE '2026-12-01', 2L),
        (DATE '2026-12-01', 2L), (DATE '2026-12-01', 32768L),
        (DATE '2026-12-02', 2L), (DATE '2026-12-02', 3L),
        (DATE '2026-12-02', 32769L), (DATE '2026-12-03', 1L),
        (DATE '2026-12-03', 32769L)
),
daily AS (
    SELECT d, bitmap_bucket_number(id) AS bucket,
        bitmap_construct_agg(bitmap_bit_position(id)) AS bits
    FROM sales
    WHERE id IS NOT NULL
    GROUP BY d, bitmap_bucket_number(id)
),
periods(lo, hi) AS (VALUES (1, 2), (2, 3), (1, 3)),
merged AS (
    SELECT lo, hi, bucket, bitmap_or_agg(bits) AS bits
    -- 入力は単一年月に限定
    FROM periods JOIN daily ON dayofmonth(d) BETWEEN lo AND hi
    GROUP BY lo, hi, bucket
)
SELECT lo, hi, SUM(bitmap_count(bits)) AS people
FROM merged
GROUP BY lo, hi
ORDER BY hi, lo DESC;
```

各期間について、明細を同じ範囲に絞った `COUNT(DISTINCT id)` と人数が完全に一致することを判定条件にしました。

![12月1〜2日で5人、2〜3日で4人、1〜3日で5人。いずれも明細との人数差は0人](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/884c73b1d9e85fb273980dc37ce096c9f392937e/articles/note/2026/202612/bitmap-distinct-rollup/images/02-periods.png)

1日から2日までの時点で、3日間に現れる5人全員が購入しています。

## 0、負数、NULLを含めるとどうなるか

顧客0はバケット0の位置0、顧客−1は同じバケットの位置1でした。この2人を1日と2日の両方に加え、3日にNULLを1件加えたところ、明細とビットマップの両方で7人になりました。

掲載SQLは内部結合なので、該当する顧客IDのない期間は結果に出ません。期間単位の0人補完は未検証です。

今回のSQLは `COUNT(DISTINCT id)` に合わせ、ビットマップを作る前にNULLを除いています。全員のIDがNULLだと集計対象の行自体が消えます。追加試験では、グループの一覧に集計結果を左外部結合し、`COALESCE` で0を補ったところ、NULLだけのグループも明細と同じ0人になりました。

## 日別集計に何を残すか

日付、バケット番号、ビットマップの3列を残すと、日単位の期間を後から選べます。IDは日をまたいでも同じ人に同じ値が割り当てられ、別人と衝突しないことが前提です。日別の集計から、日の途中で区切った期間の購入者は復元できません。

今回は日付とバケットの組み合わせが5組あり、`octet_length(bits)` はすべて4096バイトでした。ビットマップ部分だけで計20,480バイトです。IDが広く散らばると、少人数でも必要なバケットが増えます。

ビットは購入の有無だけを表します。同じ日に2回購入した人が1件を取り消しても、残りの購入があるかどうかはビットだけでは分かりません。購入の取り消しや訂正があった場合は、影響した日の集計を明細から作り直す方法が考えられます（運用上の考察）。

日別の集計はSQL内の共通テーブル式（CTE）で表しました。実テーブルに書き出した場合の圧縮後の保存量、明細の読み取りがどれだけ減るか、実行時間は測っていません。

## 参考資料

2026年12月31日確認。関数の仕様は冒頭の公式リファレンスを参照しました。次の2件は、集計の粒度と購買分析を考える際に参考にした事例です。

[Databricks Blog　取引ダッシュボードの集計事例（2026年12月29日公開）](https://www.databricks.com/blog/how-global-trading-firm-runs-real-time-dashboards-100x-more-data)

[Databricks Answers　購買頻度の分析例（公開日不明）](https://answers.databricks.com/ai-solution-recency-frequency-purchase-profiling)

#Databricks #SQL #ビットマップ #データ分析 #データエンジニアリング

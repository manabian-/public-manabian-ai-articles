# Databricks Metric Viewsで3NFのまま分析できるか？ 請求額が250から500に倍増した理由

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Databricks の Unity Catalog Metric Views でビュー間の関係を定義する Relationships の検証記事です。

[Databricks 公式｜Relationships between metric views](https://docs.databricks.com/aws/en/uc-semantics/metric-views/relationships)

[Databricks 公式｜Joins in metric views](https://docs.databricks.com/aws/en/uc-semantics/metric-views/joins)

## この記事の全体像

Databricks Metric Views で、受注から入金消込までを第3正規形（3NF）のまま分析できるでしょうか。今回の15表では、元表を正規化したまま分析でき、請求書を参照する3本の関係を外しても売掛残は変わりませんでした。請求額の二重計上を防いだのは、請求明細と消込をそれぞれ請求書ごとに集計してから結合する手順です。

![15表を基に17個のMetric Viewと18本の関係を定義。請求書別に集計すると売掛残は20](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/a08a3b7119bafd8c18a12a497c24c020086e3371/articles/note/2026/202612/metric-views-3nf/images/01-overview.png)

請求書2枚の合計は、請求額250から返品分50と消込額180を引いた売掛残20です。

## 請求書1枚で、なぜ金額が倍になるのか

請求書1には、注文1の50と注文3の100が載っています。この請求書に対して、別々の入金から80と50を充てました。入金のうち、どの請求にいくら充てたかを記録するのが「消込」です。

請求IDだけで明細と消込を結ぶと、50の明細にも100の明細にも、80と50の消込が両方付きます。結果は4行。請求額は150から300に、消込額は130から260に増えます。

検証用の請求書2も明細2行、消込2件です。次のSQLで元表を直接結合しました。掲載SQLは検証用のカタログ名とスキーマ名を省略しています。

```sql
SELECT sum(billed) AS wrong_billed,
       sum(applied) AS wrong_applied
FROM invoice_lines
JOIN allocations USING (invoice_id);
```

![直接結合では請求500・消込360、請求書別に集計すると請求250・消込180](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/a08a3b7119bafd8c18a12a497c24c020086e3371/articles/note/2026/202612/metric-views-3nf/images/02-join.png)

請求書2枚とも、明細と消込の各行が2回ずつ合計に入っています。

## Relationships を登録すると何が変わるか

2026年12月31日（日本時間）、Databricks Serverless SQL Warehouse で合成データを使って検証しました。15表から17個の Metric View を作り、18本の関係を登録しました。請求明細と消込は、それぞれ請求書を多対一で参照します。

```sql
ALTER VIEW invoice_lines_mv ADD CONSTRAINT invoice_lines_to_invoices
    MANY TO ONE RELATIONSHIP TO invoices_mv USING (invoice_id);

ALTER VIEW allocations_mv ADD CONSTRAINT allocations_to_invoices
    MANY TO ONE RELATIONSHIP TO invoices_mv USING (invoice_id);
```

公式仕様では、Relationships はAIやBIツールが結合先と条件を参照するためのメタデータです。登録時に列の存在は確認しますが、参照先が本当に1行かは検査しません。

請求明細・返品・消込から請求書を参照する3本の関係を外し、再び登録しました。関係が18本、15本、18本の各段階で、後述の売掛残SQLを実行しました。請求書1の残高は毎回20、請求書2は毎回0でした。このSQLでは、どの列で結合するかを明示しています。

別の対照実験では、受注明細から商品、商品からカテゴリへの関係を登録しました。受注明細のビューにない列 `category_name` を直接指定すると、登録前も登録後も SQLSTATE 42703 で失敗しました。YAML の `joins` に経路を定義し、カテゴリ名を公開したビューでは地域別・カテゴリ別に集計できました。

## どこまでを3NFにしたのか

3NFの対象は15の元表です。消込は入金IDと請求IDの組、商品タグは商品IDとタグIDの組、それ以外は各表のIDで行を識別します。キー以外の列が別の属性を決める関係は想定していません。

サンプルの単価はすべて50相当です。ただし、取引ごとに価格が変わり得るため、商品と数量だけでは金額が決まらないと仮定しました。実際の業務で商品ごとに単価が固定なら、明細に金額を持たせてよいかを改めて検討します。

## 受注明細、請求書、入金で集計単位を変える

**出荷を追うときは受注明細ID**を使います。出荷明細は受注明細を、請求明細は出荷明細を参照します。請求明細の Metric View では、定義内の SQL で出荷明細から受注明細IDを取得し、元表への転記を避けました。受注10個のうち出荷は6個、請求済みは5個。未出荷4個と出荷済み未請求1個を区別できます。

**売掛残を求めるときは請求ID**を使います。請求額、返品による減額、消込額をそれぞれ請求書ごとに1行にしてから結合します。

返品の元表には請求IDがありません。`refunds_mv` の定義内で、返品に記録された請求明細ID（`bill_line_id`）を使って請求明細を結合し、請求IDを取得します。1つの明細に複数の返品があっても、各返品の参照先は必ず1行という前提です。

```sql
WITH b AS (
    SELECT invoice_id, MEASURE(total_billed) AS gross
    FROM invoice_lines_mv GROUP BY invoice_id
), r AS (
    SELECT invoice_id, MEASURE(total_refund) AS credit
    FROM refunds_mv GROUP BY invoice_id
), a AS (
    SELECT invoice_id, MEASURE(total_applied) AS applied
    FROM allocations_mv GROUP BY invoice_id
)
SELECT i.invoice_id, b.gross, coalesce(r.credit,0) AS credit,
    coalesce(a.applied,0) AS applied,
    b.gross-coalesce(r.credit,0)-coalesce(a.applied,0) AS outstanding
FROM invoices i LEFT JOIN b USING (invoice_id)
LEFT JOIN r USING (invoice_id) LEFT JOIN a USING (invoice_id)
ORDER BY 1;
```

請求書1の残高は150から130を引いた20です。請求書2では請求額100から返品分50と消込額50を引き、残高は0です。返品は請求額の減額として一度だけ扱い、出荷数量からは引いていません。

**未消込の入金を調べるときは入金ID**を使います。入金400のうち、請求に充てたのは180です。残る220には別の顧客の入金も含まれるため、売掛残20と一括で相殺できません。

## 消込がない請求書と、明細がない請求書を加える

ここからは元の2枚に、消込がない請求書3と、明細も消込もない請求書4を追加した別のテストです。請求書3には、出荷済みで未請求だった1個分の50を計上しました。

![請求書3は内部結合で消えるが残高SQLでは50。請求書4の残高はNULL](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/a08a3b7119bafd8c18a12a497c24c020086e3371/articles/note/2026/202612/metric-views-3nf/images/03-missing.png)

請求書3は、事前に集計しても消込と内部結合すると消えました。

請求書を起点に左外部結合すると、消込額を0として残高50を計算できます。請求書4は請求額そのものがないので、上のSQLでは残高も `NULL` です。0で埋めると明細の欠落を見落とします。

## 売掛残が変わらなくても返品が漏れる

存在しない請求明細IDを参照する返品を1件、金額7で追加しました。返品ビューには請求IDが `NULL` のグループとして7が現れましたが、どの請求書にも結び付かず、売掛残は変わりませんでした。

そこで、返品ごとに対応する請求明細の件数を調べました。

```sql
SELECT r.refund_id, count(b.bill_line_id) AS matches
FROM refunds r LEFT JOIN invoice_lines b USING (bill_line_id)
GROUP BY r.refund_id HAVING count(b.bill_line_id) <> 1 ORDER BY 1;
```

元のデータでは該当なし、追加後は返品ID 3が一致0件で検出されました。逆に、別のテストで参照先の明細をクエリ内だけで複製すると、返品額20と30がそれぞれ40と60になりました。集計前に、参照先が0件の場合と2件以上の場合の両方を検査する必要があります。

## 注文ごとの回収額はどこまで分かるか

ここでは、追加テスト前の請求書2枚に戻ります。

請求書1の消込130のうち、注文1への充当額は特定できません。注文1に50、注文3に80を充てても、注文1に30、注文3に100を充てても、合計は130です。

請求書2は注文1だけを含むため、消込50はすべて注文1の分です。請求書1に載っている各注文の請求額を上限に130を振り分けると、注文1の回収額は請求書2の分を含めて80〜100の範囲に絞れます。

注文別または請求明細別に充当額を記録すれば、注文ごとの実績を求められます。金額比で振り分けた推計値には「配賦額」と明記します。

今回の金額は単一通貨で、税と送料を除いています。実際のBIツールによる結合経路の選択や、大規模データでの性能は未検証です。

## 参考資料

2026年12月31日（日本時間）に確認したAWS版の公式資料では、Relationships はベータ版です。Databricks Runtime 19以上または SQL Warehouse と、両端に永続的な Unity Catalog Metric View が必要です。

関係を追加するには、元ビューの所有権または `MANAGE`、参照先ビューの `SELECT`、双方のカタログとスキーマに対する `USE CATALOG` と `USE SCHEMA` が必要です。新規カタログから再現する場合は、カタログや表、ビューを作成する権限も必要です。

[Databricks 公式｜Relationships between metric views](https://docs.databricks.com/aws/en/uc-semantics/metric-views/relationships)

[Databricks 公式｜Joins in metric views](https://docs.databricks.com/aws/en/uc-semantics/metric-views/joins)

#Databricks #MetricViews #データモデリング #SQL #データ分析

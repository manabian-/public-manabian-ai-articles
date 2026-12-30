# Databricks Metric Views の Composability を48ケースで徹底検証　同じ成約率が25%と20%に分かれた理由

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks の Unity Catalog Metric Views で既存のフィールドやメジャーを組み合わせる Composability と、集計・物理化・定義変更の挙動を検証します。

[Databricks「Composability とウィンドウメジャー」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/advanced-techniques#composability)

[Databricks「Metric View の YAML 構文」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/yaml-reference)

[Databricks「Metric View の物理化」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/materialization)

## この記事の全体像

物理化した Metric View で、同じ成約率を求める2つの式はいつ一致するのでしょうか。商談を追加して手動更新する前に、全体の率を別々の SQL で照会すると25%と20%、同じ SELECT に並べると両方25%でした。5段先での集計や結合、定義変更など48ケースを扱い、このうちケース43の別利用者による照会は未確認です。

![商談の例では元表の追記後、別々の SQL で25%と20%、同じ SELECT で両方25%。顧客単位の25%は別データ。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/f27e18055b3f158722b36ae68510890c0f3db433/articles/note/2026/202612/metric-views-composability/images/01-overview.png)

図1　同じ孫のビューでも、全体の成約率をどう照会するかで、実行計画の読み取り先が変わりました。

## 検証ケース別の目次

同じ成約率が分かれた場面はケース13、売上と予算の組み合わせは16、1対多のエラーと回避例は23〜24、パラメーター付きの子と孫は39〜40、参照の深さは44〜45から読めます。

**A　同じ定義の中で、どの名前を参照できるか**

- [01　先に定義したメジャーから新しい指標を作る](#case-01)
- [02　定義順を逆にする、自己参照する、互いに参照する](#case-02)
- [03　MEASURE を省く、二重に集計する](#case-03)
- [04　親が公開しない元表の列や2段上の指標を参照する](#case-04)
- [05　同名の項目を親と子に置き、source で区別する](#case-05)

**B　成約率を5段先で集計する**

- [06　source.* でまとめて取り込み、EXCEPT で一部を置き換える](#case-06)
- [07　商談数を分母にした成約率を5段先まで参照する](#case-07)
- [08　地域別の率を通常ビューで平均するとどうなるか](#case-08)
- [09　COUNT DISTINCT 同士の比率を5段先で計算する](#case-09)
- [10　分母がゼロ、NULL、該当行なしのときの違い](#case-10)

**C　孫の物理化とデータの鮮度**

- [11　親と子はそのままに、孫だけを物理化する](#case-11)
- [12　孫とひ孫で、物理化先を使う照会を比べる](#case-12)
- [13　元表だけ更新すると、同じ成約率が25%と20%に分かれる](#case-13)
- [14　結果キャッシュと物理化先の読み取りを切り分ける](#case-14)
- [15　手動更新と元データの復元で、両式はそろうか](#case-15)

**D　ギャラクシースキーマからスターを作る**

- [16　売上明細と月次予算をそのまま結合する](#case-16)
- [17　商品×月にそろえて物理スターを作る](#case-17)
- [18　2つの Metric View を SQL で結合し、論理スターを作る](#case-18)
- [19　売上だけの月、予算だけの商品を総計に含める](#case-19)
- [20　予算の分割と、両方の月が NULL の場合を比較する](#case-20)

**E　結合で売上や件数が増える条件**

- [21　売上2行と問い合わせ3行をクエリ時に結合する](#case-21)
- [22　商品を中心に、売上・予算の2枝を1対多で結合する](#case-22)
- [23　1対多を含む子で、商品数の総計は成功し、売上の総計は失敗する](#case-23)
- [24　商品列を省く方法と ROLLUP で総計を取得する方法](#case-24)
- [25　1対多の子を別の表とさらに結合する](#case-25)
- [26　スノーフレークスキーマで商品から分類までたどる](#case-26)
- [27　リレーションシップを登録するだけで、予算も読めるか](#case-27)

**F　フィルター、集計粒度、時系列**

- [28　親の決済条件と子の地域条件を組み合わせる](#case-28)
- [29　条件付き集計と HAVING、WHERE を使い分ける](#case-29)
- [30　LOD で顧客ごとに集計してから平均する](#case-30)
- [31　LOD で地域を分母から外すと、顧客の絞り込みはどうなるか](#case-31)
- [32　前月差と累計を、月の欠損や絞り込みの前後で比べる](#case-32)
- [33　カレンダーの月を連番の期間に置き換える](#case-33)

**G　親の定義を変えたときの影響**

- [34　既存メジャーの式を変えると、孫の値も変わるか](#case-34)
- [35　親に列を追加したら、どこまで作り直す必要があるか](#case-35)
- [36　親の列を削除すると、残したメジャーも読めなくなるか](#case-36)
- [37　CREATE OR REPLACE で循環参照を作ると、元の定義は残るか](#case-37)
- [38　ALTER VIEW で変更と復元を行い、ID・所有者・権限を確認する](#case-38)

**H　パラメーター、メタデータ、BI と権限**

- [39　親子のパラメーター名をそろえると値が渡るか](#case-39)
- [40　1対多の親からパラメーター付きの子・孫を作れるか](#case-40)
- [41　説明、表示名、同義語と自動の列名を確認する](#case-41)
- [42　BI 互換モードで SUM、AVG、SELECT * を試す](#case-42)
- [43　孫だけを共有した利用者も照会できるか](#case-43)

**I　参照の深さと照会時間**

- [44　前段の計算を5回重ねると、各段は正しく計算されるか](#case-44)
- [45　別々の Metric View を何段まで参照できるか](#case-45)
- [46　同じ YAML 内でメジャーを2,000段、フィールドを500段つなぐ](#case-46)
- [47　独立した式を並べる場合と、直前の式を2回参照する場合](#case-47)
- [48　フィールドの明示指定と source.* で照会時間を比べる](#case-48)

## 検証環境と段数の数え方

Databricks on AWS の Serverless SQL Warehouse（2X-Small、DBSQL 2026.49）を使用しました。検証は2026年12月30日（UTC）。データはすべて合成で、定義は原則 YAML 1.1 です。

公式資料が説明する Composability には、同じ Metric View 内で先に定義した項目を参照する方法と、別の Metric View を source に指定してその項目を参照する方法があります。以降は、参照元を親、その親を使うビューを子、さらに子を使うビューを孫と呼びます。テーブル直上を0段とし、ビュー間の参照を1回たどると1段です。

これまでの1,372件にパラメーター関連の65件を加え、SQL の実行記録を48ケースに整理しました。合計1,437件には、作成、照会、再試行、意図したエラー、件数制限で失敗した操作も含みます。メタストアの件数制限に達したため、追加試験の一部は同一セッション内の一時 Metric View で行いました。

掲載コードは実行した定義や照会の抜粋です。テーブル名などは例示用に置き換え、整形しています。掲載用に整理したコードの一括実行は試していません。

## A　同じ定義の中で、どの名前を参照できるか

<a id="case-01" name="case-01"></a>

### 01　先に定義したメジャーから新しい指標を作る

決済済みの売上が東2、西1と4、無効な売上が東100という4行を使いました。決済済みだけの合計は7です。先に定義した売上を使って1を足すと、8が返りました。

```yaml
version: 1.1
source: demo.retail.sales
filter: state = 'paid'
measures:
  - name: a
    expr: SUM(amount)
  - name: z
    expr: MEASURE(a) + 1
```

`fields` は地域など、どの単位で見るかを表す項目です。`measures` は合計や件数など、指定された単位で集計する指標です。SQL からは次のように呼びます。

```sql
SELECT MEASURE(z) FROM demo.retail.sales_metrics;
```

<a id="case-02" name="case-02"></a>

### 02　定義順を逆にする、自己参照する、互いに参照する

同じ式で z を a より上に置くと、作成時に a を解決できませんでした。z 自身を参照する式も、a と z がお互いを参照する式も同じく失敗しました。フィールドでも、先に地域を a と名付けてから文字を連結した b は使え、順序を逆にすると失敗しました。

<a id="case-03" name="case-03"></a>

### 03　MEASURE を省く、二重に集計する

同じ YAML 内で先行メジャーを `a + 1` と書くと、この環境では8になりました。元表にも同名の列を用意した例でも、メジャーを先に置くと8、後に置くと `MISSING_GROUP_BY` でした。

親のメジャーに対する `m0 + 1` は失敗しました。`SUM(MEASURE(source.m0))` は集計の入れ子として拒否され、フィールドに `MEASURE(source.m0)` を置いた定義も作成できませんでした。以降、合成するメジャーには `MEASURE()` を明記します。

<a id="case-04" name="case-04"></a>

### 04　親が公開しない元表の列や2段上の指標を参照する

親が公開した amount は子で合計でき、7になりました。親の件数を子の `COUNT(*)` で確かめると3件。親の売上メジャーと子で計算した合計を足すと14です。

一方、親がフィルターにだけ使っていた state は子の集計にもフィルターにも使えませんでした。途中のビューで公開しなかった元のメジャー m0 を孫から直接参照する試みも、名前が解決できず失敗しました。

<a id="case-05" name="case-05"></a>

### 05　同名の項目を親と子に置き、source で区別する

親の m0 は7です。子で同じ名前の m0 を「親の m0 ＋ 100」とし、その後に別のメジャーを定義しました。

```yaml
measures:
  - name: m0
    expr: MEASURE(source.m0) + 100
  - name: z
    expr: MEASURE(m0)
```

z は107でした。最後の式を `MEASURE(source.m0)` に変えると7です。名前が重複しないときは、修飾の有無にかかわらず7でした。

フィールドにも同じ違いが出ました。子の amount を行ごとに10増やすと、子の値を使った合計は37、親を明示した合計は7です。

## B　成約率を5段先で集計する

<a id="case-06" name="case-06"></a>

### 06　source.* でまとめて取り込み、EXCEPT で一部を置き換える

親のフィールドとメジャーをすべて取り込むには、それぞれに `source.*` を指定します。次は商談の例で使った1段目の定義です。

```yaml
version: 1.1
source: demo.retail.rate0
fields:
  - expr: source.*
measures:
  - expr: source.*
```

親にある名前をそのまま追加すると重複エラーです。ケース05の売上の例で、m0 だけを外して同じ名前を定義し直しました。

```yaml
measures:
  - expr: source.* EXCEPT (m0)
  - name: m0
    expr: MEASURE(source.m0) * 10
  - name: k
    expr: MEASURE(m0) + 1
```

結果は71。除外した後でも、親を明示して1を足す別の定義では8になりました。除外する対象は一括で公開する列です。フィールドの同名置換でも、ケース05の37と7を再現できました。

<a id="case-07" name="case-07"></a>

### 07　商談数を分母にした成約率を5段先まで参照する

東は1件中1件成約。西は4件中1件と、5件中0件の2行です。基底の rate0 で成約数、商談数、成約率を定義しました。

```yaml
version: 1.1
source: demo.retail.deals
fields:
  - name: region
    expr: region
measures:
  - name: won
    expr: SUM(wins)
  - name: leads
    expr: SUM(attempts)
  - name: rate
    expr: MEASURE(won) / NULLIF(MEASURE(leads), 0)
```

1段目はケース06の一括指定です。2〜5段目は直前のビューを source にし、率そのものを参照しました。5段目の主要部分は次のとおりです。

```yaml
version: 1.1
source: demo.retail.rate4
fields:
  - name: region
    expr: source.region
measures:
  - name: won
    expr: MEASURE(source.won)
  - name: leads
    expr: MEASURE(source.leads)
  - name: rate
    expr: MEASURE(source.rate)
  - name: pct
    expr: 100 * MEASURE(source.rate)
```

0〜5段のすべてで、東100%、西約11.11%、全体20%でした。5段目で百分率に換算した pct は20です。元表の成約数2を商談数10で割った結果と一致します。

<a id="case-08" name="case-08"></a>

### 08　地域別の率を通常ビューで平均するとどうなるか

地域別の成約率を通常の一時ビューに出して AVG を取ると、約55.56%でした。次のサブクエリでも同じ値です。1件の東と9件の西が同じ重みになるためです。全商談に対する成約率20%とは約35.56ポイントの差になります。

```sql
SELECT AVG(r)
FROM (
  SELECT region, MEASURE(rate) AS r
  FROM demo.retail.rate5
  GROUP BY region
);
```

<a id="case-09" name="case-09"></a>

### 09　COUNT DISTINCT 同士の比率を5段先で計算する

同じ顧客が複数地域に現れる別のデータを用意しました。東はAが成約、Bが未成約。西はAが成約、CとDが未成約です。Aは東西で1回ずつ成約しています。

```yaml
measures:
  - name: winners
    expr: COUNT(DISTINCT CASE WHEN won = 1 THEN client END)
  - name: contacts
    expr: COUNT(DISTINCT client)
  - name: conv
    expr: MEASURE(winners) / NULLIF(MEASURE(contacts), 0)
```

一時ビューの0〜5段で、成約した顧客は全体でAだけ、顧客数は4人でした。5段目で地域別と総計を同時に返す ROLLUP でも、全体は25%です。地域別の人数を足すと2/5の40%、地域別の率を平均すると約41.67%になるため、このデータで違いを見分けられます。

![商談は東1/1、西1/9、全体2/10。顧客は東1/2、西1/3、全体1/4。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/f27e18055b3f158722b36ae68510890c0f3db433/articles/note/2026/202612/metric-views-composability/images/02-rates.png)

図2　顧客単位の全体集計では、東西のAを1人として数えました。

<a id="case-10" name="case-10"></a>

### 10　分母がゼロ、NULL、該当行なしのときの違い

子に通常の割り算、分母を NULLIF で保護する式、その結果を COALESCE で0に置き換える式を並べました。ビューの作成は成功しました。

通常の式で分母0のグループを選ぶと `DIVIDE_BY_ZERO`。分母が NULL のグループと、該当行のない全体集計は NULL でした。保護した式は3ケースとも NULL、0に置き換えた式はすべて0です。

分母が正の2行は6/3と4/1で、合計の比率は10/4です。分母が0の行に分子9、NULL の行に分子7があると、全体では26/4の6.5になりました。NULLIF だけではこれらの行の分子は除外されません。

## C　孫の物理化とデータの鮮度

<a id="case-11" name="case-11"></a>

### 11　親と子はそのままに、孫だけを物理化する

ここからはケース07の商談に戻ります。1段目の rate1 から、5段の試験とは別の枝を作りました。孫 rate_mat で地域別の成約数・商談数・成約率を事前集計し、ひ孫 rate_after_mat が孫を参照する構成です。

```yaml
version: 1.1
source: demo.retail.rate1
fields:
  - expr: source.*
measures:
  - expr: source.*
materialization:
  mode: relaxed
  materialized_views:
    - name: by_region
      type: aggregated
      dimensions: [region]
      measures: [won, leads, rate]
```

定期更新は設定していません。作成直後の計画では元表を読み、管理パイプラインの初回更新後は地域別の照会で by_region が選ばれました。作成の成否と更新の完了は別に確認しました。

```sql
DESCRIBE EXTENDED demo.retail.rate_mat;
```

```sql
EXPLAIN EXTENDED
SELECT region, MEASURE(rate)
FROM demo.retail.rate_mat
GROUP BY region;
```

<a id="case-12" name="case-12"></a>

### 12　孫とひ孫で、物理化先を使う照会を比べる

更新状態が Succeeded になった後、EXPLAIN EXTENDED の物理計画で PhotonScan の読み取り先を調べました。孫でもひ孫でも、地域別の率、全体の成約数と商談数、両者から再計算した全体の率は by_region が選ばれました。

全体の `MEASURE(rate)` を直接求めたときは元表 deals が選ばれました。ひ孫には物理化の設定を加えていません。この時点ではどちらの式でも成約率は20%でした。

<a id="case-13" name="case-13"></a>

### 13　元表だけ更新すると、同じ成約率が25%と20%に分かれる

東に「成約1件、商談2件」を1行追加しました。元表では成約3件、商談12件で25%です。孫の手動更新を始める前に、次の2本を別々に実行しました。

```sql
SELECT MEASURE(rate)
FROM demo.retail.rate_mat;
```

```sql
SELECT MEASURE(won) / NULLIF(MEASURE(leads), 0)
FROM demo.retail.rate_mat;
```

1本目は25%、2本目は20%。ひ孫でも同じ差が出ました。地域別に聞くと東はまだ100%で、更新後の2/3には変わっていませんでした。物理化していない親では両式とも25%でした。

では、ダッシュボードの1つのクエリで2式を並べたらどうでしょうか。元表への追記をもう一度行い、孫とひ孫で次の形を試しました。

```sql
SELECT MEASURE(rate) AS direct,
       MEASURE(won) / NULLIF(MEASURE(leads), 0) AS derived
FROM demo.retail.rate_mat;
```

**全体では両列とも25%でした。** 列の順序を逆にしても同じです。別々に照会したときに20%を返した再計算の式も、同じ SELECT に入れると25%になりました。実行計画では、2式を並べた全体集計で元表が選ばれました。

一方、この2式に region を加えて地域別に集計すると、物理化先が選ばれ、東は両列とも更新前の100%でした。2式が一致することだけでは、元表の最新値を読んだかどうかは分かりません。

![全体の成約率は追記後に別々の照会で25%と20%、削除後は20%と25%。同時に照会するとそれぞれ両方25%、両方20%。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/f27e18055b3f158722b36ae68510890c0f3db433/articles/note/2026/202612/metric-views-composability/images/03-freshness.png)

図3　元表への追記後と削除後では、物理化先が古いままのときに生じる差の向きが逆転しました。

<a id="case-14" name="case-14"></a>

### 14　結果キャッシュと物理化先の読み取りを切り分ける

最初の鮮度試験では、結果キャッシュを `SET use_cached_result = false` で無効化しました。4時点、3ビュー、3種類の照会で計36件です。クエリIDで Query History と突き合わせると、全件が `result_from_cache = false` でした。

再試験では、直接照会、再計算、同じ SELECT に2式を並べる照会、その列順を逆にした照会、地域別に2式を並べる照会の5通りを試しました。4時点、3ビューで計60件です。こちらも履歴で60件すべてが結果キャッシュを使っていないことを確認しました。

元表への追記後、孫で率を直接求めると4行、分子と分母から再計算すると2行、2式を並べて全体を照会すると4行を読みました。追加した行を削除した直後は、順に3行、2行、3行です。

元表の行数が4行から3行に変わると、全体の率を直接求めたときと、全体の2式を並べたときの読み取り行数が変わりました。実行計画の参照先と整合しています。実行時のテーブル名を Query Profile 画面で照合するところまでは試していません。

公式資料では、relaxed は物理化先の鮮度を検証せず、書き換えの対象になる照会では最終更新の値を使うと説明しています。この例では結果キャッシュを無効化しても、物理化先の更新時点の違いが残りました。

<a id="case-15" name="case-15"></a>

### 15　手動更新と元データの復元で、両式はそろうか

```sql
REFRESH MATERIALIZED VIEW demo.retail.rate_mat;
```

手動更新後、孫・ひ孫の両式で25%、東で約66.67%を確認しました。試験で加えた1行を取り除き、元の3行と一致することを確認して再更新すると、全体は両式とも20%に戻りました。最初の試験での手動更新は2回とも約53秒でした。

再試験では、追加した1行を削除してから再更新を始めるまでの間にも照会しました。元表は2/10に戻り、全体の率を直接求めると20%、別の SQL で再計算すると25%でした。同じ SELECT に並べた場合は両列とも20%でしたが、地域別の東はまだ両列とも約66.67%です。再更新後は全体20%、東100%に戻りました。

ダッシュボードの総計と内訳が合わないときは、両方の発行 SQL と実行計画、元表への反映時刻、物理化の更新完了時刻を確認します。今回の手動更新の結果からは、定期更新でどの程度の遅延が生じるかまでは分かりません。

## D　ギャラクシースキーマからスターを作る

<a id="case-16" name="case-16"></a>

### 16　売上明細と月次予算をそのまま結合する

2つのファクトが商品と月のディメンションを共有するギャラクシースキーマを用意しました。売上明細は4行、予算は3行です。Tea の1月の売上は60と40の2行に分かれ、同じ月の予算は120の1行です。

商品と月で直接 FULL OUTER JOIN してから合計すると、売上は180、予算は320になりました。元の予算は200です。Tea の予算120が明細2行にそれぞれ付いた分だけ増えています。

<a id="case-17" name="case-17"></a>

### 17　商品×月にそろえて物理スターを作る

両ファクトをそれぞれ商品×月に集約してから、完全外部結合で月次ファクトを作りました。商品と月のディメンションをその周りに置くスター構成です。

```sql
CREATE TABLE demo.retail.fact_monthly USING DELTA AS
WITH a AS (
  SELECT item_id, period_id, SUM(amount) AS actual
  FROM demo.retail.fact_sales GROUP BY ALL
), b AS (
  SELECT item_id, period_id, SUM(target) AS budget
  FROM demo.retail.fact_budget GROUP BY ALL
)
SELECT item_id, period_id, actual, budget
FROM a FULL OUTER JOIN b USING (item_id, period_id);
```

このテーブルを source にし、YAML の joins で商品と月を参照しました。売上と予算を親で定義し、子で達成率を計算します。

```yaml
measures:
  - expr: source.*
  - name: attainment
    expr: MEASURE(source.revenue) / NULLIF(MEASURE(source.plan), 0)
```

![売上4行と予算3行を商品×月の4行にまとめると全体180/200、1月130/200。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/f27e18055b3f158722b36ae68510890c0f3db433/articles/note/2026/202612/metric-views-composability/images/04-star.png)

図4　商品と月の組み合わせを先にそろえると、明細の数に応じて予算が重複する問題を避けられました。

今回の Delta テーブルは作成時点のスナップショットです。ケース11の自動作成された物理化先とは更新方法が異なります。

<a id="case-18" name="case-18"></a>

### 18　2つの Metric View を SQL で結合し、論理スターを作る

売上と予算を別々の Metric View にして、次の SQL を新しいビューの source に指定しました。独立した指標を組み合わせるクエリ時 JOIN は、確認した公式資料ではベータです。

```sql
SELECT COALESCE(a.item_id, b.item_id) AS item_id,
       COALESCE(a.period_id, b.period_id) AS period_id,
       MEASURE(a.amount_sum) AS actual,
       MEASURE(b.target_sum) AS budget
FROM demo.retail.amount_mv a
FULL OUTER JOIN demo.retail.target_mv b
  ON a.item_id = b.item_id
 AND a.period_id = b.period_id
GROUP BY ALL
```

この結果に物理スターと同じディメンションを結合し、子で達成率を求めました。初期データでは両方式とも商品×月が4行。両方向の EXCEPT ALL で、重複行の数を含めて差分は0行でした。

<a id="case-19" name="case-19"></a>

### 19　売上だけの月、予算だけの商品を総計に含める

1月は Tea が売上100／予算120、Coffee が30／60、Juice は売上が NULL で予算20です。2月の Tea には売上50があり、予算は NULL です。両方式とも、片側が欠けた2行の達成率は NULL でした。

全体は180/200の90%、1月は130/200の65%。全体では予算のない2月も売上に含みます。「予算のある月の達成率」を求めるなら、どの期間の売上を分子に含めるかも決める必要があります。

<a id="case-20" name="case-20"></a>

### 20　予算の分割と、両方の月が NULL の場合を比較する

追加試験では、物理スターを作る SELECT と一時 Metric View を結合する SQL を同じ入力で比較しました。永続テーブルの再作成はしていません。

Tea の1月の予算120を70と50に分けた場合、明細の直接結合は売上280／予算320となりました。両方式ではいずれも180／200で、差分は0行でした。

別の試行で、商品IDが1、月IDが NULL の売上30と予算40を追加しました。普通の等値結合では NULL 同士は一致しません。事前集約した側には売上だけの行と予算だけの行が残り、論理スター側では結合後の COALESCE と GROUP BY ALL を通した結果、売上30と予算40が1行にまとまりました。

![月NULLを追加すると事前集約6行と論理スター5行。月の比較をNULL安全等価にすると両方5行。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/f27e18055b3f158722b36ae68510890c0f3db433/articles/note/2026/202612/metric-views-composability/images/05-keys.png)

図5　月が NULL の売上と予算を加えると、達成率は両方式とも210/240で87.5%でしたが、商品と月をキーにした行数は異なりました。

各方式で月IDを通常の等値条件で結合し、その結果を比較すると、事前集約側にだけある行が2行、論理スター側にだけある行が1行でした。商品と月のディメンションを結合しても件数差は残りました。

比較条件を両方式でそろえ、重複行も数える EXCEPT ALL を両方向に実行し直しました。月の比較を `a.period_id <=> b.period_id` にすると、どちらも5行で、両方向とも差分0行です。両方式の結合条件の中だけで月IDの NULL をデータにない −1 に置き換えた場合も、両方向とも差分0行でした。出力の月IDは NULL のままです。

不明な月が同一期間とは限りません。月の不明なデータをまとめてよいかは、結合の条件を選ぶ前に確認します。

## E　結合で売上や件数が増える条件

<a id="case-21" name="case-21"></a>

### 21　売上2行と問い合わせ3行をクエリ時に結合する

西の売上は1と4、問い合わせは3件です。地域で結合すると2×3の6行になりました。売上を表すフィールドを SUM すると15、売上メジャーを使うと5です。

```sql
SELECT s.region,
       SUM(s.amount) AS joined_sales,
       MEASURE(s.m0) AS sales,
       MEASURE(s.orders) AS orders,
       MEASURE(t.cases) AS tickets,
       COUNT(*) AS joined_rows
FROM demo.retail.sales_mv s
JOIN demo.retail.tickets t ON s.region = t.region
GROUP BY s.region;
```

注文は2件、問い合わせは3件で、注文あたりの問い合わせは1.5件。元表ごとに先に集約した対照と一致しました。売上側を合成した子に変えても同じ結果で、完全外部結合では問い合わせしかない北も残りました。

<a id="case-22" name="case-22"></a>

### 22　商品を中心に、売上・予算の2枝を1対多で結合する

今度は YAML の中で、商品表の1行に複数の売上明細と予算行が対応するようにしました。元の Tea の1月予算が120のデータを使いました。

```yaml
joins:
  - name: s
    source: demo.retail.fact_sales
    on: source.item_id = s.item_id
    cardinality: one_to_many
    rely:
      at_most_one_match: true
  - name: b
    source: demo.retail.fact_budget
    on: source.item_id = b.item_id
    cardinality: one_to_many
    rely:
      at_most_one_match: true
```

一時ビューの親では商品数3、売上180、予算200。親に直接、売上と予算の比率を問い合わせると90%になりました。

この向きの `at_most_one_match` は、売上や予算の各行に対応する商品が最大1行という宣言です。Tea に複数の売上行があることとは両立します。公式資料によると実行時には検証されないため、商品キーが一意であることが前提です。

<a id="case-23" name="case-23"></a>

### 23　1対多を含む子で、商品数の総計は成功し、売上の総計は失敗する

一時 Metric View の親で売上と予算を定義し、子で達成率を求めました。商品別は Coffee 50%、Juice は NULL、Tea 125%です。Tea は2月を含む売上150を予算120で割っています。

ところが商品別の GROUP BY を外して全体を照会すると、`LateralColumnAliasReference` を含む `INTERNAL_ERROR` になりました。フィールドとメジャーを明示するか一括指定するかの4通りで再現しました。

率を選択しない場合だけでなく、子から率の定義自体を外しても失敗しました。さらに売上の1枝だけにしても、rely を外しても、商品列の名前を変更しても失敗しました。

ここで、1対多の有無と集計対象を分けて確かめました。商品だけ、商品と売上、商品と売上・予算の3通りの親を作り、いずれも商品数を `COUNT(*)` で定義しました。子で商品名と商品数だけを明示した場合も、親の項目を一括で取り込んだ場合も、総計は3でした。

売上を含む2通りでは、それぞれ一括指定で作った子に対して、照会するメジャーだけを変えました。次は売上と予算の2枝を持つ場合です。子の two_all で、商品数を items、売上を amt、予算を tgt と呼びます。

```sql
SELECT MEASURE(items) FROM two_all;
```

```sql
SELECT MEASURE(amt) FROM two_all;
```

商品数は3、売上は内部エラーです。1枝でも同じ結果でした。では、もう一方の枝にある予算はどうでしょうか。

```sql
SELECT MEASURE(tgt) FROM two_all;
```

予算も同じ内部エラーでした。親からは総計200を取得でき、子でも商品別なら Coffee 60、Juice 20、Tea 120 が返りました。子で ROLLUP を使うと、この3行と総計200の行を一緒に取得できました。

次に、同じ2枝の親にメジャーを追加しました。子は全メジャーを取り込み、商品名のフィールドを残す場合とフィールドを1つも定義しない場合を比べました。次の図は、各メジャーの総計を1つずつ照会した結果です。

![親とフィールドなしの子は8指標とも成功。商品名を残した子は商品数と商品表のID合計が成功し、結合先を集計する6指標は内部エラー。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/f27e18055b3f158722b36ae68510890c0f3db433/articles/note/2026/202612/metric-views-composability/images/06-joins.png)

図6　商品名を残した子では、同じ SUM でも、商品表と結合先のどちらの列を参照するかで結果が分かれました。

例えば、親で定義した `SUM(source.item_id)` は商品名を残した子からも6を取得できましたが、`SUM(s.item_id)` と `SUM(b.item_id)` は内部エラーになりました。ID の合計は参照先を変えるための対照です。

`COUNT(*)` は3を返しましたが、結合先の金額が NULL でない行を数える `COUNT(s.amount)` と `COUNT(b.target)` は内部エラーでした。今回の8指標では、集計関数の種類よりも、集計する列がどの表にあるかで成否が分かれました。

<a id="case-24" name="case-24"></a>

### 24　商品列を省く方法と ROLLUP で総計を取得する方法

1枝の子に売上だけを定義し、フィールドを省くと、総計180を取得できました。その子に商品フィールドを加えると全体集計が失敗しました。2枝でも、商品列を持たない子では売上180、予算200、達成率90%でした。

商品列を残す場合は、次のように商品別と総計を一緒に求めると、4行を取得できました。

```sql
SELECT item, GROUPING(item),
       MEASURE(amt), MEASURE(target), MEASURE(pct)
FROM schild
GROUP BY ROLLUP(item)
ORDER BY 1;
```

この例の子 schild では、予算メジャーの名前は target です。GROUPING(item) が1の行に、全体の売上180、予算200、達成率90%が入りました。

総計だけを SQL で抽出する試みは、HAVING で名前解決や GROUPING のエラー、外側の WHERE で内部エラーになりました。商品ごとの集計を外側で合計する試みも失敗しました。ケース23〜24は一時ビューでの観測です。永続ビューでも比較を試みましたが、スキーマとメタストアの件数上限により親を作成できませんでした。永続ビューでの再現性と内部エラーの原因は未確認です。

<a id="case-25" name="case-25"></a>

### 25　1対多の子を別の表とさらに結合する

1対多を含む子から、実在する商品ディメンションへクエリ時 JOIN を追加すると `METRIC_VIEW_UNSUPPORTED_USAGE` でした。公式資料でも、参照経路に YAML の1対多結合を含むビューはクエリ時 JOIN の入力にできないと説明しています。

ケース23は子単体の照会で発生した別のエラーです。公式資料にあるクエリ時 JOIN の制限と、ケース23の内部エラーは発生条件が異なります。

<a id="case-26" name="case-26"></a>

### 26　スノーフレークスキーマで商品から分類までたどる

月次ファクトから商品、商品から分類へ2段の結合を定義しました。YAML では商品を p、その内側の分類を c と名付け、フィールドで `p.c.category` を参照しました。一時ビューの子で分類ごとの売上と予算を取り、達成率を求めました。

Tea と Coffee をまとめた Hot は売上180、予算180で100%。Juice の Cold は売上 NULL、予算20で達成率 NULL でした。2段先の分類を使って集計しても、予算だけある分類が残りました。

<a id="case-27" name="case-27"></a>

### 27　リレーションシップを登録するだけで、予算も読めるか

売上側の Metric View から予算側へ、商品IDと月IDを使って MANY TO ONE のリレーションシップを登録しました。公式資料ではベータの機能です。

```sql
ALTER VIEW demo.retail.amount_mv
ADD CONSTRAINT sales_to_budget
MANY TO ONE RELATIONSHIP TO demo.retail.target_mv
USING (item_id, period_id);
```

情報スキーマに売上側の RELATIONSHIP が1件登録され、元の売上は180でした。ただし売上ビューから直接 `MEASURE(target_sum)` と書くと列名を解決できませんでした。関係を登録する操作と、指標を使えるように結合する操作は別です。ケース18の SQL で明示的に結合した論理スターは、登録後も達成率90%を返しました。

## F　フィルター、集計粒度、時系列

<a id="case-28" name="case-28"></a>

### 28　親の決済条件と子の地域条件を組み合わせる

ケース01のデータで、親の filter は決済済みだけ、子の filter は東だけにしました。東の無効な100も、西の決済済み5も入らず、東の売上2と顧客1人が残りました。

親の売上をユニーク顧客数で割る子では、東2、西2.5、全体3.5でした。地域別の顧客数は1人と2人ですが、同じ顧客が両方にいるため全体では2人です。ROLLUP でも全体の売上7を2人で割った結果になりました。

<a id="case-29" name="case-29"></a>

### 29　条件付き集計と HAVING、WHERE を使い分ける

一時ビューの子で、東の売上だけを集計するメジャーと、親の全体売上に対する比率を作ると2/7でした。

```yaml
measures:
  - name: east
    expr: SUM(source.amount) FILTER (WHERE source.region='E')
  - name: part
    expr: MEASURE(east) / MEASURE(source.m0)
```

別の成約率の例で、集計後に `HAVING MEASURE(rate) > 0.5` を指定すると東だけが残りました。MEASURE を SQL の WHERE に置いた試行と、YAML の filter に置いた試行はどちらも失敗しました。

<a id="case-30" name="case-30"></a>

### 30　LOD で顧客ごとに集計してから平均する

LOD は Level of Detail の略で、メジャーごとに集計の細かさを変えられます。顧客を集計単位に追加し、その売上を平均しました。

```yaml
measures:
  - name: avgclient
    expr: SUM(amount)
    partition:
      include: [client]
      outer_aggregate: AVG
```

決済済みの3行は2、1、4です。顧客1の売上は2＋1、顧客2は4。したがって全体は (3＋4) ÷ 2 で3.5です。地域を指定すると東2、西2.5になりました。

<a id="case-31" name="case-31"></a>

### 31　LOD で地域を分母から外すと、顧客の絞り込みはどうなるか

親で地域を集計単位から外した total を作り、一時ビューの子で地域別売上を total で割りました。

```yaml
measures:
  - name: total
    expr: SUM(amount)
    partition:
      exclude: [region]
```

![東に限定したWHEREでは分母7、顧客1のWHEREでは分母3、子のfilterで東に限定すると分母2。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/f27e18055b3f158722b36ae68510890c0f3db433/articles/note/2026/202612/metric-views-composability/images/07-lod.png)

図7　同じ東の売上2でも、どの列をどこで絞るかで構成比が変わりました。

顧客1は東2、西1です。WHERE で顧客1に限ると東2/3、西1/3。顧客1かつ東に限っても東2/3でした。顧客2だけなら西4/4です。子の filter で顧客1に固定しても東2/3、西1/3になりました。地域を分母から外しても、顧客の条件は分母に反映されました。

<a id="case-32" name="case-32"></a>

### 32　前月差と累計を、月の欠損や絞り込みの前後で比べる

1月10、2月30、4月50の時系列を使いました。親で前月の値と累計を定義し、子で当月から前月を引きました。

```yaml
measures:
  - name: prev
    expr: SUM(amt)
    window:
      - order: dt
        range: current
        offset: -1 month
  - name: running
    expr: SUM(amt)
    window:
      - order: dt
        range: cumulative
        semiadditive: last
```

2月の前月差は20、累計は40。4月は3月が欠けているため、前月と前月差は NULL で、累計は90でした。ひとつ前のデータ行にある2月の値を前月としては使いませんでした。

照会の WHERE で2月だけを表示すると、前月10、差20、累計40。子の YAML の filter を2月だけにすると、前月と差は NULL、累計は30でした。

<a id="case-33" name="case-33"></a>

### 33　カレンダーの月を連番の期間に置き換える

期間を連番で管理する例では、前期の売上と前期差を同じ一時 Metric View 内で定義しました。売上を期間IDで集計し、数値の `offset: -1` を指定すると、期間1の130から期間2の50へ、差は−80になりました。

## G　親の定義を変えたときの影響

<a id="case-34" name="case-34"></a>

### 34　既存メジャーの式を変えると、孫の値も変わるか

売上7の親を用意し、子と孫が `source.*` で参照する構成を作りました。親の売上の式に100を加えると、子と孫を作り直さずに107が返りました。子で独自に10を足す式を持つ別のビューも、17から117に変わりました。

<a id="case-35" name="case-35"></a>

### 35　親に列を追加したら、どこまで作り直す必要があるか

同時に親にメジャー extra とフィールド bonus を追加しました。親では extra が1,007、bonus の合計が10でしたが、既存の子と孫で新しい列を選ぶと名前を解決できませんでした。

子を同じ YAML で作り直すと、子は両方の値を取得でき、孫ではまだ extra を取得できませんでした。続けて孫も作り直すと、両方の値を取得できました。公式資料の説明どおり、一括指定で取り込む列はビューの作成時に展開されます。

<a id="case-36" name="case-36"></a>

### 36　親の列を削除すると、残したメジャーも読めなくなるか

永続の親から sales_amt を削除すると、一括指定の子では残した extra だけを照会しても `INCOMPATIBLE_VIEW_SCHEMA_CHANGE` になりました。親を元に戻すと孫で107を再取得できました。

次に一時ビューで、子の列の指定方法だけを変えました。子は両列を一括指定、同じ両列を明示、extra だけを明示の3種類です。それぞれの孫が子の extra だけを参照します。

![親からsales_amtを削除すると一括指定だけが子と孫で失敗。両列を明示した場合もextraのみ明示した場合も1,007。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/f27e18055b3f158722b36ae68510890c0f3db433/articles/note/2026/202612/metric-views-composability/images/08-change.png)

図8　同じ2列を公開していた子でも、一括指定か明示指定かで、残ったメジャーを照会できるかが変わりました。

両列を明示した子でも、削除した sales_amt 自体を選ぶと未解決エラーです。一括指定の子を削除後の親から別名で作ると extra は1,007でした。元の親の定義を戻した後は、既存の子・孫の全組み合わせで1,007を再取得しました。

<a id="case-37" name="case-37"></a>

### 37　CREATE OR REPLACE で循環参照を作ると、元の定義は残るか

A を参照する B を作り、A の source を B に変更する置換を試すと `TABLE_OR_VIEW_NOT_FOUND` になりました。直後に B を照会すると `UC_DEPENDENCY_DOES_NOT_EXIST` となり、その後 A も照会できないことを確認しました。

2組目では置換前に B が9を返すことを確認しました。置換が失敗した直後、SHOW VIEWS に A が出ず、SHOW CREATE TABLE でも A の定義を取得できませんでした。2組とも A を保存しておいた定義から戻すと、B は9を返しました。オブジェクトIDや権限も元に戻ったかは未確認です。

対照として、存在しないテーブルを指定した置換と列名を誤った置換では、失敗後も A は一覧に残り、B は9でした。正常な置換では B は10になりました。循環の試験を行う場合は、依存する利用者がいない隔離環境を使ってください。

<a id="case-38" name="case-38"></a>

### 38　ALTER VIEW で変更と復元を行い、ID・所有者・権限を確認する

ケース37で正常な置換を試したペアを再び使い、今度は ALTER VIEW で親の定義を変更しました。所有者本人への明示的な SELECT 付与を加え、親の式の末尾を「＋1」から「＋2」に変え、再び「＋1」に戻しました。

子の値は9、10、9と変化しました。Unity Catalog の table_id と所有者は同じで、明示的な SELECT も変更・復元の両方で残りました。試験用の付与を外し、元の定義との一致、付与0件、子の値9を確認しました。これは正常な ALTER VIEW の結果で、ケース37の循環置換とは条件が異なります。

## H　パラメーター、メタデータ、BI と権限

<a id="case-39" name="case-39"></a>

### 39　親子のパラメーター名をそろえると値が渡るか

売上合計180に係数を掛ける親を作りました。既定値2なら360、名前付き・位置指定のどちらでも引数3なら540です。

親を参照するだけの一時ビューの子は360でした。子に引数3を渡すと、名前付きでは未知のパラメーター、位置指定では引数の個数が違うというエラーになりました。

子にも同名の係数を定義して「親の結果＋子の係数」を求めると、既定値なら362、子に3を渡すと363です。親は既定の2を使い、子の3だけが加算されていました。

**親の計算にも係数を反映するには、子の source に SQL を書き、親の引数として渡します。** 同じ係数3でも、子で親の結果に掛けると360×3で1,080、親へ渡すと180×3で540でした。

子で掛ける場合は、親を直接参照しました。子の factor を省略すると、親の360に既定値2を掛けて720になります。

```yaml
version: 1.1
source: demo.retail.param_base
parameters:
  - name: factor
    data_type: INT
    default: 2
measures:
  - name: scaled
    expr: MEASURE(source.adjusted) * factor
```

親へ渡す場合は、次のように子の factor を親の呼び出しに使いました。既定値2で360、引数3で540になりました。

```yaml
version: 1.1
source: SELECT MEASURE(adjusted) AS x FROM demo.retail.param_base(factor)
parameters:
  - name: factor
    data_type: INT
    default: 2
measures:
  - name: scaled
    expr: SUM(x)
```

親の引数を3に固定する別の定義では540でした。子のパラメーター名を mult に変え、親を `param_base(mult)` と呼び出す定義では、子に5を渡すと900になりました。

<a id="case-40" name="case-40"></a>

### 40　1対多の親からパラメーター付きの子・孫を作れるか

**子も孫も作成できました。** ただし、売上と予算の総計を取得できるかは、途中の子が商品名を公開しているかによって変わりました。追加した子と孫はすべて一時 Metric View です。

**係数をメジャーに使う**

ケース22の親を parent_two とし、売上を amt、予算を tgt として公開しました。次の子ではフィールドを定義せず、両方のメジャーに同じ係数を掛けます。

```sql
CREATE TEMPORARY VIEW total_only WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: parent_two
measures:
  - name: scaled
    expr: MEASURE(source.amt) * factor
  - name: budget
    expr: MEASURE(source.tgt) * factor
parameters:
  - name: factor
    data_type: INT
    default: 2
$$;
```

```sql
SELECT MEASURE(scaled), MEASURE(budget) FROM total_only;
SELECT MEASURE(scaled), MEASURE(budget) FROM total_only(factor => 3);
SELECT MEASURE(scaled), MEASURE(budget) FROM total_only(5);
```

親の売上は180、予算は200です。既定値2で360と400、名前付き引数3で540と600、位置指定の5で900と1,000が返りました。

**孫で商品名を省けば総計を取得できるか**

今度は親とパラメーター付きのビューの間に、親のメジャーをすべて取り込む子を挟みました。子が商品名も取り込む場合と、メジャーだけを取り込む場合を比べました。係数を指定するのは照会先の孫です。

![係数3で子と孫の5構成を比較。商品名を子に残すと孫で省いても総計は内部エラー。両方で省くと売上540、予算600。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/f27e18055b3f158722b36ae68510890c0f3db433/articles/note/2026/202612/metric-views-composability/images/09-parameters.png)

図9　孫の定義だけを変えても、途中の子に商品名が残っていると総計を取得できませんでした。

子に商品名を残して孫で省いた場合、総計だけを照会すると、ケース23と同じ `LateralColumnAliasReference` を含む `INTERNAL_ERROR` になりました。子と孫の両方で商品名を省き、孫に係数3を渡すと、売上の総計は540、予算の総計は600でした。

商品名を残す場合は、ケース24と同様に ROLLUP で商品別の行と総計を一緒に取得できました。次は子と孫の両方に商品名を残した例です。孫の next_item は total_only の source をケース23の two_all に変え、fields に `expr: source.*` を加えた定義です。

```sql
SELECT item, GROUPING(item), MEASURE(scaled), MEASURE(budget)
FROM next_item(factor => 3)
GROUP BY ROLLUP(item)
ORDER BY item;
```

Tea は450と360、Coffee は90と180、Juice は NULL と60です。GROUPING(item) が1の行に総計540と600が入りました。パラメーターを使わないケース23でも同じエラーを確認しており、パラメーター固有の現象とは判断できません。

**商品名をフィルターに使う**

別の子では商品名を出力せず、親の商品名を `filter: source.item = product` で絞り込みました。文字列パラメーター product の既定値 Tea では売上150、位置指定の Coffee では30、名前付きで指定した Juice では NULL でした。

**物理化したビューを親に使う**

ケース11で物理化した rate_mat を source にして、子で `MEASURE(source.rate) * factor` を定義できました。元の成約率20%に対し、既定値2で40%、引数3で約60%でした。この試験では物理化先が実際に読み取られたかは確認していません。

一方、パラメーターを定義したビュー自体に materialization を設定した試行では、定義が拒否されました。公式のパラメーター資料にも、この組み合わせの制限が記載されています。

<a id="case-41" name="case-41"></a>

### 41　説明、表示名、同義語と自動の列名を確認する

親の地域フィールドにコメントと表示名、成約数のメジャーにコメント・表示名・同義語を付けました。一時ビューの子を DESCRIBE すると、一括指定ではこれらが残りました。明示指定では表示名と同義語が消え、メジャーのコメントだけが残りました。

ワイルドカード自体にコメントを付けると定義が拒否されました。列の説明を変えたい場合、公式資料では EXCEPT でその列を外し、明示的に定義する方法が案内されています。

元表 deals を参照する別の一時ビューでは、名前を省いた `expr: source.region` は region という列として使えました。一時ビューでは DESCRIBE が成功し、SHOW CREATE TABLE は永続ビューを要求するエラーでした。

公式資料がワイルドカードの要件としているのは YAML 1.1 と Databricks Runtime 18.2 以降です。今回の SQL Warehouse では `version: 0.1` と dimensions を使った一時ビューの作成も成功しましたが、値の照会や永続ビューでの互換性は確認していません。

<a id="case-42" name="case-42"></a>

### 42　BI 互換モードで SUM、AVG、SELECT * を試す

公式資料でベータとされている BI 互換モードを、Databricks SQL Connector 4.11.0 の同一セッションで切り替え、ケース07の5段目を照会しました。

```sql
SET metric_view_bi_compatibility_mode = true;
```

```sql
SELECT SUM(rate) FROM demo.retail.rate5;
SELECT AVG(rate) FROM demo.retail.rate5;
```

無効のときは SUM、AVG、SELECT * が `METRIC_VIEW_MISSING_MEASURE_FUNCTION` で失敗しました。有効にすると SUM と AVG はどちらも20%でした。地域別の SUM は東100%、西約11.11%です。

`MEASURE(rate)` は両モードで20%でした。有効時の SELECT * は明細3行を返しましたが、メジャーの値は NULL です。別に試した `MEASURE(*)` は引数エラーで、rate1 を参照する一時ビューに定義した `100 * MEASURE(source.rate)` は20を返しました。

まず、総計を SQL 側で計算します。BI 互換モードで次のように ROLLUP を使うと、東100%、西約11.11%、総計20%が返りました。SUM を AVG や MEASURE に変えても、総計は20%でした。

```sql
SELECT region, GROUPING(region), SUM(rate), SUM(won), SUM(leads)
FROM demo.retail.rate5
GROUP BY ROLLUP(region)
ORDER BY region;
```

今度は地域別の2行だけを SQL Connector で取得し、手元の pandas で集計しました。率の合計は約111.11%、単純平均は約55.56%です。成約数を合計し、商談数の合計で割ると20%になりました。

BI ツールでも、地域別の率を受け取ってから総計を作る場合は計算方法を確認してください。ここで試したのは Databricks SQL と pandas での集計です。個々の BI 製品がどの SQL を発行するか、画面にどの総計を表示するかは未確認です。

<a id="case-43" name="case-43"></a>

### 43　孫だけを共有した利用者も照会できるか

今回の環境では結論を出せませんでした。接続主体は管理者で、元表からひ孫までの所有者でもありました。所有者と SHOW GRANTS を確認し、ひ孫を照会しました。再試験でも、元表を直接集計した成約率と孫の成約率はどちらも20%でした。どちらの照会も所有者本人が実行したため、孫だけを共有された別の利用者が読めるかは判定できません。

公式の管理資料では、元表へのアクセス権はビュー所有者に基づき、元表の行フィルターや列マスクなどは照会者の識別情報に基づいて評価されます。実際の共有前には、カタログ・スキーマ・計算環境の利用条件をそろえ、最終段を読める人と読めない人で、元表への直接アクセスと最終段の結果をそれぞれ確認する必要があります。

## I　参照の深さと照会時間

<a id="case-44" name="case-44"></a>

### 44　前段の計算を5回重ねると、各段は正しく計算されるか

初期値7から始め、毎回、直前のメジャーを3倍して段番号を足しました。1段目から順に22、68、207、625、1,880となり、すべて計算どおりでした。

```yaml
measures:
  - name: m5
    expr: 3 * MEASURE(source.m4) + 5
```

5段目の地域別は東665、西1,394。足すと2,059ですが、全体で問い合わせると1,880です。地域ごとに計算すると、段ごとに足す定数も地域の数だけ加わります。地域の合計を足すべきか、全体で式を計算すべきかは指標の定義によります。

<a id="case-45" name="case-45"></a>

### 45　別々の Metric View を何段まで参照できるか

12段目までケース44の式で進めると4,118,661でした。整数の桁あふれを避けるため、13段目からは直前の値に段番号だけを加えました。

**テーブル直上の基底を含む100個目のビューで、4,123,533を取得できました。** 段数では99段目です。地域別は東1,466,328、西3,060,651でした。次の100段目を作成すると、再試行でも `UC_DEPENDENCY_DEPTH_LIMIT_EXCEEDED` が返りました。直前の99段目は再照会できました。

98段目の上に、値をそのまま返す Metric View と通常の SQL ビューをそれぞれ作ると成功し、99段目の上では両方とも同じエラーになりました。今回の Delta テーブルから始まる Unity Catalog の依存経路で観測した境界です。別のビューを元表の下に挟んだ構成や、別環境での上限は未確認です。

<a id="case-46" name="case-46"></a>

### 46　同じ YAML 内でメジャーを2,000段、フィールドを500段つなぐ

同じ定義内で前のメジャーに1を加える試験では、5、10、25、50、100、200、500、1,000、1,500、2,000段の各点で値が一致しました。2,000段目は初期値7に2,000を加えた2,007です。基底を含めると1つの YAML に2,001メジャーがあります。

一方、フィールドでは3行それぞれに1ずつ足してから合計しました。10段で37、100段で307、500段で1,507でした。どちらも到達した段数までの確認で、限界値は特定していません。2,000段目の値に照会側で1を加えたときのエラーはケース47で取り上げます。

<a id="case-47" name="case-47"></a>

### 47　独立した式を並べる場合と、直前の式を2回参照する場合

初回は、ビューの作成と照会を各1回測りました。後から実行履歴を照合し、次の2件の照会はいずれも結果キャッシュを使っていなかったと確認しました。2,001個のメジャーを直列に参照する定義は作成96.42秒、最後の値の照会27.42秒でした。同じ数の独立した式を並べ、各式で元の合計に対応する番号を足すと、作成2.52秒、最後の値の照会1.72秒でした。どちらの結果も2,007です。

次に、作成済みの2つのビューで最後のメジャーを照会しました。SQL Connector で結果キャッシュを無効にし、実行順を入れ替えながら各5回測りました。10回とも結果は2,007で、Query History でも結果キャッシュは不使用でした。照会時間の中央値は直列で26.507秒、独立した式で1.412秒でした。

```sql
SELECT MEASURE(m2000) FROM demo.retail.chain2000;
```

```sql
SELECT MEASURE(m2000) FROM demo.retail.width2000;
```

直列のビューで、最後の値に1を足すとどうなるでしょうか。

```sql
SELECT MEASURE(m2000) + 1 FROM demo.retail.chain2000;
```

この SQL は、SQL Connector で最初に試したときに `StackOverflowError` となりました。同じ SQL を Statement Execution API で実行したときも、SQL Connector で再試行したときも2,008でした。成功した両方の照会で結果キャッシュは使われていません。別の1,500段の直列参照では、1を足す照会が成功し、1,508を返しました。エラーが起きる条件は特定できませんでした。

なお、API で加算せずに最後のメジャーだけを再照会したときは、直列・独立の両方で結果キャッシュが使われました。これら2件は上の中央値に含めていません。

別の試行で、直前のメジャーを2回参照して足す式を重ねました。初期値7から3段で56、6段で448、9段で3,584でした。この値から式が内部で何回展開されたかまでは判断できません。

<a id="case-48" name="case-48"></a>

### 48　フィールドの明示指定と source.* で照会時間を比べる

同じ3フィールドと1メジャーを持つ2系列を作りました。片方は3フィールドを列名で指定し、もう片方は `source.*` で指定しました。メジャーはどちらも直前の値に段番号を足します。

最初は5段を SQL Connector で各5回、8・10・11段を Statement Execution API で各3回測りました。中央値は明示指定と一括指定の順に、5段で0.373秒と0.489秒、8段で0.91秒と1.62秒、10段で0.95秒と4.09秒、11段で1.00秒と7.23秒でした。

5段は結果キャッシュを無効にし、明示指定は0.349〜0.542秒、一括指定は0.474〜0.639秒でした。11段は明示指定0.94〜1.17秒、一括指定7.19〜8.28秒でした。

どの段数でも式に試行番号を加えました。8・10・11段の API での測定は、結果キャッシュを無効にする設定だったかは不明ですが、後で履歴を照合すると18件すべてが結果キャッシュを使っていませんでした。接続方法と試行回数をそろえるため、4つの段数すべてを同じ SQL Connector のセッションで測り直しました。

各方式を5回ずつ実行し、試行ごとに先に実行する方式を入れ替えました。同じ段数と試行番号の組み合わせでは、結果がすべて一致しました。Query History で40件すべてが `result_from_cache = false` でした。

![再測定した明示指定と一括指定の中央値は、5段0.432秒と0.491秒、8段0.455秒と1.099秒、10段0.513秒と3.802秒、11段0.734秒と6.982秒。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/f27e18055b3f158722b36ae68510890c0f3db433/articles/note/2026/202612/metric-views-composability/images/09-times.png)

図10　同じ SQL Connector で各5回測った結果です。11段では中央値に約6.25秒の差がありました。

再測定では、11段の明示指定は0.457〜0.986秒、一括指定は5.816〜7.235秒でした。5段では明示指定の初回が3.392秒に延び、一括指定より時間がかかった試行もあります。いずれもクライアントで測った時間で、通信や待ち時間を含みます。

各段でメジャーを1つずつ増やす別の12段の試験では、全列を明示すると1.15秒、メジャーだけ一括指定すると12.37秒、フィールドもメジャーも一括指定すると12.87秒でした。結果はどれも85です。

列数を抑えた対照でも、12段でフィールドを一括指定しメジャーを1つに絞ると13.54秒、列を増やさず一括で参照し続けると13.78秒、EXCEPT で前段メジャーを除いて入れ替えると13.48秒でした。フィールドを地域1列に絞って一括指定した11段でも7.21秒です。これらは各1回の観測です。列数を固定しても長い照会時間を観測しました。実行エンジン内部の原因や他の環境での倍率は未確認です。

今回は、ケース47の初回照会2件、ケース48の API での反復測定18件、末尾の単発測定7件を `system.query.history` と照合しました。実行者、実行時間帯、前後の空白を除いた SQL 全文でそれぞれ1件に特定でき、27件すべてが `from_result_cache = false` でした。これは結果キャッシュについての確認です。データの読み取りに使われるキャッシュの影響は切り分けていません。

## 設計時に確認したいこと

成約率の検算には、元表を直接集計した値を使います。物理化したビューの分子と分母を使うと、元表の追記をまだ反映していない値が返る場合がありました。今回の商談データでは、次の SQL で追記後の成約数3、商談数12、成約率25%を確認しました。

```sql
SELECT SUM(wins), SUM(attempts), SUM(wins) / SUM(attempts)
FROM demo.retail.deals;
```

物理化を使う場合は、元表だけを更新した時点で、実際に使う総計と内訳の SQL を試します。指標が2つなら、別々の SQL で取る場合と同じ SELECT に並べる場合も比較します。

複数のファクトを組み合わせるなら、合計とともにキーごとの行数を比較します。長く使うビューでは、どの列を子や孫に公開するかを決め、親の列を削除した後に残した列だけを選ぶ試験も有効です。

## 参考資料

[Databricks「Composability とウィンドウメジャー」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/advanced-techniques#composability)

[Databricks「Metric View の YAML 構文」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/yaml-reference)

[Databricks「Metric View の物理化」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/materialization)

[Databricks「SQL でのクエリ時 JOIN」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/user-joins)

[Databricks「YAML の結合とカーディナリティ」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/joins)

[Databricks「Metric View 間のリレーションシップ」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/relationships)

[Databricks「集計粒度の指定（LOD）」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/level-of-detail)

[Databricks「パラメーター」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/use-parameters)

[Databricks「権限と定義の管理」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/manage)

[Databricks「バージョン別の対応機能」](https://docs.databricks.com/aws/en/uc-semantics/metric-views/feature-availability)

[Databricks「BI 互換モード」](https://docs.databricks.com/aws/en/partners/bi/bi-metric-view)

#Databricks #MetricViews #UnityCatalog #SQL #データモデリング

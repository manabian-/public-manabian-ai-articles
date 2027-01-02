# Databricks SQL の truncate で負数を切り捨てるとどうなるか　round・floor との値と型の違い

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks SQL の `truncate` 関数で負数の端数を取り除いたときの値と戻り値の型を検証します。

[Databricks 公式リファレンス　truncate 関数](https://docs.databricks.com/aws/en/sql/language-manual/functions/truncate)

## この記事の全体像

`DECIMAL(12,4)` の -1234.5678 に `truncate(x, 2)` を使うと -1234.56、`round(x, 2)` と `floor(x * 100) / 100` は -1234.57 でした。一方、-1.2310 なら `round` は -1.23、同じ `floor` 式は -1.24 に分かれます。-1234.5678 に `truncate(x, -2)` を使うと百の位まで残り、-1200 になりました。

![DECIMAL(12,4) の -1234.5678 に truncate(x, 2) を使うと -1234.56、round(x, 2) と floor(x * 100) / 100 は -1234.57 でした。一方、-1.2310 なら round は -1.23、同じ floor 式は -1.24 に分かれます。-1234.5678 に truncate(x, -2) を使うと百の位まで残り、-1200 になりました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/truncate-negative-scale/images/01-overview.png)

## マイナスの端数をどちらに寄せるか

たとえば返金額を負数で記録するとします。小数第3位以下を落としたいとき、正の金額で使っていた `floor(x * 100) / 100` を返金にも使えるでしょうか。

公式仕様では、`truncate` はゼロ方向に端数を取り除きます。第2引数は整数の定数式で、省略時は 0 です。[round](https://docs.databricks.com/aws/en/sql/language-manual/functions/round) の規則は HALF_UP（四捨五入）です。[floor](https://docs.databricks.com/aws/en/sql/language-manual/functions/floor) は桁指定を省略すると、引数を超えない最大の整数を返します。負の値に端数があれば、ゼロから遠ざかります。

## 8行を同じ SQL で比較する

2027年1月2日、AWS のサーバーレス SQL ウェアハウスで実行しました。`SELECT current_version().dbsql_version` は 2026.49 でした。SQL エディタでクエリを実行できる権限（ウェアハウスの CAN USE など）があれば、次の SQL だけで試せます。

`t2`、`t0`、`tm2` は第2引数に 2、0、-2 を指定した結果です。比較用に四捨五入を `r2`、100倍してから整数に切り下げ、100で割る式を `f2` としました。さらに、乗除算をせずに桁を指定した `floor(x, 2)` を `direct2` として比べます。

```sql
WITH inputs AS (
    SELECT CAST(v AS DECIMAL(12,4)) AS x
    FROM VALUES
        (1234.5678), (-1234.5678), (0), (NULL), (-0.0099),
        (-1.2310), (-1.2300), (-1.2350)
    AS sample(v)
), results AS (
    SELECT x,
        truncate(x, 2) AS t2,
        truncate(x, 0) AS t0,
        truncate(x, -2) AS tm2,
        round(x, 2) AS r2,
        floor(x * 100) / 100 AS f2,
        floor(x, 2) AS direct2
    FROM inputs
)
SELECT x, t2, t0, tm2, r2, f2, direct2,
    typeof(x), typeof(t2), typeof(t0),
    typeof(tm2), typeof(r2), typeof(f2), typeof(direct2)
FROM results
ORDER BY x DESC NULLS LAST;
```

## 桁指定を変えた結果

![比較結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/truncate-negative-scale/images/02-table.png)

`tm2` は百の位より下をゼロ方向に切り捨てます。この規則から、絶対値が100未満なら 0 になると分かります。

## 小数第2位まで残す4通りの比較

![比較結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/truncate-negative-scale/images/03-table.png)

-1.2300 はいずれも同じ金額です。-1.2310 に変えると、100倍した値は -123.10 です。これを超えない最大の整数は -124 なので、`f2` と `direct2` が -1.24 になります。ちょうど中間の -1.2350 では `r2` も -1.24 になりました。

## floor の書き方で戻り値の型が変わった

[typeof](https://docs.databricks.com/aws/en/sql/language-manual/functions/typeof) の結果は、NULL の行を含めて8行すべてで同じでした。

![比較結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/truncate-negative-scale/images/04-table.png)

`floor(x, 2)` は `t2`、`r2` と同じ型でした。値は7件とも `f2` と同じで、NULL の行は両方とも NULL です。`decimal(19,6)` は乗除算を含む式全体の型です。

`DECIMAL(p,s)` の p は全体の桁数、s は小数部の桁数です。公式仕様では `truncate` の戻り値の s は `min(入力の s, max(指定桁数, 0))` です。指定が -2 でも型の s は 0 になり、実測と一致しました。p は今回の式で観測した値です。

負数で小数第3位以下にゼロ以外の数字があると、`floor(x * 100) / 100` は返金額の絶対値を増やします。返金額の絶対値を増やさずに小数第2位まで残すなら、今回の入力では `truncate(x, 2)` が適しています。ただし -0.0099 は 0.00 になります。少額の返金も識別したい場合は元の値を残しておきます。

## 適用範囲と参考資料

[Databricks SQL のリリースノート](https://docs.databricks.com/aws/en/sql/release-notes/2026#2026-38-features) では、2026.38 の Preview で紹介され、同版の Current への展開も記載されています。今回は SQL ウェアハウスのみで実行しました。関数リファレンスでは Databricks SQL と [Databricks Runtime 19](https://docs.databricks.com/aws/en/release-notes/runtime/19) 以降が対象です。別のバージョン、浮動小数点型、桁あふれが起きる場合は未検証です。

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/truncate-negative-scale/README.md)

#Databricks #DatabricksSQL #SQL #データエンジニアリング #小数

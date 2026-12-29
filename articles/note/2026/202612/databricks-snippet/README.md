# Databricks Snippet の生成条件を検証してみた（途中報告）｜Free Edition で日本語の指示文から生成を確認

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Genie Agent に日本語で書いた業務ルールは、Unity Ontology の Snippet になるのでしょうか。Databricks Free Edition で試すと、**4つの定義すべてに対応する英語の Snippet** が見つかりました。2026年12月29日時点の途中報告です。

たとえば、架空の業務用語「琥珀注文」を「取引金額が21以上の注文」と定義しました。保存から約45時間半後、検索結果にこんな見出しが現れました。

“Amber orders are transactions with total prices of at least 21.”

「琥珀注文」が「Amber orders」になっています。こちらで登録したのは日本語の名前だけです。本文には `totalPrice >= 21` とあり、21ちょうどの取引を含むところまで一致しました。

## きっかけは、Agent に書いた指示がどこまで届くのかという疑問

Qiita の「GenieOntology触ってみた」に、Agent の指示文に書いた定義が、後日 Snippet として見つかった事例がありました。Free Edition でも同じことが起きるのか、サンプルデータを使って試してみました。

Unity Ontology では、既存の資産や利用履歴から学習した知識を Snippet として保持します。今回、Snippet の本文を手で登録する操作はしていません。出典をたどれるように、Agent の ID と保存時刻を記録しておきました。

## 1つの Agent に、文章と縦線区切りで2件ずつ登録

AWS の Databricks Free Edition で Genie Agent を作成し、データソースに `samples.bakehouse.sales_transactions` を指定しました。取引金額を表す totalPrice を使い、Text Instructions に次の4行をまとめて保存しました。掲載例では用語の末尾に付けた実験用の識別子を TEST01 に置き換えています。

```text
琥珀注文TEST01とは、取引金額（totalPrice）が21以上の注文を指す。
青磁注文TEST01 ｜ 取引金額（totalPrice） ｜ 22以上
若草注文TEST01 ｜ 取引金額（totalPrice） ｜ 29以上
藤色注文TEST01とは、取引金額（totalPrice）が30以上の注文を指す。
```

1行目と4行目は文章です。真ん中の2行は、用語、列、条件を縦線で区切っただけです。4つの金額を少しずつ変えたのは、検索結果からどの行が元になったかを見分けるためです。比較用に「白藍注文TEST01」という語も用意し、こちらは登録せずに検索だけしました。

実験では、保存した Agent を検証用ドメインに登録し、公開した Page の関連アセットにも追加しました。Genie One からの質問も行っています。これらの操作のうち、どれが生成に必要だったかは切り分けていません。

## 4件とも、出典は同じ Genie Agent だった

検索結果の `source.asset_type` は4件とも `genie_space` で、`source.asset_id` は保存時に控えた Agent の ID と一致しました。Snippet の種類はすべて `business_logic` です。識別子を省いて、登録した用語と生成された英語の表現を並べると、こうなります。

![琥珀注文は21以上、青磁注文は22以上、若草注文は29以上、藤色注文は30以上。4件とも英語の本文に同じ条件が残った。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/e6e95f17804769e3f678696c51fb280656fb0f1e/articles/note/2026/202612/databricks-snippet/images/01-terms.png)

*図1　指示文と Snippet の対応。実験用の識別子は省略しています。*

特に興味深かったのは、2行目と3行目です。「青磁注文」「若草注文」は文章にしていません。それでも別々の Snippet になり、「22以上」と「29以上」の違いも保たれていました。一方、未登録の「白藍注文」を用語名で検索した結果は0件でした。

## 「琥珀注文」で探すと、できていても見つからなかった

確認には Unity Ontology の MCP ツール ontology_search を使いました。検索したユーザーは同じで、取得上限は20件です。Page が返った場合も、Snippet の件数とは分けて記録しました。

4件を初めて確認した回に、次の2通りで検索しました。1行目は登録した用語名だけ。2行目は、その用語に列名と金額の条件を含む英文を加えたものです。

```text
琥珀注文TEST01
琥珀注文TEST01 is an order with totalPrice at least 21.
```

1行目では Snippet が0件。2行目では4件が返り、1位が琥珀注文でした。青磁、若草、藤色も同じです。名前だけではいずれも0件でしたが、それぞれの条件を含めると、該当する Snippet が毎回1位になりました。

ここで分かったのは、検索結果が0件でも、別の聞き方で同じ定義が見つかることです。今回、英文を足したときに、列名と金額も一緒に足しています。英語が効いたのか、条件を具体的に書いたことが効いたのかは、まだ分かりません。

## 前夜は0件、翌日の昼に初めて検出

最初の Agent を保存したのは12月27日15時23分です。その日の夜から、同じ170通りの検索を7回繰り返しました。検索結果は1回ごとに集計し、同じ Snippet が別の検索にも出た場合は、その都度1件と数えました。

![12月27日23時20分から28日22時12分までの6回は0件。29日12時51分に延べ82件を初めて検出。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/e6e95f17804769e3f678696c51fb280656fb0f1e/articles/note/2026/202612/databricks-snippet/images/02-search.png)

*図2　各回の検索結果に含まれた Snippet の延べ件数。時刻は日本時間です。*

7回目に返った**延べ82件を Snippet の ID でまとめると、5件**でした。今回の Agent が出典の4件に加え、別の実験で作った Metric View の売上計算式が1件含まれていました。

170検索の内訳は、既存23ケースに41回、追加の Agent とダッシュボードに18回、未登録語に1回、削除済みのビューや指標に110回です。追加のダッシュボード用の語で検索しても、別の資産から作られた Snippet が返りました。検索語と出典を分けて記録した理由です。

前夜も同じ英文を使って検索していました。保存から約45時間半というのは、今回初めて検索で確認できた時点までの長さです。取り込み時刻は確認できていないため、実際に生成された時刻は分かりません。

## 途中経過として言えること、次に確かめたいこと

今回の Free Edition 環境では、4件とも見出しと本文は英語でした。日本語の本文も生成されるのか、常に英語になるのかは、まだ分かりません。

英語の指示文を登録した別の Agent や、Example SQL を登録した Agent、公開ダッシュボードを出典とする Snippet は、今回の検索では見つかりませんでした。大規模な Metric View の比較用資産はテーブル数の上限が近づいたため途中で削除しており、同じ期間で比較できません。

次に確かめたいのは、日本語だけでどこまで探せるかです。「琥珀注文TEST01は totalPrice が21以上の注文」という検索文なら、英語で見つかったものと同じ Snippet が返るでしょうか。出典と Snippet の ID が分かったので、次は同じ4件を目印に比較できます。

## 参考資料

[Databricks 公式ドキュメント「Unity Ontology」](https://docs.databricks.com/aws/en/unity-ontology/)

[Databricks 公式ドキュメント「Unity Ontology MCP tools」](https://docs.databricks.com/aws/en/agents/mcp-tools/unity-ontology)

[Qiita「GenieOntology触ってみた」](https://qiita.com/sekiguchi_KC/items/b31e499da15bfed8ac7e)

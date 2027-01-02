# Amazon Neptune の事例に着想を得て、Databricks Apps と Ontop で設計変更の影響をたどってみた

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Databricks Apps 上で Ontop を使い、Delta テーブルにある製造データを グラフの問い合わせ言語 SPARQL で検索する実装例です。きっかけは、AWS の記事で紹介された、設計変更の影響を一度の問い合わせで調べる事例でした。

[Amazon Neptune re:Invent 2026 recap（AWS Database Blog）](https://aws.amazon.com/jp/blogs/database/amazon-neptune-reinvent-2026-recap/)

[Ontop 公式ガイド](https://ontop-vkg.org/guide/)

## この記事の全体像

Databricks Apps 上の Ontop Explorer で、設計変更 C1 から部品、組立品を経て作業指示をたどりました。W1 へは2経路、W2 へは1経路あります。影響の理由を調べるときは3経路を残し、見直す作業指示を洗い出すときは重複を除いて2件にします。

![C1 から P1 と P2 を経由して W1 に、P2 を経由して W2 に到達する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/b05df42bf6e8c315fabaf510c50b1d550593c0a4/articles/note/2027/202701/ontop-explorer/images/01-overview.png)
同じ組立品 S1 に、部品 P1 と P2 の両方が使われています。

## AWS の事例から何を試したかったか

元記事の DAT447 では、Lockheed Martin が製品ライフサイクル管理（PLM）、基幹業務（ERP）、製造実行（MES）のデータをつなぎ、設計変更通知の影響を SPARQL で調べる事例を紹介しています。

部品の設計を変更するとき、設計担当者は変更対象の部品番号を知っています。現場で知りたいのは、どの作業指示を見直す必要があるかです。部品番号を作業指示の一覧で直接検索できなくても、間にある組立品が分かれば両者を結べます。

そこで、架空のデータでこの関係を作り、Databricks にある行をグラフとして検索できるか試しました。元事例のデータや処理時間は使っていません。今回の範囲は、あらかじめ決めた3種類の関係をたどるところまでです。

## Delta テーブルの1行をグラフとして読む

まず、PLM に相当する plm に「変更と部品」、erp に「部品と組立品」、mes に「組立品と作業指示」を用意しました。チームが異なると同じ部品番号が登場するため、結合条件にはチームも含めます。

```sql
CREATE TABLE impacts USING DELTA AS
SELECT p.team,p.ecn,p.part,b.assembly,m.wo
FROM plm p
JOIN erp b ON b.team=p.team AND b.part=p.part
JOIN mes m ON m.team=b.team AND m.assembly=b.assembly
WHERE p.team='A';
```

この SQL で、チーム A の結合結果を impacts に保存します。内部結合なので、作業指示がまだない組立品は残りません。元のテーブルを更新しても impacts は自動で更新されません。

たとえば、C1、P2、S1、W1 が並ぶ1行から、「C1 が P2 を変更する」「P2 は S1 に使われる」「S1 には W1 が予定されている」と読めます。この一つ一つを、主語、述語、目的語の三つ組で表すのが RDF の基本です。

ここで使った Ontop は、テーブルの列と RDF の対応を定義すると、グラフへの問い合わせを SQL に変換してくれます。対応付けは code/app/graph.obda の impact に書きました。次は読みやすいように改行した抜粋です。

```text
mappingId impact
target :change/{ecn} :changes :part/{part} .
       :part/{part} :usedIn :assembly/{assembly} .
       :assembly/{assembly} :scheduledFor :order/{wo} .
       :order/{wo} :identifier {wo} .
source SELECT ecn, part, assembly, wo
       FROM impacts WHERE team = 'A'
```

source が読み出す列を決め、target が各列の値から三つ組を作る方法を決めます。先頭のコロンは `https://example.org/graph/` の省略形です。たとえば :order/W1 は作業指示を指す識別子（IRI）で、最後の行の {wo} は画面に表示したい文字列 W1 です。

この構成では、結合結果を Delta に保存し、RDF は問い合わせ時に組み立てます。グラフ専用のデータベースへのコピーは作っていません。

## 画面で部品 P2 の前後を確認する

検証用に作ったアプリを Ontop Explorer と名付けました。Databricks Apps で FastAPI を起動し、Python から JPype を介して Java の Ontop 5.5.0 を呼びます。接続先は Databricks SQL ウェアハウスで、Databricks JDBC ドライバー 3.5.0 を使いました。

2027年1月2日、利用者が Chrome でログインした後、ChatGPT が右上の「製造指図までの関係」を選んで「実行」を押しました。画面では作業指示を「製造指図」と表記しています。グラフを描くために、主語、述語、目的語を ?s、?p、?o の3列で返します。

```sparql
PREFIX : <https://example.org/graph/>

SELECT ?s ?p ?o WHERE {
  ?s ?p ?o .
  FILTER (
    ?p = :changes ||
    ?p = :usedIn ||
    ?p = :scheduledFor
  )
}
LIMIT 100
```

![製造指図までの関係を実行したグラフの全体](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/b05df42bf6e8c315fabaf510c50b1d550593c0a4/articles/note/2027/202701/ontop-explorer/images/02-graph.png)
三つの述語に絞ると、C1 と C2 を合わせて11ノード、10関係になりました。

![P2 を選択すると C1 からの線と S1、S2 への線が強調される](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/b05df42bf6e8c315fabaf510c50b1d550593c0a4/articles/note/2027/202701/ontop-explorer/images/03-selected.png)
P2 を選ぶと、直接つながる3本の線を確認できます。

S1 の左側には P1 と P2 があります。この合流が、次の結果表で W1 が2回現れる理由です。

## 影響の理由を残す場合と、作業指示を数える場合

「変更 C1 の影響先」を選び、SELECT 行を次のように書き換えて実行しました。疑問符で始まる名前は変数で、同じ変数を続けて書くと、前の行で見つけた対象を次の行の起点にできます。

```sparql
PREFIX : <https://example.org/graph/>

SELECT ?part ?assembly ?order WHERE {
  <https://example.org/graph/change/C1>
    :changes ?part .
  ?part :usedIn ?assembly .
  ?assembly :scheduledFor ?w .
  ?w :identifier ?order .
}
```

![部品、組立品、作業指示を含む3行の実行結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/b05df42bf6e8c315fabaf510c50b1d550593c0a4/articles/note/2027/202701/ontop-explorer/images/04-paths.png)
W1 に至る2行は、部品の列を見ると区別できます。

作業指示ごとに一度だけ確認を依頼するなら、SELECT 行を元に戻します。WHERE の条件は同じです。

```sparql
SELECT DISTINCT ?order WHERE {
```

![変更 C1 の影響先の結果表に W1 と W2 が各1行表示された](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/b05df42bf6e8c315fabaf510c50b1d550593c0a4/articles/note/2027/202701/ontop-explorer/images/05-orders.png)
DISTINCT は選択した列の組み合わせで重複を除くため、作業指示だけを選ぶと2行になります。

起点を C2 に変えると W3 だけが返り、存在しない C999 では0件でした。ただし、途中の対応が未登録でも内部結合で行が消えます。結果が0件でも、影響がないとは判断できません。

## Ontop が生成した SQL を読む

C1 の作業指示だけを返したときに「生成 SQL」で取得した内容です。読みやすいように改行を入れました。

```sql
SELECT DISTINCT `v3`.`wo` AS `wo1m8`
FROM `impacts` `v1`, `impacts` `v2`, `impacts` `v3`
WHERE (`v3`.`wo` IS NOT NULL
  AND `v1`.`part` = `v2`.`part`
  AND `v2`.`assembly` = `v3`.`assembly`
  AND ('A' = `v1`.`team`
  AND 'C1' = `v1`.`ecn`)
  AND 'A' = `v2`.`team`
  AND 'A' = `v3`.`team`)
LIMIT 100
```

impacts はすでに結合済みなのに、FROM には同じテーブルが3回出てきます。v1 で C1 の部品を見つけ、v2 でその部品が使われる組立品を調べ、v3 で組立品に対応する作業指示を取り出しています。末尾の LIMIT 100 は、件数指定がないときにアプリが補った上限です。

ここで分かるのは、各関係を別々の行から拾えることです。今回のデータなら impacts を C1 で絞って作業指示を重複排除するだけでも同じ答えになります。

### 結合済みのテーブルに1行だけ足すとどうなるか

追加で、ローカルの DuckDB 2.0.1 に同じ合成データを作りました。Delta の指定を除き、生成 SQL の識別子を囲むバッククォートを二重引用符に変えて実行すると、C1 は W1、W2 でした。ここに次の1行を足しました。

```sql
INSERT INTO impacts VALUES ('A', 'C3', 'P1', 'S4', 'W4');
```

C1 の行は増えていません。それでも生成 SQL では W4 が加わりました。C1 から到達した P1 に、C3 の行にある S4 がつながるからです。単純に `WHERE ecn = 'C1'` で絞った場合は W1、W2 のままでした。これは手作業で結合済みのテーブルに行を足した実験です。Databricks 上のデータは変更していません。

今度は元の3テーブルに C3 と P1、P1 と S4、S4 と W4 の対応をそれぞれ追加し、impacts を作り直しました。すると C1 と P1 の行にも S4 と W4 が結び付き、どちらの SQL でも W1、W2、W4 が返りました。二つの SQL で差が出たのは、結合済みのテーブルに C3 の行だけを足し、C1 の行には新しい関係が反映されていなかったときです。

この比較は公開コードの code/verify.py で再現できます。

### 部品番号の範囲を決める

今回の識別子はチーム A だけで使う前提です。実データで工場や改訂版によって部品の意味が変わる場合は、工場や改訂版を元テーブルの結合条件と RDF の識別子の両方に含めます。どちらか一方でも抜けると、別の工場や版の関係までつながるおそれがあります。

### 結果を取得する前に SQL を確認する

「製造指図までの関係」に戻り、「SQL のみ取得」を押しました。こちらは3種類の関係をまとめて取得するクエリなので、上に掲載した C1 用の SQL とは内容が異なります。

![SQL のみ取得で生成 SQL タブに表示された長い SQL の冒頭](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/b05df42bf6e8c315fabaf510c50b1d550593c0a4/articles/note/2027/202701/ontop-explorer/images/06-sql.png)
通常実行後に「SQL をコピー」を押して同じ Chrome に貼り戻すと、「SQL のみ取得」で表示した5,676文字と全文が一致しました。

アプリは Ontop の getExecutableQuery で実行計画を取得し、そこから SQL を抜き出します。「SQL のみ取得」では、その時点で応答を返します。「実行」では続いて Ontop の execute に SPARQL のクエリを渡します。

C1 用の SQL では列名が `wo1m8`、SPARQL の変数名は `?order` です。SQL の列名をそのまま SPARQL の変数名として扱うことはできません。

SQL のみでも、接続やメタデータの取得でウェアハウスにアクセスする可能性があります。対象 SELECT の未実行はアプリの処理と画面表示で確認した範囲です。クエリ履歴との突き合わせはできていません。

## もう一つの例で、判定と検索の役割を分ける

元記事の DAT449 には、宿泊費が500ドルを超えたらディレクターの承認が必要になる例も登場します。この条件をもとに、金額や承認者を変えた合成データを用意しました。

![経費の判定と理由を検索し、5件の判定結果と理由を表示した画面](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/b05df42bf6e8c315fabaf510c50b1d550593c0a4/articles/note/2027/202701/ontop-explorer/images/07-expenses.png)
「経費の判定と理由」では、申請番号と申請者に加えて、判定と理由を取得できます。

たとえば E105 は500ドルちょうどで CLEAR、E107 は500.01ドルで承認者が未入力のため HOLD です。金額が未入力の E108 は REVIEW としました。金額はサンプルの入力 SQL にあり、画面に出ているのは判定結果と理由です。

この判定は Delta テーブル decisions を作るときに SQL の CASE 式で計算しました。Ontop は保存済みの判定を検索します。たとえば上限額だけを変えるなら、policies の threshold を更新し、decisions を再作成します。

### 規程で承認者の役職が未設定だったら

ここで、申請の承認者（signer）が未入力の場合と、規程側で必要な役職（required_role）が未設定の場合を分けて考えます。上限を超えた申請では、前者は「必要な承認がまだない」、後者は「誰の承認が必要かを判断できない」という違いがあります。

初版の SQL では、620ドルを申請した E104 に対して、規程の役職だけを NULL にすると、判定が CLEAR なのに理由は director required になりました。Databricks SQL でもこの不整合を再現できました。

原因は、SQL で値と NULL を比較したときの動きです。`'manager' <> NULL` も `'manager' = NULL` も真になりません。判定用の CASE は HOLD の条件を通らずに CLEAR を返し、理由用の CASE は承認済みの条件を通らずに director required を返していました。

そこで、両方の CASE の先頭に同じチェックを入れました。次は判定用の抜粋です。

```sql
CASE
    WHEN p.threshold IS NULL
      OR NULLIF(TRIM(p.required_role), '') IS NULL
      OR amount IS NULL OR amount < 0 THEN 'REVIEW'
    WHEN amount > threshold AND COALESCE(signer,'') <> required_role THEN 'HOLD'
    ELSE 'CLEAR'
END AS decision
```

理由用の CASE では先頭の条件に該当すると missing or invalid input を返します。TRIM と NULLIF を使い、空文字や半角スペースだけの値も未設定として扱いました。このサンプルでは規程の有効性を金額より先に確認するため、500ドルちょうどの E105 も役職が未設定なら REVIEW です。

### Databricks SQL で新旧の判定を比較する

規程の Delta テーブルはそのままにして、クエリ内でだけ required_role を NULL に置き換えました。上のスクリーンショットは通常の規程での表示です。次の比較表は、役職が未設定の規程を使った SQL の実行結果から作成しました。

![規程の required_role が NULL の場合、旧式では4件が CLEAR、新式では5件とも REVIEW](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/04997dc2a1ee151ec7abf29038138551fe3dc98b/articles/note/2027/202701/ontop-explorer/images/08-table.png)
同じ5件の申請を使い、役職が NULL のときの判定と理由を比較しました。

空文字と半角スペース3個の場合も、修正後はそれぞれ5件すべてが REVIEW になりました。一方、通常の規程では、申請の承認者だけが未入力の E107 は引き続き HOLD です。4条件で新旧の判定と理由を計40行、申請ごとの期待値と照合しました。

最後に、通常の規程で Ontop Explorer が参照する decisions を再計算しました。Delta のバージョン 0 と 1 を双方向に EXCEPT ALL で比較すると、全列で重複を含めても差分は両方向とも0件でした。入力の expenses と policies はいずれもバージョン 0 のままです。

decisions に保存されるのは計算済みの行です。次に規程を変更したときも修正版の SQL で再計算してください。公開コードには、データを変更せずに NULL 条件を試せる code/check-null-role.sql と、チーム A 専用の結果テーブルを全件更新する code/refresh-decisions.sql を分けて置きました。後者は decisions 全体を上書きするため、他チームの行や独自データがある環境では実行しないでください。

## 自分の環境で試すときの注意点

公開コードの code/setup.sql で合成データを作り、code/app の設定に SQL ウェアハウスを関連付けます。配備手順と依存ライブラリの取得方法は code/README.md にまとめました。アプリとウェアハウスの利用には料金が発生する場合があります。

[Ontop Explorer のソースと配備手順（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/tree/main/articles/note/2027/202701/ontop-explorer/code)

このアプリは共通のサービスプリンシパルで読み取ります。ログインした人ごとのデータ権限は引き継ぎません。配備用の設定で SELECT を付与したのは、チーム A の結果だけを保存した2テーブルです。グループ経由の権限などを含む実効権限の全体は未確認です。実データを使う前に、アプリを利用できる全員に同じ行を見せてよいか確認してください。

[Databricks Apps の認証と承認（Microsoft Learn）](https://learn.microsoft.com/ja-jp/azure/databricks/dev-tools/databricks-apps/auth)

画面から受け付けるのは最大6個のつながったトリプルパターンを含む SELECT の一部で、結果は最大100行です。100行返ったときは、続きがないか条件を絞って確認してください。全トリプルを表示すると、今回の38関係でもラベルが一部重なりました。まず関係を絞り、個々の値は結果表で確認するのが確実です。

今回、W1 の担当者に理由を説明するには、作業指示の一覧から消えた P1 と P2 の情報が必要でした。影響先の一覧と、そこに至った経路の両方を、同じ WHERE 句で取り出せるのが便利な点です。

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/ontop-explorer/README.md)

#Databricks #Ontop #SPARQL #ナレッジグラフ #DeltaLake

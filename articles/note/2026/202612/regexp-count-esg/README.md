# Nonrenewable も数えていませんか？ Databricks SQL の regexp_count で ESG 関連語を集計する

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。実機での SQL 実行と結果の照合も生成AIが担当しました。

## この記事の全体像

「再生可能」を調べているのに、「再生不可能」にあたる Nonrenewable まで集計に入ってしまいました。8件の合成文書で renewable を大文字小文字を区別せずに探すと、部分一致で4回、単語境界を指定すると3回でした。その3回が載っていたのは2文書です。ただし、ハイフンの入った non-renewable は単語境界だけでは除けませんでした。

![renewable は部分一致で4回、単語境界を指定すると2文書で計3回です。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/regexp-count-esg/images/01-overview.png)

renewable は部分一致で4回、単語境界を指定すると2文書で計3回です。

## どういうときに1回と数えるか

ニュースを読んで、環境・社会・ガバナンス（ESG）に関連する語が何回登場したかを集計します。気になるのは、大文字と小文字の違いを吸収しつつ、似たつづりの別の語を除けるかです。

着想は2026年12月29日の Databricks Community の ESG 分析事例です。キーワードの抽出には生成 AI や Solution Accelerator を使わず、SQL の正規表現だけで数えます。

公式仕様では、`regexp_count` は Databricks SQL と Databricks Runtime 11.3 LTS 以上で利用でき、一致回数を整数で返します。実機検証は2026年12月30日（日本時間）、AWS 版 Databricks の Serverless Notebook Job で行いました。Spark は 4.2.0 で、Runtime の表示は 19.19.x で始まりました。さらに Serverless SQL Warehouse で、一時ビューの入力を同じ8件の CTE に変えて合計と境界例を照合しました。11.3 LTS 自体での動作は未確認です。

## 8文書から誤って数えた1回を見つける

次の SQL は一時ビューを作れる専用セッションで、上から1文ずつ実行します。id が文書を識別し、1行に1文書が入ります。空文字列と SQL の NULL も分けました。

```sql
CREATE TEMP VIEW codex_validation_regexp_esg_input (id, txt) AS
VALUES
    (1, 'CO2 emissions decreased. CO2 targets improved.'),
    (2, 'Renewable energy and renewable sources.'),
    (3, 'Governance and governance risks.'),
    (4, 'CO2 renewable governance'),
    (5, 'Nonrenewable resources'),
    (6, ''),
    (7, CAST(NULL AS STRING)),
    (8, 'CO20 indicator');
```

まず部分一致と、単語の左右に境界を求めるパターンを並べます。`(?i)` は大文字小文字の違いを無視する指定です。`\b` は単語境界です。

```sql
SELECT
    id,
    regexp_count(txt, 'renewable') AS exact_case_part,
    regexp_count(txt, '(?i)renewable') AS part,
    regexp_count(txt, r'(?i)\brenewable\b') AS ren,
    regexp_count(txt, r'(?i)\bCO2\b') AS carbon,
    regexp_count(txt, r'(?i)\bgovernance\b') AS gov
FROM codex_validation_regexp_esg_input
ORDER BY id;
```

renewable に注目して、いずれかの条件で1回以上一致した行を抜き出しました。

![id / 部分一致、大小区別 / 部分一致、大小無視 / 単語境界あり、大小無視。2 / 1 / 2 / 2。4 / 1 / 1 / 1。5 / 1 / 1 / 0。合計（全8行） / 3 / 4 / 3](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/regexp-count-esg/images/02-table.png)

左端と右端の集計はどちらも3です。ところが左端では ID 2 の先頭の Renewable を取りこぼし、ID 5 の Nonrenewable を拾っていました。合計だけをテストすると、この入れ替わりを見落とします。

ID 8 の CO20 は、2 と 0 の間に単語境界がないので CO2 に一致しませんでした。ID 6 の空文字列は今回の3語すべてが0回です。ID 7 は本文が欠けているため NULL でした。

## 3回出た語は3文書に登場したのか

文書ごとの一致回数を足すには SUM を、1回以上登場する行を数えるには COUNT_IF を使います。

```sql
WITH hits AS (
    SELECT
        id,
        regexp_count(txt, 'renewable') AS exact_case_part,
        regexp_count(txt, '(?i)renewable') AS part,
        regexp_count(txt, r'(?i)\brenewable\b') AS ren,
        regexp_count(txt, r'(?i)\bCO2\b') AS carbon,
        regexp_count(txt, r'(?i)\bgovernance\b') AS gov
    FROM codex_validation_regexp_esg_input
)
SELECT
    count(*) AS n,
    count(ren) AS valid,
    sum(exact_case_part) AS case_part,
    sum(part) AS part_hits,
    sum(ren) AS ren_hits,
    count_if(ren > 0) AS ren_docs,
    sum(carbon) AS carbon_hits,
    count_if(carbon > 0) AS carbon_docs,
    sum(gov) AS gov_hits,
    count_if(gov > 0) AS gov_docs
FROM hits;
```

![語 / 期待する回数／文書数 / 実測の回数／文書数 / 該当 ID。CO2 / 3回／2文書 / 3回／2文書 / 1、4。renewable / 3回／2文書 / 3回／2文書 / 2、4。governance / 3回／2文書 / 3回／2文書 / 3、4](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/regexp-count-esg/images/03-table.png)

CO2 は ID 1 だけで2回、ID 4 に1回あります。ID 4 はほかの2語にも該当するので、3語の文書数を単純に足しても、どれかに該当した文書数にはなりません。

全8行のうち、`count(ren)` は7です。SQL Warehouse で再集計すると、全8件のうち、本文が NULL でないものは空文字列の ID 6 を含めて7件、さらに空文字列を除いたものは6件でした。したがって、renewable の該当文書は受け付け件数を母数にすると8件中2件、非 NULL なら7件中2件、空文字列も除けば6件中2件です。

1文書が段落ごとに複数行に分かれているなら、先に文書ごとにまとめる必要があります。

## ハイフンと下線で区切り方が変わる

次の独立した式で、パターンを少しずつ変えました。

```sql
SELECT
    regexp_count('RENEWABLE-energy', r'(?i)\brenewable\b') AS hyphen,
    regexp_count('renewable_energy', r'(?i)\brenewable\b') AS underscore,
    regexp_count('再生可能エネルギーと再生可能電力', '再生可能') AS japanese,
    regexp_count('renewablerenewable', 'renewable') AS adjacent,
    regexp_count('renewablerenewable', r'\brenewable\b') AS adjacent_word,
    regexp_count('ababa', 'aba') AS overlap,
    regexp_count('ababa', '(?=aba)') AS starts,
    regexp_count('renewable', '\brenewable\b') AS nonraw,
    regexp_count('renewable', CAST(NULL AS STRING)) AS null_pattern;
```

![入力と条件 / 実測。RENEWABLE-energy の単語一致 / 1。renewable_energy の単語一致 / 0。再生可能を和文から部分一致で検索 / 2。renewablerenewable の部分一致／単語一致 / 2／0。ababa に対する aba／先読み / 1／2。通常リテラルで単語境界を指定したつもりの式 / 0。パターンが SQL NULL / NULL](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/regexp-count-esg/images/04-table.png)

下線は単語の一部として扱われ、ハイフンでは境界ができました。和文の2回は「再生可能」という文字列の出現数です。日本語を単語に分割する処理はしていません。

ababa の aba は1文字目と3文字目から始まります。通常の一致は1回でした。先読みの `(?=aba)` で開始位置を調べた場合は2回です。

特に注意したいのが SQL の文字列です。標準の文字列リテラルで `'\brenewable\b'` と書くと、SQL が `\b` をバックスペースに変換します。`r'\brenewable\b'` と書けば、バックスラッシュを正規表現に渡せます。Notebook で Python の文字列から SQL を渡す場合は、外側にも `spark.sql(r"""...""")` のように raw 指定を使いました。

## non-renewable まで除けるか

英語で「再生不可能」を表す語は、Nonrenewable と続けて書くとは限りません。ハイフンで分けた表記を SQL Warehouse で試しました。以下は元の8文書とは別の追加例です。

```sql
SELECT
    regexp_count('non-renewable resources', r'(?i)\brenewable\b') AS boundary_only,
    regexp_count('non-renewable resources', r'(?i)(?<!non-)\brenewable\b') AS exclude_non,
    regexp_count('non renewable', r'(?i)(?<!non-)\brenewable\b') AS space_gap,
    regexp_count('renewables', r'(?i)\brenewable\b') AS plural,
    regexp_count('CO₂', r'(?i)\bCO2\b') AS subscript,
    regexp_count('CO2排出量', r'(?i)\bCO2\b') AS kanji,
    regexp_count('CO2排出量', r'(?i)(?<![A-Za-z0-9])CO2(?![A-Za-z0-9])') AS ascii_hits;
```

単語境界だけだと non-renewable の renewable は1回でした。ハイフンの後ろが単語の始まりになるためです。直前に non- がある場合を除外する `(?<!non-)` を加えると0回になりました。この除外を入れても、空白で区切った non renewable は1回です。

複数形の renewables と下付き数字の CO₂ は、今回の単語境界付きパターンではどちらも0回でした。意味が近くても自動的にはまとめられません。CO2排出量 も単語境界では0回ですが、隣り合う文字が英数字かどうかだけを見ると1回です。

## CO2削減のように日本語が続く場合

「前後に英数字がなければ数える」という要件なら、単語境界と同じでしょうか。追加で AWS の Serverless SQL Warehouse に同じ8文書を渡し、先ほどの合計と境界例の一致を確認してから、次の4例を比べました。

```sql
SELECT
    sample,
    regexp_count(sample, r'(?i)\bCO2\b') AS word_hits,
    regexp_count(sample, r'(?i)(?<![A-Za-z0-9])CO2(?![A-Za-z0-9])') AS ascii_hits
FROM VALUES
    ('CO20'), ('CO2削減'), ('CO2_report'), ('CO2-CO2')
AS docs(sample)
ORDER BY sample;
```

![入力 / 単語境界 / 前後の ASCII 英数字を禁止。CO20 / 0 / 0。CO2-CO2 / 2 / 2。CO2_report / 0 / 1。CO2削減 / 0 / 1](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/regexp-count-esg/images/05-table.png)

この環境では、CO2 の後ろが下線や漢字だと単語境界のパターンでは拾えませんでした。右の列は、直前と直後を別々に調べ、英字 A～Z、a～z と数字 0～9 が隣接するときだけ除外した結果です。日本語の見出しに出てくる CO2削減 を拾いたいならこちらが候補です。下線のついた識別子も含まれるので、対象にするかを先に決めます。

## 不正なパターンを切り分ける

集計を終えたら、このセッションで作った一時ビューを削除します。

```sql
DROP VIEW codex_validation_regexp_esg_input;
```

以下の失敗例は単独で実行してください。

```sql
SELECT regexp_count('CO2', '(');
```

閉じていない括弧に対し、`INVALID_PARAMETER_VALUE.PATTERN`（SQLSTATE 22023）が返りました。エラー文には内部の関数名として regexp_extract_all が現れました。一致する文書がなくて0回になる場合と、パターンが無効で集計できない場合を分けて記録します。

## 集計を運用に載せる前に

辞書に語を追加するとき、拾う例と除外する例を対にして残すと確認しやすくなります。今回なら Renewable と Nonrenewable、CO2 と CO20 です。各文書の ID と回数を確認してから集計すると、合計値が変わらない誤りも見つけられます。

頻度から分かるのは、指定したパターンがどこで何回一致したかです。排出量の増減、取り組みの成否、文章の肯定・否定、企業の ESG 評価は判断できません。

## 参考資料

[Databricks Community の Solution Accelerator Series | Analyze ESG Performance](https://community.databricks.com/t5/community-articles/solution-accelerator-series-analyze-esg-performance/td-p/182035)

[regexp_count](https://docs.databricks.com/aws/en/sql/language-manual/functions/regexp_count)

[STRING type](https://docs.databricks.com/aws/en/sql/language-manual/data-types/string-type)

[Regular expressions](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-regexp-pattern)

#Databricks #SQL #正規表現 #テキスト分析 #ESG

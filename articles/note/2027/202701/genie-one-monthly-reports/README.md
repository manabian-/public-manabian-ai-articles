# Databricks Genie Oneで月報4形式とPDFを一括生成できるか。JSONの書式指定3方式も計15回検証

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Databricks Genie One の月報生成と Skills による出力形式の指定についての検証記事です。

[Databricks 公式ドキュメント「Genie One の Skills」](https://docs.databricks.com/aws/en/genie-one/skills)

## この記事の全体像

HTML、Word、Excel、PowerPointの月報と各PDFを一度に頼むと、Genie Oneが作成できたと回答したのは8点中5点でした。一方、明細を照合してから外部のPythonコードで帳票を作ると、原本とPDFの全8点を取得できました。

月報のどこまでをGenie Oneに任せるかを考えるため、明細をJSONに整える作業も15回試しました。

![一括依頼は作成報告が5点、JSONは囲みを外して13件が適合、外部生成は8点を確認](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/6368e2a766a27ffc89183f7cb4e77e3052851fcd/articles/note/2027/202701/genie-one-monthly-reports/images/01-overview.png)

一括依頼と外部生成では入力データも確認方法も異なるため、5点と8点の差だけで優劣は判断できません。

## 一括依頼ではOfficeのPDF 3点が未完了との回答

AWS版の1ワークスペースで、Genie One APIを使いました。入力は架空の2026年4月の売上です。東京12万円、大阪8万5千円、札幌マイナス5千円、福岡0円の4行で、合計は20万円です。

一括依頼は1回です。約18分後に、原本4点とHTMLのPDFを作成し、Word、Excel、PowerPointはLibreOfficeで原本を読み込めずPDFに変換できなかったとの回答がありました。Excelの合計式も、指定したB2ではなくB4に置いたとの説明でした。

この5点は回答上の件数です。一括依頼のファイルは取得しておらず、チャット画面でダウンロードできるかも未確認です。

## 個別に取得したPDFで日本語が四角に変わった

一括依頼とは別に、形式ごとに「依頼文だけ」「Skillを指定」「Skillと生成コードを用意」の3通りを各1回、計12回試しました。コードを用意した場合も、Wordは原本の変換に失敗してPDFを別に作り、ExcelはPDFを作れなかったとの回答でした。

依頼文だけで試したWord用とExcel用のPDFについては、追加でファイルを文字列（Base64）にして返すよう頼みました。復元した2点のハッシュ値は、先の回答にあった値と一致しました。回答によると、どちらも原本とは別に、同じデータから生成したPDFです。実際に開くと、数字は読めても日本語の部門名が黒い四角になっていました。

![金額の数字の横で日本語が黒い四角になった2種類のPDF](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/6368e2a766a27ffc89183f7cb4e77e3052851fcd/articles/note/2027/202701/genie-one-monthly-reports/images/02-pdf.png)

個別依頼で取得したWord用（左）とExcel用（右）のPDFの一部。

## 明細の値が合ってもJSONのキーが変わる

次に、Genie OneにはCSVをJSONに変換する作業だけを依頼しました。Skillsは、繰り返し使う手順を登録しておける機能です。今回は、月と明細のキー名、空欄はnullとする規則、版を示す文字列「J19」をSkillに書きました。

依頼文でキーと型を直接指定する方法、書式の指定をSkillに任せる方法、両方を併用する方法を比べました。各方式で通常の4行を3回、大阪の金額を空欄にした4行と、翌月の9行を各1回、毎回新しい会話で試しました。

次は併用したときの依頼文です。この後にCSVを添えました。

~~~
/monthly-data-test
Skillに記載されたversionを必ず含め、month,itemsと合わせて3キーのみ返す。itemsはid（番号の整数）、department（部門）、yen（整数、空欄はnull）。入力順と負数、0、同名部門を維持。
JSONオブジェクトだけを直接返す。Markdownや説明なし。検索、SQL、コード実行、ファイル作成は禁止。
~~~

15件すべてがMarkdownのコードブロックで囲まれていました。そのままJSONとして読み込めたのは0件です。外側の囲みを取り除き、キー、型、行順、全行の値を確認しました。直接指定ではmonthとitemsの2キー、Skillを指定した2方式ではversionを加えた3キーと版の値を求めました。表は、囲みを外した後に各方式の条件をすべて満たした件数です。

![表 3　書式の指定、通常4行、空欄あり、翌月9行、適合数](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/6368e2a766a27ffc89183f7cb4e77e3052851fcd/articles/note/2027/202701/genie-one-monthly-reports/images/03-table.png)

囲みを外して条件に合ったのは13件です。残り2件はどちらも書式をSkillに任せた通常4行の試行で、itemsがrowsに変わり、versionもありませんでした。うち1件はmonthもtarget_monthに変わっていました。別名を読み替えると15件とも明細は一致しましたが、itemsを読みに行くプログラムはrowsから明細を取り出せません。

各方式は5回ずつで、求めたキーの数も違います。直接指定でもSkillが自動適用された可能性があり、併用の効果までは判断できません。

## 翌月の9行から原本4点と各PDFを作る

併用方式で得た5月の応答を、別に保存した正解データと照合しました。東京が2行あり、売上には0円と負数も含まれます。5月の合計20万円は、未入力が1件あるため暫定値です。

外部のPythonコードで原本を作り、HTMLはChromium、Officeの3形式はLibreOfficeでPDFに変換しました。日本語フォントにはNoto Sans CJK JPを使いました。

![PowerPointの明細が8行と1行に分かれた様子](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/6368e2a766a27ffc89183f7cb4e77e3052851fcd/articles/note/2027/202701/genie-one-monthly-reports/images/04-pages.png)

PowerPointから変換したPDFの2、3ページ目。9行目は次のページに送っています。

HTMLとWordのPDFは各1ページ、Excelは3ページ、PowerPointは4ページでした。原本4点の明細とPDFの延べ36行を照合し、ZIPに8点が入っていることを確認しました。Microsoft Office本体での表示は確認していません。

## 合計20万円のまま東京と大阪の金額を入れ替える

4月のデータで東京を8万5千円、大阪を12万円に入れ替え、4形式からPDFを作り直しました。合計も、紙面に登場する金額の一覧も変わりません。従来のPDF検査では部門と金額の対応を確認していなかったため、誤った4点をすべて通しました。

そこで、PDF上の文字の位置を使い、同じ行の番号、部門、金額をひと組にして正解データと照合しました。今度は4点すべてで入れ替わりを検出できました。ただし、この検査は今回のレイアウト専用で、文字の重なりなどは表示を見て確認する必要があります。

## 定型月報では確定したCSVから原本を作る

今回のように確定済みのCSVがあれば、そのまま固定の生成コードに渡す方法を選びます。毎月同じセルに合計式を置き、同じ行数で改ページする規則をコードで管理でき、JSONへの転記も省けます。

対話で明細を整理する必要がある場合は、共通の規則をSkillに置き、依頼文にもキーと型を書きます。出力を元の集計結果と照合できないときは帳票化を止めます。配布前には、原本から変換したPDFで部門と金額の対応を確かめ、全ページを開いて日本語と改ページを確認します。

## 参考資料

[Databricks 公式ドキュメント「Genie One の Skills」](https://docs.databricks.com/aws/en/genie-one/skills)

[Databricks 公式ドキュメント「Genie One API」](https://docs.databricks.com/aws/en/genie-one/api)

[Databricks 公式ドキュメント「Genie One のコード実行」](https://docs.databricks.com/aws/en/genie-one/code-execution)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/genie-one-monthly-reports/README.md)

#Databricks #GenieOne #生成AI #Python #業務効率化

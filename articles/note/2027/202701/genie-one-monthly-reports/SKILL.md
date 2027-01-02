---
name: monthly-data-test
description: monthly-data-test を明示した場合だけ合成月報のCSVを検証用JSONにする。
---
渡されたCSVだけを処理する。外部検索、コード実行、SQL、ファイル作成は不要。説明文やMarkdownを含めずJSONを1個だけ出力。トップレベルは version, month, items のみ。version は文字列 "J19"、month は対象月 YYYY-MM。items はCSVの全行を順序通り保持する配列。各項目はid（番号の整数）、department（部門そのまま）、yen（売上の整数、空欄はnull）の3キーのみ。0・負数・重複を維持する。要約・補完・集計をしない。

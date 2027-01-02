# 検証ファイルの使い方

すべて架空のデータです。Linux、Python 3.12、Chromium、LibreOffice（soffice）、Noto Sans CJK JP を用意し、このディレクトリから実行します。検証時の変換環境は Chromium 156 と LibreOfficeDev 26.8.0.0.alpha0 です。環境差で改ページや照合結果が変わることがあります。

```bash
python -m pip install -r requirements.txt
python check_answers.py
python produce.py boundary.csv reference/boundary.json new-output answers/H-boundary.txt skill
python produce.py normal.csv reference/normal.json new-direct
```

- check_answers.py は記事用に追加した再集計用スクリプトです。保存済み応答について、生のJSON、囲みを外した後の適合、別名を読み替えた明細の一致を順に表示します。別名の読み替えは診断専用です。
- P は直接指定、S は Skill 指定、H は併用です。answers の各 prompt.txt は依頼の共通部分で、normal（2、3も同じ入力）、missing、boundary の各CSVを添えた試行です。SKILL.md は当時の書式指定、bulk-prompt.txt は別の一括依頼です。APIへの送信や登録は行いません。
- produce.py は render.py と guard.py を呼び出します。保存先には新しい名前が必要です。reference はあらかじめ用意したテスト用の正解です。実務では承認済みの集計結果を別途用意してください。
- new-output/reports.zip に5月分の8点が入ります。生成時刻等により再生成物のバイト列は変わります。配布前にはPDF全ページの目視確認が必要です。
- 記事の図は images にあります。noteで本文の相対パス画像が表示されない場合は、HTMLの各画像下のボタンから個別に保存して挿入してください。

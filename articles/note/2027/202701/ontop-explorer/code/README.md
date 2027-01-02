# Ontop Explorer for Databricks Apps

Delta テーブルを Ontop で仮想 RDF グラフとして読むサンプルです。チーム A の合成データを使い、SPARQL の実行、生成 SQL の取得、関係の可視化を試せます。実運用向けの認可や負荷対策は含みません。

## 1. 専用の環境を用意する

Unity Catalog と Databricks Apps を利用できる検証環境で、新しい空のアプリに SQL ウェアハウスをリソースとして追加します。リソースキーは `warehouse`、権限は CAN USE です。アプリとウェアハウスの起動には費用が発生する場合があります。アプリの共有先は検証者に限定してください。

[setup.sql](setup.sql) をカタログ作成権限のあるユーザーで上から同じセッションで実行します。既存の ontop_explorer がある場合は実行を中止し、新規の名前に SQL と app/engine.py の ConnCatalog および画面表記をそろえて変更してください。途中でエラーが出たら後続を実行せず、作成済みのオブジェクトを確認してください。

次の APP_CLIENT_ID をアプリのサービスプリンシパルのクライアント ID に置き換えて実行します。グループなどからの継承権限も確認します。すべての利用者が同じ資格情報で照会します。

```sql
GRANT USE CATALOG ON CATALOG ontop_explorer TO `APP_CLIENT_ID`;
GRANT USE SCHEMA ON SCHEMA ontop_explorer.demo TO `APP_CLIENT_ID`;
GRANT SELECT ON TABLE ontop_explorer.demo.impacts TO `APP_CLIENT_ID`;
GRANT SELECT ON TABLE ontop_explorer.demo.decisions TO `APP_CLIENT_ID`;
```

## 2. ローカルで実行ファイルを用意する

Linux、Bash、curl、unzip、sha256sum、Python 3.12 を想定します。[依存関係と利用条件](THIRD_PARTY.md) を確認してください。code ディレクトリから実行します。ビルドごとに新しい作業先を使います。

```bash
set -e
export ONTOP_HOME="$(mktemp -d)/ontop"
bash fetch.sh
cd app
python3 -m venv "$ONTOP_HOME/venv"
source "$ONTOP_HOME/venv/bin/activate"
python -m pip install -r requirements.txt
python package_runtime.py
python -m unittest test_engine
```

fetch.sh は公式配布元からダウンロードして SHA-256 を照合します。package_runtime.py は JAR を転送用に分割します。runtime/ は公開リポジトリに含めません。画面の単体テストには任意で Node.js と jsdom 26.1.0 を使います。

```bash
npm install --prefix "$ONTOP_HOME/ui" --ignore-scripts jsdom@26.1.0
NODE_PATH="$ONTOP_HOME/ui/node_modules" node test_ui.cjs
```

## 3. アプリを配備する

認証済みの Databricks CLI で対象ワークスペースを確認します。app ディレクトリから、次の変数を自分のアプリ名と未使用の Workspace パスに置き換えて実行します。転送用フォルダーは限定公開にし、既存の配備先と混在させないでください。

```bash
APP_NAME='your-new-app'
DEST='/Workspace/Users/your-user/ontop-build-001'
STAGE="$(mktemp -d)"
cp app.py engine.py app.yaml graph.obda requirements.txt index.html logback.xml examples.json "$STAGE/"
cp -R runtime "$STAGE/"
databricks current-user me
databricks workspace import-dir "$STAGE" "$DEST"
databricks apps deploy "$APP_NAME" --source-code-path "$DEST"
```

ワークスペース内に runtime/checksum と全 lib*.bin があること、アプリが起動したことを確認してアプリの URL を開きます。検証環境の配備には Workspace API を使いました。上記 CLI 手順は別環境への移植例で、再配備は未検証です。公開版では検証用の自動照会処理を外しました。

## 4. 動作確認

- 「製造指図までの関係」で「SQL のみ取得」を押し、生成 SQL を確認します。接続やメタデータの照会でウェアハウスが起動し得ます。SQL の手動実行時にはカタログとスキーマを同じにしてください。IRI の組み立てなどは Ontop が処理します。
- 「実行」で11ノード、10関係が表示されます。P2 を選ぶと C1、S1、S2 との線が強調されます。グラフ表示には変数名 ?s ?p ?o を使います。
- 「変更 C1 の影響先」は W1 と W2 です。SELECT DISTINCT ?order を SELECT ?part ?assembly ?order に変更すると3行になります。C2 は W3、C999 は0行です。
- 「経費の判定と理由」は5行です。全トリプルは38行です。判定は setup.sql の CASE 式で計算します。

例は [examples.json](app/examples.json)、列と関係の対応は [graph.obda](app/graph.obda) にあります。関係はチーム A の静的なスナップショットで、未結合の行は含まれません。SPARQL の入力は限定された SELECT、最大6パターン、出力は最大100行です。大量データの完全性やアクセス制御の保証には使わないでください。試用後は専用のアプリを停止し、不要な権限や作成物を見直してください。

## 任意の追加実験

Databricks への接続なしで試す場合は、code ディレクトリで別の仮想環境を用意し、次を実行します。

```bash
python -m pip install duckdb==2.0.1
python verify.py
```

[verify.py](verify.py) は setup.sql の Delta 指定を外し、[保存した生成 SQL](c1-generated.sql) の引用符を DuckDB に合わせてメモリ内で実行します。次に結合済みの impacts に C3、P1、S4、W4 を直接追加します。部品で再結合する生成 SQL では W4 も対象になり、C1 の行だけを絞る SQL では W1 と W2 のままです。最後に元の3テーブルにも同じ関係を加え、メモリ内の impacts を再作成すると、どちらの SQL も W1、W2、W4 を返します。この実験は SQL の挙動だけを対象にしています。

## 承認規程の回帰試験と既存環境の更新

規程側の required_role が NULL、空文字、半角スペースのみの場合は、金額にかかわらず REVIEW と missing or invalid input を返します。通常規程で申請側の signer が NULL かつ上限超過なら HOLD です。判定用と理由用の CASE の先頭で同じ条件を確認します。

1. 新規環境では setup.sql に修正が含まれます。既存環境で setup.sql を再実行する必要はありません。
2. [check-null-role.sql](check-null-role.sql) は Databricks SQL 用の読み取り専用試験です。クエリ内で役職だけを NULL にし、同じ申請の旧式（before）と修正式（after）を比較します。旧式では E104、E106、E107 が CLEAR と director required、E105 が CLEAR と at or below limit、E108 は REVIEW です。修正式は5件とも REVIEW と missing or invalid input です。
3. 上記 SQL の CAST(NULL AS STRING) を required_role、空文字、半角スペース3個の文字列に差し替えると、ほかの3条件を試せます。通常規程では E104 と E107 が HOLD、E105 と E106 が CLEAR、E108 が REVIEW。空文字と半角スペースだけの場合は修正後5件すべて REVIEW です。ローカルの verify.py でも修正後の各条件を確認できます。
4. [refresh-decisions.sql](refresh-decisions.sql) は既存のサンプル専用です。**decisions 全体をチーム A の計算結果で上書きします。** 他チームの行や独自データがある環境では実行しないでください。カタログを変更した場合は両ファイルの参照先も変更します。単独で更新できる時間帯に、入力・出力の Delta バージョン、規程キーの一意性、入力と出力の件数、更新候補の全列を確認してから実行します。想定外の差がある場合は中止してください。
5. 更新後は保存結果と期待値を照合します。通常データのまま移行する場合は更新前のバージョンと全列を双方向に EXCEPT ALL で比較し、いずれも0行であることを確認します。規程の変更時には新たな期待値を用意し、修正版で再計算します。

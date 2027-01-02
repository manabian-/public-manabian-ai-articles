# 依存関係と利用条件

このフォルダーは今回作成したサンプルのソースと合成データです。AWS の[紹介記事](https://aws.amazon.com/jp/blogs/database/amazon-neptune-reinvent-2026-recap/)にある設計変更と宿泊費の例から着想を得ています。原記事の図版、コード、実データは収録していません。サンプル自体の再配布ライセンスは未指定です。以下のライセンスは各依存先に適用されます。

- [Ontop CLI 5.5.0](https://github.com/ontop/ontop/releases/tag/ontop-5.5.0) 本体は [Apache-2.0](https://repo.maven.apache.org/maven2/it/unibz/inf/ontop/ontop/5.5.0/ontop-5.5.0.pom)。同梱ライブラリは個別条件です。配布物の copyright/、各 JAR の LICENSE、NOTICE を確認してください。
- [Databricks JDBC 3.5.0](https://repo.maven.apache.org/maven2/com/databricks/databricks-jdbc/3.5.0/databricks-jdbc-3.5.0.pom) は Apache-2.0。
- [FastAPI 0.116.1](https://pypi.org/project/fastapi/0.116.1/) は MIT、[Uvicorn 0.35.0](https://pypi.org/project/uvicorn/0.35.0/) は BSD-3-Clause。
- [JPype1 1.8.1](https://pypi.org/project/jpype1/1.8.1/) と [Databricks SDK for Python 0.68.0](https://pypi.org/project/databricks-sdk/0.68.0/) は Apache-2.0。
- [jdk4py 21.0.8.2](https://pypi.org/project/jdk4py/21.0.8.2/) は PyPI の分類で GPLv2。同梱 Java ランタイムは java-runtime/legal/ の各モジュールの条件と例外を参照してください。
- 画面のテストにのみ使用する [jsdom 26.1.0](https://github.com/jsdom/jsdom/blob/26.1.0/LICENSE.txt) は MIT。

バイナリ、依存パッケージ、JDK、ビルド済み runtime は収録していません。ビルド後の分割ファイルにも元の権利が及びます。利用環境に転送する前に推移依存を含む条件を確認し、第三者に配布する際は必要な著作権表示、ライセンス文書、ソース提供などの義務を個別に確認してください。

追加実験でのみ使う [DuckDB 2.0.1](https://pypi.org/project/duckdb/2.0.1/) は MIT です。

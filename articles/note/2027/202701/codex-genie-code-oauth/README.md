# Codex Cloud から Databricks の Genie Code CLI を呼び出し、OAuth 認証で SQL 文を取得する

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Codex Cloud から Databricks の Genie Code CLI を非対話で実行する際の認証に関する検証記事です。

[Databricks 公式ドキュメント「Genie Code CLI」](https://docs.databricks.com/aws/en/genie-code/genie-code-cli)

[Databricks CLI の認証コマンド](https://docs.databricks.com/aws/en/dev-tools/cli/reference/auth-commands)

## この記事の全体像

Databricks Free Edition の検証環境では、個人用アクセストークン（PAT）でユーザー情報を取得できても、Genie Code CLI は認証を拒否しました。Codex Cloud で OAuth ログインを完了し、取得したアクセストークンを `genie exec` に渡すと、SQL の質問に対する回答を受け取れました。

![トークンなしでは初期設定で停止し、PAT では認証を拒否され、OAuth U2M では回答を取得](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/eb78064ce65b7ab92d376ab1f55ccc563464e377/articles/note/2027/202701/codex-genie-code-oauth/images/01-overview.png)

図の「応答を取得」は、Codex が生成された SQL 文を受け取ったところまでを指します。

## ユーザー情報を取得できても Genie Code は動かなかった

今回の目的は、Codex から SQL に関する質問を送り、Genie Code の回答を後続の処理で使うことです。Codex が子プロセスとして起動したのは、ターミナルで動作する Genie Code CLI です。ワークスペース画面のチャットや MCP サーバーは使っていません。

検証には Linux 上の Databricks CLI 1.30.0 と Genie Code CLI 0.6.0 を使いました。

最初に、既存の PAT を指定して `databricks current-user me` を実行すると、ユーザー情報を取得できました。同じ PAT で `genie exec` を実行すると、`not_oauth_token` というエラーが返りました。

公式ドキュメントによると、Genie Code CLI は `databricks auth login` で作る OAuth U2M プロファイルをサポートしています。U2M は、利用者がブラウザでログインし、CLI がその利用者の権限で操作する認証方式です。PAT とサービスプリンシパルによる OAuth M2M は対象外です。

## ブラウザの localhost はどのマシンを指すか

ログインを開始したのは Cloud 上の Databricks CLI です。今回の認証後の戻り先は `localhost:8020` でした。

Cloud 側のブラウザでは `ERR_BLOCKED_BY_CLIENT` が表示されました。手元の PC で認証用のリンクを開くと、今度は `ERR_CONNECTION_REFUSED` が表示されました。手元のブラウザにとって `localhost` は手元の PC です。認証結果を待っている CLI は Cloud 側にあります。

![手元のブラウザから SSH のローカルポート転送で Cloud 上の CLI に認証結果を返す構成](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/eb78064ce65b7ab92d376ab1f55ccc563464e377/articles/note/2027/202701/codex-genie-code-oauth/images/02-forwarding.png)

転送するのは、ブラウザから CLI に戻るときの通信です。

手元の PC で SSH のローカルポート転送を設定しました。次は接続先を環境変数で指定する例です。手元の PC に Cloud への SSH 接続設定が必要です。

`-L` の最初の `127.0.0.1:8020` は手元の PC の待ち受け先、後ろは Cloud 側の転送先です。例の 8020 は 2 か所とも実際の戻り先のポートに合わせます。

```bash
ssh -N -o ExitOnForwardFailure=yes \
    -L 127.0.0.1:8020:127.0.0.1:8020 \
    "$CLOUD_SSH_HOST"
```

SSH のターミナルを開いたまま、Cloud 側でログインをやり直しました。次の例では、対象のワークスペース URL と作成するプロファイル名を環境変数から読み取ります。

```bash
databricks auth login \
    --host "$DATABRICKS_HOST" \
    --profile "$DATABRICKS_CONFIG_PROFILE"
```

手元のブラウザでログインを完了すると、Cloud 側のコマンドが終了コード 0 で完了しました。プロファイルが作成され、ユーザー情報も取得できました。

## Genie Code に固定の文字列を返してもらう

作成したプロファイル名を `DATABRICKS_CONFIG_PROFILE` で指定しただけでは、今回の連携スクリプトは初期設定で止まりました。そこで、親プロセスが `databricks auth token` で取得したアクセストークンを、子プロセスの環境変数 `DATABRICKS_TOKEN` に設定しました。

同じワークスペースを指定し、試行ごとに空の一時ホームを用意しました。OAuth の場合だけ、先にユーザー情報を取得しました。Genie Code CLI には「ツールを使わず、GENIE_OK とだけ返す」と指示しました。検証スクリプトの出力は次のとおりです。

```text
no-token exit 1 onboarding is not complete
OAuth current-user: OK
OAuth GENIE_OK
```

OAuth の場合は、`genie exec` が終了コード 0 で完了し、回答は `GENIE_OK` と一致しました。

## SQL の質問を渡して回答を受け取る

次に、ユーザー情報の取得を省き、固定文字列のテストで指定していた `--ignore-user-config` も外しました。連携スクリプトから `genie exec` の標準入力に次の質問を送りました。

「ツールを使わず、Databricks SQL で NULL を含む全行を数える式と、列 x が NULL でない行だけを数える式を1行で答えてください。」

回答の SQL 部分を読みやすいように改行しています。

```sql
SELECT
    COUNT(*) AS total_rows_including_nulls,
    COUNT(x) AS non_null_x_rows
FROM your_table;
```

たとえば、列 x の値が 10、NULL、20 の 3 行なら、`COUNT(*)` は 3、`COUNT(x)` は 2 になります。これは式の意味を説明する例です。今回、SQL は実行していません。

## 今回確認できた範囲

手元の PC では SSH のポート転送を設定し、ブラウザで認証しました。プロファイルの作成、アクセストークンの取得、Genie Code CLI の起動はすべて Cloud 側で行いました。手元の PC から Cloud にトークンを移す手順は試していません。

成功したのは 1 つの環境で、固定文字列と SQL の回答が各 1 回です。公式資料では、アクセストークンを環境変数で渡す方法のサポートを確認できませんでした。`DATABRICKS_TOKEN` の設定だけで常に認証できるか、有効期限後も処理を継続できるかは未確認です。

運用時は、アクセストークンをコマンド引数やログに残さず、環境変数を引き継ぐ子プロセスにも注意が必要です。`--sandbox read-only` はローカルのシェル操作を制限します。外部 API の操作範囲は別途、利用者の権限で確認してください。

## 公開用サンプルの使い方

Cloud 側で Python 3 と Bash を用意し、両方の CLI に PATH を通します。`check.py`、`ask.sh`、`oauth.py` を同じディレクトリに置き、そこに移動します。

ログイン時のプロファイル名を環境変数 `DATABRICKS_CONFIG_PROFILE` に設定して `export` します。`check.py` は引数で、`ask.sh` から呼び出す `oauth.py` は環境変数からその名前を受け取ります。公開用に設定値の受け取り方を調整しています。以下の例は実環境では再実行していません。

```bash
python3 check.py --profile "$DATABRICKS_CONFIG_PROFILE"
echo 'ツールを使わず COUNT(*) と COUNT(x) の違いを説明してください' | bash ask.sh
```

## 参考資料

[Databricks の OAuth U2M 認証](https://docs.databricks.com/aws/en/dev-tools/auth/oauth-u2m)

[Databricks Free Edition の制限](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/codex-genie-code-oauth/README.md)

#Databricks #Codex #GenieCode #OAuth #生成AI

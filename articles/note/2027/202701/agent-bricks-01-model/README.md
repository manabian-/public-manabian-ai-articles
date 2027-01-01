# 【連載 1/6】Databricks Free Edition で試す Agent Bricks CLI｜モデルを替えると時刻取得ツールは動くか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks Free Edition を使い、Agent Bricks CLI で作ったエージェントのモデル接続とツール呼び出しを検証します。

[Databricks 公式「Agent Bricks quickstart」](https://docs.databricks.com/aws/en/agents/quickstart)

[Databricks 公式「Agent Bricks CLI」](https://docs.databricks.com/aws/en/agents/custom-agents/agent-bricks-cli)

## この記事の全体像

Free Edition でテンプレートを動かすとき、モデルと接続先の両方を変える必要があるのでしょうか。今回の環境では、AI Gateway を使い続けても、モデル名を変更すると時刻取得ツールを呼び出せました。

![Free Edition でテンプレートを動かすとき、モデルと接続先の両方を変える必要があるのでしょうか。今回の環境では、AI Gateway を使い続けても、モデル名を変更すると時刻取得ツールを呼び出せました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0be69d394b5cf7889ca886153d00d9fdc41c38ca/articles/note/2027/202701/agent-bricks-01-model/images/01-overview.png)

同じ質問を送り、モデルから返ったエラーとツールの実行記録を比較しました。

検証環境は AWS 上の Free Edition の1ワークスペースです。Agent Bricks CLI 0.14.0、Python 3.12.14 を使用しました。検証ログの日付は2027年1月1日（UTC）です。リージョンとプレビュー設定は未記録です。

## まずローカルで1往復させる

Python 3.12.14 と uv、認証済みの Databricks CLI を用意しました。Agent Bricks CLI は 0.14.0 です。下記は実測した版に固定した再現例です。

```bash
uv tool install databricks-agentbricks==0.14.0
agentbricks init --framework langgraph my-agent
cd my-agent
```

テンプレートは LangGraph のエージェント、チャット画面、設定ファイル agent.toml を生成します。モデル名は agent/agent.py にあり、環境から指定がないときは `system.ai.claude-sonnet-5-5` を使う構成でした。

## 2か所変えて動いた後、1か所だけ変えて試す

最初はモデル一覧にあった `databricks-gpt-oss-120b` を指定し、`use_ai_gateway=False`（Model Serving 経由）に変えて `agentbricks dev` を実行しました。時刻を聞くと、応答に `get_current_time` の実行結果が含まれていました。

この時点では、AI Gateway を外す必要があったかは分かりません。そこで、テンプレートのモデルクラスとツールを使った小さなグラフを別に組み、AI Gateway を有効にしたまま同じ英語の質問を送りました。

![経路、モデル名、結果。AI Gateway、system.ai.claude-sonnet-5-5、404。AI Gateway、system.ai.gpt-oss-120b、ツール実行。Model Serving、databricks-gpt-oss-120b、ツール実行](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0be69d394b5cf7889ca886153d00d9fdc41c38ca/articles/note/2027/202701/agent-bricks-01-model/images/02-table.png)

表の3行目は初回の dev 実行で、合言葉を伝える文も質問に含めました。上の2行だけが同じ質問による比較です。

404 のエラーコードは `ENDPOINT_NOT_FOUND` でした。このワークスペースで試した名前に対する結果です。Free Edition 全体で Claude が使えないとは判断できません。

## 再現時に残すログ

モデル名、経路、ツール名、ツールの戻り値を記録します。時刻らしい文章が返ってきても、モデルがツールを呼んだかは回答文だけでは分かりません。今回は呼び出しを確認し、時刻やタイムゾーンの正確さは評価していません。

次回は、最初に動いた Model Serving 経由の構成を Free Edition にデプロイします。

## 参考資料

[Databricks 公式「Agent Bricks quickstart」](https://docs.databricks.com/aws/en/agents/quickstart)

[Databricks 公式「Agent Bricks CLI」](https://docs.databricks.com/aws/en/agents/custom-agents/agent-bricks-cli)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/agent-bricks-01-model/README.md)

#Databricks #AgentBricks #AIエージェント #FreeEdition #LangGraph

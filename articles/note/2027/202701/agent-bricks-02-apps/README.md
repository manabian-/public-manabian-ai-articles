# 【連載 2/6】Databricks Free Edition で試す Agent Bricks CLI｜デプロイ後にアプリが応答するか確かめる

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。manabian はブラウザーで検証用のチャットを操作しました。その他の検証は ChatGPT が実行しました。

本記事では、Databricks Free Edition を使い、Agent Bricks CLI による Databricks Apps へのデプロイとチャットの応答を検証します。

[Databricks 公式「Agent Bricks CLI」](https://docs.databricks.com/aws/en/agents/custom-agents/agent-bricks-cli)

[Databricks 公式「Agent Bricks quickstart」](https://docs.databricks.com/aws/en/agents/quickstart)

## この記事の全体像

アプリの状態が RUNNING なら、質問に答えられるでしょうか。ブラウザーで合言葉を伝えて聞き直し、回答が Session Store に残るところまで確認しました。一方、CLI からの呼び出しは認証の段階で止まりました。

![アプリの状態が RUNNING なら、質問に答えられるでしょうか。ブラウザーで合言葉を伝えて聞き直し、回答が Session Store に残るところまで確認しました。一方、CLI からの呼び出しは認証の段階で止まりました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0be69d394b5cf7889ca886153d00d9fdc41c38ca/articles/note/2027/202701/agent-bricks-02-apps/images/01-overview.png)

管理 API、ブラウザー、CLI の3経路で確認できたことを分けています。

検証環境は AWS 上の Free Edition の1ワークスペースです。Agent Bricks CLI 0.14.0、Python 3.12.14 を使用しました。検証ログの日付は2027年1月1日（UTC）です。リージョンとプレビュー設定は未記録です。エージェントのモデルには `databricks-gpt-oss-120b` を使用しました。

## デプロイで作られたもの

LangGraph のテンプレートから生成した agent.toml には、会話履歴を保存する Session Store と、会話をまたいで情報を使う Memory Store が宣言されていました。どちらも設定に残したまま、プロジェクトのディレクトリで実行しました。

```bash
agentbricks deploy
```

両ストアが作成された後、初回はソース転送中に認証エラーが出ました。同じアプリに対して再試行し、デプロイは SUCCEEDED、アプリは RUNNING になりました。初回のエラー原因は特定できていません。

## 2通目には答えを書かない

ブラウザーで新しいチャットを開き、次の2通を順に送りました。

```text
My test code is Cedar729. Reply only OK.
What was my test code?
```

2通目への回答は「Your test code was Cedar729.」でした。Session Store から同じ会話を取得すると、AI のメッセージにもその回答が残っていました。

## CLI とブラウザーで認証の結果が違った

今回の個人アクセストークン（PAT）を使い、管理 API でアプリの状態を確認できましたが、`agentbricks endpoint invoke` は OAuth が必要というエラーになりました。

`databricks auth login` でブラウザーの承認までは進みました。その後、CLI に認証完了が届かずタイムアウトしました。ブラウザーからは会話できましたが、CLI 経由の HTTP ステータスや応答の完了状態は未確認です。

再現する場合は、デプロイの結果、アプリの起動状態、利用する経路から送った質問と回答を分けて記録します。次回は、デプロイで作成した Memory Store と同じ種類のストアを、SDK から直接操作します。

## 参考資料

[Databricks 公式「Agent Bricks CLI」](https://docs.databricks.com/aws/en/agents/custom-agents/agent-bricks-cli)

[Databricks 公式「Agent Bricks quickstart」](https://docs.databricks.com/aws/en/agents/quickstart)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/agent-bricks-02-apps/README.md)

#Databricks #AgentBricks #AIエージェント #FreeEdition #DatabricksApps

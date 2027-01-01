# 【連載 4/6】Databricks Free Edition で試す Agent Bricks CLI｜Session Storeの会話はアプリ再起動後も残るか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。manabian はブラウザーで検証用のチャットを操作しました。その他の検証は ChatGPT が実行しました。

本記事では、Databricks Free Edition を使い、再起動後に Session Store の履歴を使って会話を続けられるかどうかを検証します。

[Databricks 公式「Agent sessions」](https://docs.databricks.com/aws/en/agents/agent-memory/managed-sessions)

[Databricks 公式「Agent memory and sessions」](https://docs.databricks.com/aws/en/agents/custom-agents/stateful-agents)

## この記事の全体像

アプリを停止してから起動し直し、同じチャットで合言葉を聞くと、Cedar729 と返ってきました。Python でも保存先を変えて試すと、再起動後に合言葉を答えられたのは Session Store を使った場合でした。

![アプリを停止してから起動し直し、同じチャットで合言葉を聞くと、Cedar729 と返ってきました。Python でも保存先を変えて試すと、再起動後に合言葉を答えられたのは Session Store を使った場合でした。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0be69d394b5cf7889ca886153d00d9fdc41c38ca/articles/note/2027/202701/agent-bricks-04-sessions/images/01-overview.png)

図は Python の比較です。デプロイ済みアプリの履歴は別に照合しました。

検証環境は AWS 上の Free Edition の1ワークスペースです。Agent Bricks CLI 0.14.0、Python 3.12.14 を使用しました。検証ログの日付は2027年1月1日（UTC）です。リージョンとプレビュー設定は未記録です。エージェントのモデルには `databricks-gpt-oss-120b` を使用しました。

## アプリを止める前と後で何を比べたか

ブラウザーで合言葉を伝え、同じチャットで聞き直しました。コンピュートが STOPPED になった後に再び起動し、ACTIVE に戻ったことを確認しました。

![確認時点、保存項目数。合言葉を伝えた後、15。同じ会話で聞き直した後、30。再起動直後、30。再起動後にもう一度質問、45](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0be69d394b5cf7889ca886153d00d9fdc41c38ca/articles/note/2027/202701/agent-bricks-04-sessions/images/02-table.png)

保存項目には LangGraph が処理を再開するための状態も含まれます。30件は30発言という意味ではありません。合言葉を含む4件のメッセージデータについて、再起動前後の SHA-256 が一致しました。

再起動後に「Repeat the test code from earlier.」と送ると、最新の AI メッセージにも Cedar729 が残りました。

## 長期記憶を使わずに比べる

アプリには長期記憶の機能もあります。その影響を除くため、Python からテンプレートのグラフを呼び、長期記憶ツールを外した状態で会話の保存先を変えました。それぞれ異なる合言葉を使い、質問のたびにグラフを作り直しました。比較表の再起動は Python プロセスの再起動です。過去の発話を質問に含めていません。

![条件、プロセス内保存、Session Store。同じ会話、正答、正答。新しい会話、UNKNOWN、UNKNOWN。再起動後の元の会話、UNKNOWN、正答](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0be69d394b5cf7889ca886153d00d9fdc41c38ca/articles/note/2027/202701/agent-bricks-04-sessions/images/03-table.png)

同じ利用者でも会話の ID を変えると、どちらの条件でも合言葉を答えられませんでした。元の会話を再開したい場合は履歴を確認します。新しい会話で設定を使いたい場合は、次回扱う長期記憶の保存と検索を確認します。

## 参考資料

[Databricks 公式「Agent sessions」](https://docs.databricks.com/aws/en/agents/agent-memory/managed-sessions)

[Databricks 公式「Agent memory and sessions」](https://docs.databricks.com/aws/en/agents/custom-agents/stateful-agents)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/agent-bricks-04-sessions/README.md)

#Databricks #AgentBricks #AIエージェント #FreeEdition #SessionStore

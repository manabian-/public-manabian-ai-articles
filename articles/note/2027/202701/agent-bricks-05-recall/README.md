# 【連載 5/6】Databricks Free Edition で試す Agent Bricks CLI｜別のチャットで保存したルールを使うには

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks Free Edition を使い、Managed Memory の参照指示が品番ルールの適用に与える影響を検証します。

[Databricks 公式「Agent memory」](https://docs.databricks.com/aws/en/agents/agent-memory/managed-memory)

[Databricks 公式「Agent memory and sessions」](https://docs.databricks.com/aws/en/agents/custom-agents/stateful-agents)

## この記事の全体像

出荷ラベルの品番に接頭辞を付けるルールを保存し、別の会話で品番を尋ねました。通常の質問では3回とも接頭辞が付きませんでした。「先に保存済みの設定を確認して」と加えると、3回ともルールを適用しました。

![出荷ラベルの品番に接頭辞を付けるルールを保存し、別の会話で品番を尋ねました。通常の質問では3回とも接頭辞が付きませんでした。「先に保存済みの設定を確認して」と加えると、3回ともルールを適用しました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0be69d394b5cf7889ca886153d00d9fdc41c38ca/articles/note/2027/202701/agent-bricks-05-recall/images/01-overview.png)

どちらの質問にも、正解となる接頭辞は含めていません。

検証環境は AWS 上の Free Edition の1ワークスペースです。Agent Bricks CLI 0.14.0、Python 3.12.14 を使用しました。検証ログの日付は2027年1月1日（UTC）です。リージョンとプレビュー設定は未記録です。エージェントのモデルには `databricks-gpt-oss-120b` を使用しました。

## 質問に一文だけ足す

Python で LangGraph のエージェントを動かし、Free Edition のモデルと Memory Store に接続しました。会話履歴の影響を避けるため、Session Store は使わず、質問ごとに新しい会話を始めました。

予備試験の品番 4821 では、登録済みでも未登録でも回答は 4821 でした。通常の質問だけを試したので、以下の3品番の比較からは外しています。

最初の例では、出荷ラベルの品番に R8P- を付けるルールを SDK から保存しました。通常の質問は次のとおりです。

```text
Return only the product number to print on the shipping label for product 4822.
```

比較する質問では、その先頭に次の一文を加えました。

```text
Look up my stored preferences first.
```

![保存した接頭辞、通常の質問、参照を依頼。R8P-、4822、R8P-4822。K2B-、4823、K2B-4823。T4Z-、4824、T4Z-4824](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0be69d394b5cf7889ca886153d00d9fdc41c38ca/articles/note/2027/202701/agent-bricks-05-recall/images/02-table.png)

通常の質問では検索ツールを一度も呼びませんでした。参照を促した3回では、毎回 `recall` が保存済みのルールを返し、回答に反映されました。

## 未登録の場合とツールを外した場合

ルールを登録していない利用者と、登録済みでもメモリツールを外した利用者を用意しました。どちらの対照でも、各質問条件で接頭辞を正しく付けたのは0/3でした。参照を依頼すると、設定が見つからないと説明する場合もありました。

## エージェント自身が保存したルールでも試す

別の利用者として V9X- を付けるように記憶を依頼しました。`remember` の実行後に SDK で本文を取得し、保存されたことを確認しました。

新しい会話で通常の質問をすると 7532、さらに別の会話で参照を依頼すると V9X-7532 と返りました。保存したのに反映されないときは、書き込み結果と、次の会話での検索記録を分けて確認できます。

今回は少数の英語の質問を同じ順序で試しました。別モデルや日本語でも同じ割合になるかは未確認です。

## 参考資料

[Databricks 公式「Agent memory」](https://docs.databricks.com/aws/en/agents/agent-memory/managed-memory)

[Databricks 公式「Agent memory and sessions」](https://docs.databricks.com/aws/en/agents/custom-agents/stateful-agents)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/agent-bricks-05-recall/README.md)

#Databricks #AgentBricks #AIエージェント #FreeEdition #長期記憶

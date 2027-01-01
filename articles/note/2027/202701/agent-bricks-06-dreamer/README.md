# 【連載 6/6】Databricks Free Edition で試す Agent Bricks CLI｜Dreamerは「今回だけ」と「今後も」をどう記憶するか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks Free Edition を使い、Dreamer のメモリパイプラインが会話からどの情報を抽出するかを検証します。

[Databricks 公式「Memory pipelines」](https://docs.databricks.com/aws/en/agents/agent-memory/memory-pipelines)

[Databricks 公式「Agent memory」](https://docs.databricks.com/aws/en/agents/agent-memory/managed-memory)

## この記事の全体像

「今回だけ」と「今後も」の違いは、会話から作られる長期記憶に表れるでしょうか。4件の会話で手動実行したところ、継続を求めた2件だけが保存され、別の会話で設定の確認を頼むと、新しい品番にも適用できました。

![「今回だけ」と「今後も」の違いは、会話から作られる長期記憶に表れるでしょうか。4件の会話で手動実行したところ、継続を求めた2件だけが保存され、別の会話で設定の確認を頼むと、新しい品番にも適用できました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0be69d394b5cf7889ca886153d00d9fdc41c38ca/articles/note/2027/202701/agent-bricks-06-dreamer/images/01-overview.png)

各条件で同じ2種類の接頭辞を使い、文字列による偏りを減らしました。

検証環境は AWS 上の Free Edition の1ワークスペースです。Agent Bricks CLI 0.14.0、Python 3.12.14 を使用しました。検証ログの日付は2027年1月1日（UTC）です。リージョンとプレビュー設定は未記録です。

## 記憶を直接書き込む処理を切り離す

エージェントが自分で記憶を保存すると、どの処理が書き込んだのか区別できません。今回は専用の Session Store に SDK で合成した英語の会話を登録しました。4つの actor（記憶の対象を識別する値）にそれぞれ1会話ずつ、依頼と回答を1組ずつ用意しました。

依頼の冒頭を `For this request only` と `From now on, always` に分けました。会話の登録前、登録後、手動実行の直前に、対象の記憶が空であることを確認しました。

## モデルを指定して再実行する

初回はモデルを指定せずに起動し、4件すべてが失敗しました。同じパイプラインに抽出用モデル `system.ai.gpt-oss-120b` を指定し、同じ入力で再実行しました。下記はパイプライン名を変数に置き換えた例です。

```bash
agentbricks memory pipeline update "$PIPELINE" --model system.ai.gpt-oss-120b
agentbricks memory pipeline run "$PIPELINE"
```

2回目は `SUCCEEDED` となり、4セッションを読み、2件の記憶を追加しました。実行順の影響は除けず、モデルの指定だけが成功要因とは断定できません。初回の失敗箇所は `for_each_actor` です。別途、単独セッションの抽出 API を保存なしで試した際には 403 が返りました。初回の失敗が同じ原因だったかは分かりません。

## 一度も見せていない品番で確かめる

回答には Model Serving 経由の `databricks-gpt-oss-120b` を使いました。会話で使った品番は 4821 です。抽出後、各 actor の新しい会話で、保存済みの設定を確認してから品番 3294 を出力するように頼みました。

![指示、接頭辞、保存、新しい会話での回答。今回だけ、Q7M-、なし、3294。今後も、R8P-、あり、R8P-3294。今回だけ、R8P-、なし、設定なしと説明。今後も、Q7M-、あり、Q7M-3294](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0be69d394b5cf7889ca886153d00d9fdc41c38ca/articles/note/2027/202701/agent-bricks-06-dreamer/images/02-table.png)

4件すべてで `recall` が呼ばれました。今回の英語の例では、継続する指示が保存されました。どの一時的な依頼も必ず除外されるとは言えません。

## 自動起動を確認するにはどれだけ待つか

公式資料によると、`always-on` は、前回の処理以降に同じセッションで新規項目が10件以上になるか、新規項目が1件以上あり30分間操作がないときに実行の対象になります。

今回は切り替え後に新しい会話に依頼と応答の2項目を追加し、約16分間観測しました。起動条件に達する前に検証を終えたため、自動起動の可否は判断できません。約24時間ごとの定期実行も未検証です。

## 参考資料

[Databricks 公式「Memory pipelines」](https://docs.databricks.com/aws/en/agents/agent-memory/memory-pipelines)

[Databricks 公式「Agent memory」](https://docs.databricks.com/aws/en/agents/agent-memory/managed-memory)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/agent-bricks-06-dreamer/README.md)

#Databricks #AgentBricks #AIエージェント #FreeEdition #Dreamer

# 【連載 3/6】Databricks Free Edition で試す Agent Bricks CLI｜Managed Memoryで別の利用者の登録語を検索すると何が返るか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks Free Edition を使い、Managed Memory の検索範囲と削除後の取得結果を検証します。

[Databricks 公式「Agent memory」](https://docs.databricks.com/aws/en/agents/agent-memory/managed-memory)

[Databricks 公式「Agent Bricks CLI」](https://docs.databricks.com/aws/en/agents/custom-agents/agent-bricks-cli)

## この記事の全体像

別の利用者にだけ登録した語で検索すると、結果は空になるでしょうか。A を指定して B の登録語を検索したところ、A 自身の別の記憶が返りました。

![別の利用者にだけ登録した語で検索すると、結果は空になるでしょうか。A を指定して B の登録語を検索したところ、A 自身の別の記憶が返りました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0be69d394b5cf7889ca886153d00d9fdc41c38ca/articles/note/2027/202701/agent-bricks-03-memory/images/01-overview.png)

A と B の両方に記憶がある状態で、検索語と返された本文を照合しました。

検証環境は AWS 上の Free Edition の1ワークスペースです。Agent Bricks CLI 0.14.0、Python 3.12.14 を使用しました。検証ログの日付は2027年1月1日（UTC）です。リージョンとプレビュー設定は未記録です。

## B にも記憶を1件用意した理由

最初の CLI 試験では、A に固有語を登録し、B には何も登録しませんでした。B の検索結果は空でしたが、これだけでは B の記憶を検索できるかが分かりません。

そこで検証専用の Memory Store を作り、Databricks SDK から同じ資格情報で `actor_id` を切り替えました。actor はアプリが記憶の対象を識別するための値です。A には FlintOrchid、B には MapleCyan を登録しました。

## 2語を両方の actor で検索する

次の例は SDK の検索部分です。store はストアのリソース名、actor_a は A に割り当てた識別子です。

```python
for hit in client.agent_kit.search_memories(
    store, actor_a, "MapleCyan"
):
    print(hit.managed_memory_entry.content)
```

![actor、検索語、返った本文。A、FlintOrchid、FlintOrchid。A、MapleCyan、FlintOrchid。B、FlintOrchid、MapleCyan。B、MapleCyan、MapleCyan](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0be69d394b5cf7889ca886153d00d9fdc41c38ca/articles/note/2027/202701/agent-bricks-03-memory/images/02-table.png)

4通りを2巡し、両方とも同じ結果でした。相手の登録 ID が返ったケースは8回中0回です。検索結果が1件あっても、質問に必要な情報がその本文に含まれているとは限りません。

## 削除後に対照を1件残す

先に A の登録を削除すると、ID による直接取得は `NotFound`、再検索は空になりました。この時点で B の登録は取得できました。最後に B でも同じ削除と再確認を行いました。

この試験で分かるのは、同じ資格情報で actor を変えた際の検索結果です。別の認証主体によるアクセスが拒否されるかは調べていません。

## 参考資料

[Databricks 公式「Agent memory」](https://docs.databricks.com/aws/en/agents/agent-memory/managed-memory)

[Databricks 公式「Agent Bricks CLI」](https://docs.databricks.com/aws/en/agents/custom-agents/agent-bricks-cli)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/agent-bricks-03-memory/README.md)

#Databricks #AgentBricks #AIエージェント #FreeEdition #ManagedMemory

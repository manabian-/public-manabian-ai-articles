set -eu
# 作成結果の name を PIPELINE に設定。成功条件の再現用に抽出モデルを指定。
agentbricks memory pipeline update "${PIPELINE:?}" --model system.ai.gpt-oss-120b
agentbricks memory pipeline run "$PIPELINE"
agentbricks memory pipeline runs list "$PIPELINE"

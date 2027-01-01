set -eu
# 対象のプロファイルを確認し、生成したプロジェクト内で実行します。
test -f agent.toml
agentbricks deploy

set -eu
uv tool install databricks-agentbricks==0.14.0
agentbricks init --framework langgraph my-agent
cd my-agent
# モデルの設定を確認した後、agentbricks dev で起動します。

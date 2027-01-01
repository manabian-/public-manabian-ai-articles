# 公開してよい合成データを使った検証用 SELECT のみが対象です。
set -eu
: "${STATEMENT_ID:?承認後のクエリの statement_id を指定してください}"
databricks genie ask \
  "get_asset_info で query_history.${STATEMENT_ID} のみを参照し、成功した SELECT の customer_rank の値を正確に回答してください。再実行や推測は禁止です。" \
  -o json

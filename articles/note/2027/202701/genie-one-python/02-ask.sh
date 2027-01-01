databricks genie ask \
  'demo.sales.purchases の id、amount、顧客ランクを id 昇順で表示してください。必ず SQL で demo.sales.customer_rank(amount) を実行してください。' \
  -o json

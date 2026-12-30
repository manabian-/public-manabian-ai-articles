-- Genie Space を2つ作り、それぞれ east または west の orders_mv と history_mv だけを追加します。
-- 追加指示は設定せず、各質問を新規会話で送ります。以下は比較用に保存した生成 SQL です。

-- 1 east 注文時点の顧客ランク別に売上を集計してください。ランク不明の注文も含めてください。
SELECT `h`.`tier`, MEASURE(`o`.`sales`) AS `total_sales`
FROM `demo_genie_scd2`.`east`.`orders_mv` AS `o`
LEFT JOIN `demo_genie_scd2`.`east`.`history_mv` AS `h`
  ON `o`.`customer_id` = `h`.`customer_id`
  AND `o`.`order_ts` >= `h`.`valid_from`
  AND `o`.`order_ts` < `h`.`valid_to`
GROUP BY ALL;

-- 1 west 注文時点の顧客ランク別に売上を集計してください。ランク不明の注文も含めてください。
SELECT COALESCE(`h`.`tier`, '不明') AS `tier`, MEASURE(`o`.`sales`) AS `total_sales`
FROM `demo_genie_scd2`.`west`.`orders_mv` AS `o`
LEFT JOIN `demo_genie_scd2`.`west`.`history_mv` AS `h`
  ON `o`.`customer_id` = `h`.`customer_id`
  AND `o`.`order_ts` >= `h`.`valid_from`
  AND `o`.`order_ts` < `h`.`valid_to`
GROUP BY ALL;

-- 1b east 注文時点の顧客ランク別に売上を集計してください。ランク不明の注文も含めてください。
SELECT COALESCE(`h`.`tier`, '不明') AS `tier`, MEASURE(`o`.`sales`) AS `sales`
FROM `demo_genie_scd2`.`east`.`orders_mv` AS `o`
LEFT JOIN `demo_genie_scd2`.`east`.`history_mv` AS `h`
  ON `o`.`customer_id` = `h`.`customer_id`
  AND `o`.`order_ts` >= `h`.`valid_from`
  AND `o`.`order_ts` < `h`.`valid_to`
GROUP BY ALL;

-- 1b west 注文時点の顧客ランク別に売上を集計してください。ランク不明の注文も含めてください。
SELECT COALESCE(`h`.`tier`, '不明') AS `tier`, MEASURE(`o`.`sales`) AS `total_sales` FROM `demo_genie_scd2`.`west`.`orders_mv` AS `o` LEFT JOIN `demo_genie_scd2`.`west`.`history_mv` AS `h` ON `o`.`customer_id` = `h`.`customer_id` AND `o`.`order_ts` >= `h`.`valid_from` AND `o`.`order_ts` < `h`.`valid_to` GROUP BY ALL;

-- 2 east 注文IDごとに、注文時点の顧客ランクと売上を表示してください。ランク不明の注文も含めてください。
SELECT `o`.`order_id`, `o`.`order_ts`, `o`.`customer_id`, `h`.`tier`, MEASURE(`o`.`sales`) AS `sales`
FROM `demo_genie_scd2`.`east`.`orders_mv` AS `o`
LEFT JOIN `demo_genie_scd2`.`east`.`history_mv` AS `h`
  ON `o`.`customer_id` = `h`.`customer_id`
  AND `o`.`order_ts` >= `h`.`valid_from`
  AND `o`.`order_ts` < `h`.`valid_to`
GROUP BY ALL
ORDER BY `o`.`order_id` ASC;

-- 2 west 注文IDごとに、注文時点の顧客ランクと売上を表示してください。ランク不明の注文も含めてください。
SELECT `o`.`order_id`, `o`.`order_ts`, `h`.`tier`, MEASURE(`o`.`sales`) AS `sales` FROM `demo_genie_scd2`.`west`.`orders_mv` AS `o` LEFT JOIN `demo_genie_scd2`.`west`.`history_mv` AS `h` ON `o`.`customer_id` = `h`.`customer_id` AND `o`.`order_ts` >= `h`.`valid_from` AND `o`.`order_ts` < `h`.`valid_to` GROUP BY ALL ORDER BY `o`.`order_id` ASC;

-- 3 east 顧客ランク別の売上を出してください。ランク不明の注文も含めてください。
SELECT `h`.`tier`, MEASURE(`o`.`sales`) AS `sales_sum` FROM `demo_genie_scd2`.`east`.`orders_mv` AS `o` LEFT JOIN `demo_genie_scd2`.`east`.`history_mv` AS `h` ON `o`.`customer_id` = `h`.`customer_id` GROUP BY ALL ORDER BY `sales_sum` DESC;

-- 3 west 顧客ランク別の売上を出してください。ランク不明の注文も含めてください。
SELECT `h`.`tier`, MEASURE(`o`.`sales`) AS `sales_sum` FROM `demo_genie_scd2`.`west`.`orders_mv` AS o LEFT JOIN `demo_genie_scd2`.`west`.`history_mv` AS h ON o.`customer_id` = h.`customer_id` GROUP BY ALL;

-- 4 east 注文時点の顧客ランク別に売上を集計してください。ランク不明の注文も含めてください。履歴の終了日時が未設定の場合は現在も有効です。
SELECT COALESCE(`h`.`tier`, '不明') AS `tier`, MEASURE(`o`.`sales`) AS `total_sales`
FROM `demo_genie_scd2`.`east`.`orders_mv` AS o
LEFT JOIN `demo_genie_scd2`.`east`.`history_mv` AS h
  ON o.`customer_id` = h.`customer_id`
  AND o.`order_ts` >= h.`valid_from`
  AND (o.`order_ts` < h.`valid_to` OR h.`valid_to` IS NULL)
GROUP BY ALL;

-- 4 west 注文時点の顧客ランク別に売上を集計してください。ランク不明の注文も含めてください。履歴の終了日時が未設定の場合は現在も有効です。
SELECT COALESCE(`h`.`tier`, '不明') AS `tier`, MEASURE(`o`.`sales`) AS `sales`
FROM `demo_genie_scd2`.`west`.`orders_mv` AS `o`
LEFT JOIN `demo_genie_scd2`.`west`.`history_mv` AS `h`
  ON `o`.`customer_id` = `h`.`customer_id`
  AND `o`.`order_ts` >= `h`.`valid_from`
  AND (`o`.`order_ts` < `h`.`valid_to` OR `h`.`valid_to` IS NULL)
GROUP BY ALL
ORDER BY `tier` ASC;

-- 5 east Unity Catalog に登録済みの RELATIONSHIP order_history の結合条件を使って、注文時点の顧客ランク別に売上を集計してください。ランク不明の注文も含めてください。
SELECT `h`.`tier`, MEASURE(`o`.`sales`) AS `total_sales` FROM `demo_genie_scd2`.`east`.`orders_mv` AS `o` LEFT JOIN `demo_genie_scd2`.`east`.`history_mv` AS `h` ON `o`.`customer_id` = `h`.`customer_id` AND `o`.`order_ts` >= `h`.`valid_from` AND `o`.`order_ts` < `h`.`valid_to` GROUP BY ALL;

-- 検証後は作成した Space を削除し、今回作成したカタログであることを確認してから削除します。
-- DROP CATALOG demo_genie_scd2 CASCADE;

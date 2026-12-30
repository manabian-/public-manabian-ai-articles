-- 1 関係の登録前と登録後に個別実行。どちらも SQLSTATE 42703 を期待。
SELECT category_name, MEASURE(total_amount) AS sales FROM demo_metric_control.default.lines_mv GROUP BY category_name;

-- 2 存在しないキー。SQLSTATE 42703 を期待。
ALTER VIEW demo_metric_control.default.lines_mv ADD CONSTRAINT test_invalid
    MANY TO ONE RELATIONSHIP TO demo_metric_control.default.products_mv USING (missing_key);


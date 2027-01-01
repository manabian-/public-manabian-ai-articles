SELECT amount, demo.sales.customer_rank(amount) AS customer_rank
FROM VALUES
    (CAST(NULL AS DOUBLE)), (99999D), (100000D),
    (999999D), (1000000D), (1500000D)
AS t(amount)
ORDER BY amount NULLS FIRST;

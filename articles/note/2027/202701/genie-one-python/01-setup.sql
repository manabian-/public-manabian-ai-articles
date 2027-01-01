CREATE FUNCTION demo.sales.customer_rank(amount DOUBLE)
RETURNS STRING
LANGUAGE PYTHON
COMMENT '購入金額から顧客ランクを返す'
AS $$
    if amount is None:
        return None
    if amount >= 1000000:
        return "Gold"
    if amount >= 100000:
        return "Silver"
    return "Bronze"
$$;

CREATE VIEW demo.sales.purchases AS
SELECT * FROM VALUES
    (1, 99999D),
    (2, 100000D),
    (3, 1500000D)
AS t(id, amount);

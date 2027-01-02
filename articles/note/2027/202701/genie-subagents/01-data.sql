-- 検証専用の空のスキーマを選択後に実行。既存の同名テーブルは上書きしない。
CREATE TABLE sales (month STRING, region STRING, sales_yen BIGINT) USING DELTA;
INSERT INTO sales VALUES
    ('2026-10', 'East', 100000), ('2026-10', 'West', 200000),
    ('2026-11', 'East', 120000), ('2026-11', 'West', 180000);

CREATE TABLE returns (month STRING, region STRING, refund_yen BIGINT) USING DELTA;
INSERT INTO returns VALUES
    ('2026-10', 'East', 5000), ('2026-10', 'West', 4000),
    ('2026-11', 'East', 1100), ('2026-11', 'East', 2500),
    ('2026-11', 'West', 9000);

-- 先に環境を確認する。自分が専用カタログを作成できなければ以後の処理は実行しない
SELECT current_version();

-- 結果が空である場合だけ次に進む。複数人で同時実行しない
SHOW CATALOGS LIKE 'demo_view_metadata';

-- 専用カタログを作成する
CREATE CATALOG demo_view_metadata;

-- 専用スキーマを作成する
CREATE SCHEMA demo_view_metadata.scenario;

-- A 全地域を対象に初期化する
CREATE VIEW demo_view_metadata.scenario.sales_a (id, region, amount COMMENT '売上金額') COMMENT '売上分析用ビュー' AS SELECT * FROM VALUES (1,'East',100),(2,'West',200),(3,'East',300) AS sales(id,region,amount);

-- 3件の内訳を確認する
SELECT * FROM demo_view_metadata.scenario.sales_a ORDER BY id;

-- 初期コメントを確認する
DESCRIBE TABLE EXTENDED demo_view_metadata.scenario.sales_a;

-- A 東部だけに絞る
CREATE OR REPLACE VIEW demo_view_metadata.scenario.sales_a  AS SELECT * FROM VALUES (1,'East',100),(2,'West',200),(3,'East',300) AS sales(id,region,amount) WHERE region='East';

-- 絞り込み後の内訳を確認する
SELECT * FROM demo_view_metadata.scenario.sales_a ORDER BY id;

-- 再定義後のコメントを確認する
DESCRIBE TABLE EXTENDED demo_view_metadata.scenario.sales_a;

-- B 全地域を対象に初期化する
CREATE VIEW demo_view_metadata.scenario.sales_b (id, region, amount COMMENT '売上金額') COMMENT '売上分析用ビュー' AS SELECT * FROM VALUES (1,'East',100),(2,'West',200),(3,'East',300) AS sales(id,region,amount);

-- 3件の内訳を確認する
SELECT * FROM demo_view_metadata.scenario.sales_b ORDER BY id;

-- 初期コメントを確認する
DESCRIBE TABLE EXTENDED demo_view_metadata.scenario.sales_b;

-- B 東部だけに絞る
CREATE OR REPLACE VIEW demo_view_metadata.scenario.sales_b COPY * AS SELECT * FROM VALUES (1,'East',100),(2,'West',200),(3,'East',300) AS sales(id,region,amount) WHERE region='East';

-- 絞り込み後の内訳を確認する
SELECT * FROM demo_view_metadata.scenario.sales_b ORDER BY id;

-- 再定義後のコメントを確認する
DESCRIBE TABLE EXTENDED demo_view_metadata.scenario.sales_b;

-- C 全地域を対象に初期化する
CREATE VIEW demo_view_metadata.scenario.sales_c (id, region, amount COMMENT '売上金額') COMMENT '売上分析用ビュー' AS SELECT * FROM VALUES (1,'East',100),(2,'West',200),(3,'East',300) AS sales(id,region,amount);

-- 3件の内訳を確認する
SELECT * FROM demo_view_metadata.scenario.sales_c ORDER BY id;

-- 初期コメントを確認する
DESCRIBE TABLE EXTENDED demo_view_metadata.scenario.sales_c;

-- C 東部だけに絞る
CREATE OR REPLACE VIEW demo_view_metadata.scenario.sales_c NOCOPY * AS SELECT * FROM VALUES (1,'East',100),(2,'West',200),(3,'East',300) AS sales(id,region,amount) WHERE region='East';

-- 絞り込み後の内訳を確認する
SELECT * FROM demo_view_metadata.scenario.sales_c ORDER BY id;

-- 再定義後のコメントを確認する
DESCRIBE TABLE EXTENDED demo_view_metadata.scenario.sales_c;

-- D 全地域を対象に初期化する
CREATE VIEW demo_view_metadata.scenario.sales_d (id, region, amount COMMENT '売上金額') COMMENT '売上分析用ビュー' AS SELECT * FROM VALUES (1,'East',100),(2,'West',200),(3,'East',300) AS sales(id,region,amount);

-- 3件の内訳を確認する
SELECT * FROM demo_view_metadata.scenario.sales_d ORDER BY id;

-- 初期コメントを確認する
DESCRIBE TABLE EXTENDED demo_view_metadata.scenario.sales_d;

-- 削除前に1件あることを確認する
SELECT table_name FROM demo_view_metadata.information_schema.tables WHERE table_schema='scenario' AND table_name='sales_d';

-- 削除する
DROP VIEW demo_view_metadata.scenario.sales_d;

-- ビューが残っていないことを確認する
SELECT table_name FROM demo_view_metadata.information_schema.tables WHERE table_schema='scenario' AND table_name='sales_d';

-- D 東部だけに絞る
CREATE VIEW demo_view_metadata.scenario.sales_d  AS SELECT * FROM VALUES (1,'East',100),(2,'West',200),(3,'East',300) AS sales(id,region,amount) WHERE region='East';

-- 絞り込み後の内訳を確認する
SELECT * FROM demo_view_metadata.scenario.sales_d ORDER BY id;

-- 再定義後のコメントを確認する
DESCRIBE TABLE EXTENDED demo_view_metadata.scenario.sales_d;

-- E 全地域を対象に初期化する
CREATE VIEW demo_view_metadata.scenario.sales_e (id, region, amount COMMENT '売上金額') COMMENT '売上分析用ビュー' AS SELECT * FROM VALUES (1,'East',100),(2,'West',200),(3,'East',300) AS sales(id,region,amount);

-- 3件の内訳を確認する
SELECT * FROM demo_view_metadata.scenario.sales_e ORDER BY id;

-- 初期コメントを確認する
DESCRIBE TABLE EXTENDED demo_view_metadata.scenario.sales_e;

-- E 東部だけに絞る
CREATE OR REPLACE VIEW demo_view_metadata.scenario.sales_e (id, region, amount COMMENT '東部売上金額') COMMENT '東部売上分析用ビュー' AS SELECT * FROM VALUES (1,'East',100),(2,'West',200),(3,'East',300) AS sales(id,region,amount) WHERE region='East';

-- 絞り込み後の内訳を確認する
SELECT * FROM demo_view_metadata.scenario.sales_e ORDER BY id;

-- 再定義後のコメントを確認する
DESCRIBE TABLE EXTENDED demo_view_metadata.scenario.sales_e;

-- F 全地域を対象に初期化する
CREATE VIEW demo_view_metadata.scenario.sales_f (id, region, amount COMMENT '売上金額') COMMENT '売上分析用ビュー' AS SELECT * FROM VALUES (1,'East',100),(2,'West',200),(3,'East',300) AS sales(id,region,amount);

-- 3件の内訳を確認する
SELECT * FROM demo_view_metadata.scenario.sales_f ORDER BY id;

-- 初期コメントを確認する
DESCRIBE TABLE EXTENDED demo_view_metadata.scenario.sales_f;

-- F 東部だけに絞る
CREATE OR REPLACE VIEW demo_view_metadata.scenario.sales_f (id, region, amount COMMENT '東部売上金額') COMMENT '東部売上分析用ビュー' COPY * AS SELECT * FROM VALUES (1,'East',100),(2,'West',200),(3,'East',300) AS sales(id,region,amount) WHERE region='East';

-- 絞り込み後の内訳を確認する
SELECT * FROM demo_view_metadata.scenario.sales_f ORDER BY id;

-- 再定義後のコメントを確認する
DESCRIBE TABLE EXTENDED demo_view_metadata.scenario.sales_f;

-- 自分が作成した専用カタログで他の利用者のオブジェクトがない場合だけ削除する
DROP CATALOG demo_view_metadata CASCADE;

-- 結果が空であることを確認する
SHOW CATALOGS LIKE 'demo_view_metadata';

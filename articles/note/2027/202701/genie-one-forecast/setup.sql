CREATE CATALOG demo_forecast;
CREATE SCHEMA demo_forecast.scenario;
CREATE VIEW demo_forecast.scenario.daily_sales
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
source: |
    SELECT date_add(DATE '2026-01-01', int(id)) AS ds,
        100.0 + id + 10 * sin(2 * pi() * id / 7) AS sales
    FROM range(84)
dimensions:
  - name: ds
    expr: ds
measures:
  - name: sales
    expr: SUM(sales)
$$;
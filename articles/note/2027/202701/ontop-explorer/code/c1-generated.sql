SELECT DISTINCT `v3`.`wo` AS `wo1m8`
FROM `impacts` `v1`, `impacts` `v2`, `impacts` `v3`
WHERE (`v3`.`wo` IS NOT NULL AND `v1`.`part` = `v2`.`part` AND `v2`.`assembly` = `v3`.`assembly` AND ('A' = `v1`.`team` AND 'C1' = `v1`.`ecn`) AND 'A' = `v2`.`team` AND 'A' = `v3`.`team`)
LIMIT 100
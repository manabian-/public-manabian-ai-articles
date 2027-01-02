CREATE CATALOG ontop_explorer;
USE CATALOG ontop_explorer;
CREATE SCHEMA demo;
USE SCHEMA demo;
CREATE TABLE expenses USING DELTA AS
SELECT * FROM (VALUES
    ('A','E104','Maya','v3.2','hotel',620.00,'manager'),
    ('A','E105','Ken','v3.2','hotel',500.00,'none'),
    ('A','E106','Ana','v3.2','hotel',500.01,'director'),
    ('A','E107','Lee','v3.2','hotel',500.01,NULL),
    ('A','E108','Sam','v3.2','hotel',NULL,'director'),
    ('B','E104','Hidden','v3.2','hotel',501.00,'director')
) AS t(team,eid,employee,policy,category,amount,signer);

CREATE TABLE policies USING DELTA AS
SELECT 'v3.2' AS policy, 'hotel' AS category, 500.00 AS threshold, 'director' AS required_role;

CREATE TABLE decisions USING DELTA AS
SELECT e.*, p.threshold, p.required_role,
    CASE
        WHEN p.threshold IS NULL OR NULLIF(TRIM(p.required_role), '') IS NULL OR amount IS NULL OR amount < 0 THEN 'REVIEW'
        WHEN amount > threshold AND COALESCE(signer,'') <> required_role THEN 'HOLD'
        ELSE 'CLEAR'
    END AS decision,
    CASE
        WHEN p.threshold IS NULL OR NULLIF(TRIM(p.required_role), '') IS NULL OR amount IS NULL OR amount < 0 THEN 'missing or invalid input'
        WHEN amount <= threshold THEN 'at or below limit'
        WHEN signer = required_role THEN 'director signed'
        ELSE 'director required'
    END AS reason
FROM expenses e LEFT JOIN policies p ON e.policy=p.policy AND e.category=p.category WHERE e.team='A';

CREATE TABLE plm USING DELTA AS
SELECT * FROM (VALUES ('A','C1','P1'),('A','C1','P2'),('A','C2','P3'),('B','C1','P1')) AS t(team,ecn,part);

CREATE TABLE erp USING DELTA AS
SELECT * FROM (VALUES ('A','P1','S1'),('A','P2','S1'),('A','P2','S2'),('A','P3','S3'),('B','P1','S1')) AS t(team,part,assembly);

CREATE TABLE mes USING DELTA AS
SELECT * FROM (VALUES ('A','S1','W1'),('A','S2','W2'),('A','S3','W3'),('B','S1','W9')) AS t(team,assembly,wo);

CREATE TABLE impacts USING DELTA AS
SELECT p.team,p.ecn,p.part,b.assembly,m.wo
FROM plm p
JOIN erp b ON b.team=p.team AND b.part=p.part
JOIN mes m ON m.team=b.team AND m.assembly=b.assembly WHERE p.team='A';

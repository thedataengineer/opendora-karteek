WITH RECURSIVE deployments AS (
    SELECT cdc.cicd_deployment_id AS deployment_id, MAX(cdc.finished_date) AS finished
    FROM cicd_deployment_commits cdc
    JOIN repos ON repos.id = cdc.repo_id
    WHERE (:project = '' OR LOWER(IF(INSTR(:project, '/') > 0, repos.name, SUBSTRING_INDEX(repos.name, '/', -1))) = LOWER(:project))
      AND cdc.result = 'SUCCESS' AND cdc.environment = 'PRODUCTION'
    GROUP BY cdc.cicd_deployment_id
    HAVING MAX(cdc.finished_date) BETWEEN FROM_UNIXTIME(:from) AND FROM_UNIXTIME(:to)
),
weekly AS (
    SELECT DATE_SUB(DATE(FROM_UNIXTIME(:from)), INTERVAL (DAYOFWEEK(FROM_UNIXTIME(:from)) - 1) DAY) AS bucket
    UNION ALL
    SELECT DATE_ADD(bucket, INTERVAL 1 WEEK) FROM weekly
    WHERE DATE_ADD(bucket, INTERVAL 1 WEEK) <= FROM_UNIXTIME(:to)
),
weekly_days AS (
    SELECT p.bucket, COUNT(DISTINCT DATE(d.finished)) AS days_deployed
    FROM weekly p LEFT JOIN deployments d ON p.bucket = DATE_SUB(DATE(d.finished), INTERVAL (DAYOFWEEK(d.finished) - 1) DAY)
    GROUP BY p.bucket
),
weekly_ranked AS (
    SELECT days_deployed, ROW_NUMBER() OVER (ORDER BY days_deployed) AS seq,
           COUNT(*) OVER () AS n
    FROM weekly_days
),
weekly_median AS (
    SELECT AVG(days_deployed) AS days_deployed
    FROM weekly_ranked
    WHERE seq BETWEEN FLOOR((n + 1) / 2) AND FLOOR((n + 2) / 2)
),
monthly AS (
    SELECT DATE_SUB(DATE(FROM_UNIXTIME(:from)), INTERVAL (DAYOFMONTH(FROM_UNIXTIME(:from)) - 1) DAY) AS bucket
    UNION ALL
    SELECT DATE_ADD(bucket, INTERVAL 1 MONTH) FROM monthly
    WHERE DATE_ADD(bucket, INTERVAL 1 MONTH) <= FROM_UNIXTIME(:to)
),
monthly_days AS (
    SELECT p.bucket, COUNT(DISTINCT DATE(d.finished)) AS days_deployed
    FROM monthly p LEFT JOIN deployments d ON p.bucket = DATE_SUB(DATE(d.finished), INTERVAL (DAYOFMONTH(d.finished) - 1) DAY)
    GROUP BY p.bucket
),
monthly_ranked AS (
    SELECT days_deployed, ROW_NUMBER() OVER (ORDER BY days_deployed) AS seq,
           COUNT(*) OVER () AS n
    FROM monthly_days
),
monthly_median AS (
    SELECT AVG(days_deployed) AS days_deployed
    FROM monthly_ranked
    WHERE seq BETWEEN FLOOR((n + 1) / 2) AND FLOOR((n + 2) / 2)
)
SELECT CASE
           WHEN NOT EXISTS (SELECT 1 FROM deployments) THEN 'na-deployments'
           WHEN w.days_deployed >= 7 THEN 'week-elite'
           WHEN w.days_deployed >= 1 THEN 'week-high'
           WHEN m.days_deployed >= 1 THEN 'month-medium'
           ELSE 'month-low'
       END AS data_key,
       CASE WHEN NOT EXISTS (SELECT 1 FROM deployments) THEN ''
            WHEN w.days_deployed >= 1 THEN CAST(ROUND(w.days_deployed, 1) AS CHAR)
            ELSE CAST(ROUND(m.days_deployed, 1) AS CHAR)
       END AS data_value
FROM weekly_median w CROSS JOIN monthly_median m

WITH RECURSIVE periods AS (
    SELECT DATE_SUB(DATE(FROM_UNIXTIME(:from)), INTERVAL (DAYOFMONTH(FROM_UNIXTIME(:from)) - 1) DAY) AS bucket
    UNION ALL
    SELECT DATE_ADD(bucket, INTERVAL 1 MONTH) FROM periods
    WHERE DATE_ADD(bucket, INTERVAL 1 MONTH) <= FROM_UNIXTIME(:to)
),
deployments AS (
    SELECT cdc.cicd_deployment_id AS deployment_id, MAX(cdc.finished_date) AS finished
    FROM cicd_deployment_commits cdc
    JOIN repos ON repos.id = cdc.repo_id
    WHERE (:project = '' OR LOWER(IF(INSTR(:project, '/') > 0, repos.name, SUBSTRING_INDEX(repos.name, '/', -1))) = LOWER(:project))
      AND cdc.result = 'SUCCESS' AND cdc.environment = 'PRODUCTION'
    GROUP BY cdc.cicd_deployment_id
    HAVING MAX(cdc.finished_date) BETWEEN FROM_UNIXTIME(:from) AND FROM_UNIXTIME(:to)
),
totals AS (
    SELECT DATE_SUB(DATE(finished), INTERVAL (DAYOFMONTH(finished) - 1) DAY) AS bucket, COUNT(*) AS value
    FROM deployments
    GROUP BY 1
),
counts AS (
    SELECT p.bucket, DATE_FORMAT(p.bucket, '%y/%m') AS data_key, COALESCE(t.value, 0) AS data_value
    FROM periods p LEFT JOIN totals t ON t.bucket = p.bucket
)

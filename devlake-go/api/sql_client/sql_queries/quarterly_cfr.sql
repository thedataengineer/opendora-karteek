WITH RECURSIVE periods AS (
    SELECT DATE_ADD(MAKEDATE(YEAR(FROM_UNIXTIME(:from)), 1), INTERVAL (QUARTER(FROM_UNIXTIME(:from)) - 1) QUARTER) AS bucket
    UNION ALL
    SELECT DATE_ADD(bucket, INTERVAL 1 QUARTER) FROM periods
    WHERE DATE_ADD(bucket, INTERVAL 1 QUARTER) <= FROM_UNIXTIME(:to)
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
outcomes AS (
    SELECT d.deployment_id, d.finished, MAX(i.id IS NOT NULL) AS failed
    FROM deployments d
    LEFT JOIN project_issue_metrics pim ON pim.deployment_id = d.deployment_id
    LEFT JOIN issues i ON i.id = pim.id AND i.type = 'INCIDENT'
    GROUP BY d.deployment_id, d.finished
),
totals AS (
    SELECT DATE_ADD(MAKEDATE(YEAR(finished), 1), INTERVAL (QUARTER(finished) - 1) QUARTER) AS bucket, AVG(failed) AS value
    FROM outcomes
    GROUP BY 1
)
SELECT DATE_FORMAT(p.bucket, '%Y-%m-%d') AS data_key, COALESCE(t.value, 0) AS data_value
FROM periods p LEFT JOIN totals t ON t.bucket = p.bucket
ORDER BY p.bucket DESC

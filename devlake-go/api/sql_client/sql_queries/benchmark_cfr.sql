WITH deployments AS (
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
summary AS (
    SELECT AVG(failed) * 100 AS measurement FROM outcomes
)
SELECT CASE
           WHEN measurement IS NULL THEN 'na-deployments'
           WHEN measurement <= 5 THEN 'elite'
           WHEN measurement <= 10 THEN 'high'
           WHEN measurement <= 15 THEN 'medium'
           ELSE 'low'
       END AS data_key,
       COALESCE(CAST(ROUND(measurement, 1) AS CHAR), '') AS data_value
FROM summary

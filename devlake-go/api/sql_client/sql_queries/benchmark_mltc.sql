WITH changes AS (
    SELECT DISTINCT pr.id, cdc.finished_date, ppm.pr_cycle_time
    FROM pull_requests pr
    JOIN project_pr_metrics ppm ON ppm.id = pr.id
    JOIN cicd_deployment_commits cdc ON ppm.deployment_commit_id = cdc.id
    JOIN repos ON repos.id = cdc.repo_id
    JOIN project_mapping pm ON pm.row_id = pr.base_repo_id AND pm.`table` = 'repos'
    WHERE (:project = '' OR LOWER(IF(INSTR(:project, '/') > 0, repos.name, SUBSTRING_INDEX(repos.name, '/', -1))) = LOWER(:project))
      AND pr.merged_date IS NOT NULL AND ppm.pr_cycle_time IS NOT NULL
      AND cdc.finished_date BETWEEN FROM_UNIXTIME(:from) AND FROM_UNIXTIME(:to)
),
ranked AS (
    SELECT 'all' AS bucket, pr_cycle_time,
           ROW_NUMBER() OVER (PARTITION BY 'all' ORDER BY pr_cycle_time) AS seq,
           COUNT(*) OVER (PARTITION BY 'all') AS n
    FROM changes
),
medians AS (
    SELECT bucket, AVG(pr_cycle_time) / 60 AS hours
    FROM ranked
    WHERE seq BETWEEN FLOOR((n + 1) / 2) AND FLOOR((n + 2) / 2)
    GROUP BY bucket
),
summary AS (
    SELECT MAX(hours) AS measurement FROM medians
)
SELECT CASE
           WHEN measurement IS NULL THEN 'na-deployments-pullrequests'
           WHEN measurement < 24 THEN 'elite'
           WHEN measurement < 168 THEN 'high'
           WHEN measurement < 720 THEN 'medium'
           ELSE 'low'
       END AS data_key,
       COALESCE(CAST(ROUND(measurement, 1) AS CHAR), '') AS data_value
FROM summary

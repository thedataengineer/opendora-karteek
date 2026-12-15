WITH RECURSIVE periods AS (
    SELECT DATE_SUB(DATE(FROM_UNIXTIME(:from)), INTERVAL (DAYOFMONTH(FROM_UNIXTIME(:from)) - 1) DAY) AS bucket
    UNION ALL
    SELECT DATE_ADD(bucket, INTERVAL 1 MONTH) FROM periods
    WHERE DATE_ADD(bucket, INTERVAL 1 MONTH) <= FROM_UNIXTIME(:to)
),
changes AS (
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
    SELECT DATE_SUB(DATE(finished_date), INTERVAL (DAYOFMONTH(finished_date) - 1) DAY) AS bucket, pr_cycle_time,
           ROW_NUMBER() OVER (PARTITION BY DATE_SUB(DATE(finished_date), INTERVAL (DAYOFMONTH(finished_date) - 1) DAY) ORDER BY pr_cycle_time) AS seq,
           COUNT(*) OVER (PARTITION BY DATE_SUB(DATE(finished_date), INTERVAL (DAYOFMONTH(finished_date) - 1) DAY)) AS n
    FROM changes
),
medians AS (
    SELECT bucket, AVG(pr_cycle_time) / 60 AS hours
    FROM ranked
    WHERE seq BETWEEN FLOOR((n + 1) / 2) AND FLOOR((n + 2) / 2)
    GROUP BY bucket
)
SELECT DATE_FORMAT(p.bucket, '%y/%m') AS data_key, COALESCE(m.hours, 0) AS data_value
FROM periods p LEFT JOIN medians m ON m.bucket = p.bucket
ORDER BY p.bucket DESC

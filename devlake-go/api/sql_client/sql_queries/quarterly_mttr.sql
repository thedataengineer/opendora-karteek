WITH RECURSIVE periods AS (
    SELECT DATE_ADD(MAKEDATE(YEAR(FROM_UNIXTIME(:from)), 1), INTERVAL (QUARTER(FROM_UNIXTIME(:from)) - 1) QUARTER) AS bucket
    UNION ALL
    SELECT DATE_ADD(bucket, INTERVAL 1 QUARTER) FROM periods
    WHERE DATE_ADD(bucket, INTERVAL 1 QUARTER) <= FROM_UNIXTIME(:to)
),
incidents AS (
    SELECT DISTINCT i.id, i.created_date, i.lead_time_minutes
    FROM issues i
    JOIN board_issues bi ON i.id = bi.issue_id
    JOIN boards b ON b.id = bi.board_id
    JOIN project_mapping pm ON pm.row_id = b.id AND pm.`table` = 'boards'
    WHERE i.type = 'INCIDENT' AND i.lead_time_minutes IS NOT NULL
      AND i.created_date BETWEEN FROM_UNIXTIME(:from) AND FROM_UNIXTIME(:to)
      AND (:project = '' OR EXISTS (
          SELECT 1 FROM project_mapping mapping
          JOIN repos ON repos.id = mapping.row_id
          WHERE mapping.`table` = 'repos' AND mapping.project_name = pm.project_name
            AND LOWER(IF(INSTR(:project, '/') > 0, repos.name, SUBSTRING_INDEX(repos.name, '/', -1))) = LOWER(:project)
      ))
),
totals AS (
    SELECT DATE_ADD(MAKEDATE(YEAR(created_date), 1), INTERVAL (QUARTER(created_date) - 1) QUARTER) AS bucket, AVG(lead_time_minutes) / 60 AS value
    FROM incidents
    GROUP BY 1
)
SELECT DATE_FORMAT(p.bucket, '%Y-%m-%d') AS data_key, COALESCE(t.value, 0) AS data_value
FROM periods p LEFT JOIN totals t ON t.bucket = p.bucket
ORDER BY p.bucket DESC

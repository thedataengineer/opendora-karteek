WITH incidents AS (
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
summary AS (
    SELECT AVG(lead_time_minutes) / 60 AS measurement FROM incidents
)
SELECT CASE
           WHEN measurement IS NULL THEN 'na-incidents'
           WHEN measurement < 1 THEN 'elite'
           WHEN measurement < 24 THEN 'high'
           WHEN measurement < 168 THEN 'medium'
           ELSE 'low'
       END AS data_key,
       COALESCE(CAST(ROUND(measurement, 1) AS CHAR), '') AS data_value
FROM summary

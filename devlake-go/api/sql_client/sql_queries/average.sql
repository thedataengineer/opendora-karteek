SELECT data_key, AVG(data_value) OVER (ORDER BY bucket) AS data_value
FROM counts ORDER BY bucket DESC
